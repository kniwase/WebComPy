"""Standalone docs demo: an offline streaming chat assistant."""

import asyncio
import inspect
from contextlib import suppress
from typing import Any, ClassVar, Literal, TypedDict

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component, on_before_destroy
from webcompy.css import StyleSheet
from webcompy.di import inject
from webcompy.elements import div, h1, p, slot, span
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_computed, use_reactive_list, use_state
from webcompy.ui import Button, ChatInput, ChatMessage, ChatThread, CopyButton, Feedback, Markdown, StatusBox


class StreamingChatDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".sc-demo": {
            "display": "flex",
            "flex-direction": "column",
            "gap": "var(--space-3)",
            "max-width": "44rem",
            "margin": "0 auto",
            "padding": "var(--space-4)",
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
            "background-color": "var(--color-bg)",
        },
        ".sc-demo h1": {"margin": "0", "font-size": "var(--font-size-xl)"},
        ".sc-demo-lede": {"margin": "0", "color": "var(--color-fg-muted)"},
        ".sc-presets": {"display": "flex", "flex-wrap": "wrap", "gap": "var(--space-2)", "align-items": "center"},
        ".sc-presets-label": {"font-weight": "600"},
        ".sc-summary": {"margin": "0", "font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".sc-messages": {"display": "grid", "gap": "var(--space-3)"},
        ".sc-message-block": {"display": "grid", "gap": "var(--space-1)"},
        ".sc-message-footer": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-3)",
            "align-items": "center",
            "justify-content": "space-between",
        },
        ".sc-status-note": {"margin": "0", "font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".sc-note": {"margin": "0", "font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".webcompy-chat-thread-list": {
            "max-height": "24rem",
            "overflow-y": "auto",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        "@media (max-width: 640px)": {
            ".sc-demo": {"padding": "var(--space-3)"},
            ".webcompy-chat-thread-list": {"max-height": "18rem"},
        },
    }


class _StreamingChatMessage(TypedDict):
    id: int
    role: Literal["user", "assistant", "system"]
    name: str
    content: str
    markdown: bool
    streaming: bool


def _draft_reply(prompt: str) -> str:
    lowered = prompt.lower()
    if "reactive" in lowered:
        return """Here is the reactive pattern behind this demo:

```python
from webcompy.signal import use_computed, use_state

count = use_state(lambda: 0)
label = use_computed(lambda: f"Count: {count.value}")
```

Create state with `use_state` inside component setup, derive text with `use_computed`, and render the derived value so every update reaches the DOM."""
    if "form" in lowered:
        return """Validate fields with `use_field` and built-in validators:

```python
from webcompy.forms import email, required, use_field
from webcompy.signal import use_state

name = use_field(use_state(lambda: ""), validators=[required()], name="name")
contact = use_field(use_state(lambda: ""), validators=[required(), email()], name="email")
```

`FormField` wires labels and error text to the control, and `form.submit(handler)` only calls your handler when every field passes."""
    if "css" in lowered or "stylesheet" in lowered:
        return """Theme a component with `StyleSheet` tokens instead of hard-coded colors:

```python
from webcompy.css import StyleSheet

class DemoStyles(StyleSheet):
    root = {
        ".demo": {
            "color": "var(--color-fg)",
            "background-color": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
        }
    }
```

Responses use the same tokens, so they stay readable in light and dark themes."""
    return f"""Echoing your prompt locally (no network call): **{prompt}**

This demo drafts replies in the browser. A minimal streaming loop looks like this:

```python
import asyncio

async def stream_reply(prompt: str) -> None:
    for token in tokens_for(prompt):
        await asyncio.sleep(0.05)
        show(token)
```

Replace the local draft step with your own assistant call, and keep the Stop/cancel path so users can interrupt a long reply."""


def _chunk_lines(text: str) -> list[str]:
    chunks = text.splitlines(keepends=True)
    return chunks if chunks else [text]


@define_component("streaming-chat-demo-app", cls=StreamingChatDemoStyles.root)
def StreamingChatDemo(context: ComponentContext[None]) -> Any:
    del context
    try:
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    except Exception:
        scheduler = None

    messages = use_reactive_list(
        lambda: [
            _StreamingChatMessage(
                id=1,
                role="system",
                name="System",
                content="Offline demo: replies are drafted locally in your browser. No network calls are made.",
                markdown=False,
                streaming=False,
            ),
            _StreamingChatMessage(
                id=2,
                role="assistant",
                name="Assistant",
                content=(
                    "**Welcome!** Ask about reactive state, form validation, or custom CSS, "
                    "or pick a preset prompt above.\n\n"
                    "- Type in the composer and press Enter\n"
                    "- Press **Stop** to cancel a reply mid-stream"
                ),
                markdown=True,
                streaming=False,
            ),
        ]
    )
    is_streaming = use_state(lambda: False)
    stream_text = use_state(lambda: "")
    stream_visible = use_state(lambda: False)
    status_visible = use_state(lambda: False)
    status_state = use_state(lambda: "running")
    status_label = use_state(lambda: "Searching docs...")
    status_steps = use_state(lambda: ["Searching docs..."])
    rating_version = use_state(lambda: 0)
    ratings: dict[int, Signal[int | None]] = {2: Signal(None)}
    task_ref: list[Any] = [None]
    coro_ref: list[Any] = [None]
    stream_active_ref: list[bool] = [False]
    generation_ref: list[int] = [0]

    def _rating_signal(message_id: int) -> Signal[int | None]:
        existing = ratings.get(message_id)
        if existing is not None:
            return existing
        created: Signal[int | None] = Signal(None)
        ratings[message_id] = created
        return created

    def _on_feedback_change(_value: int | None) -> None:
        rating_version.value += 1

    def _rating_summary_text() -> str:
        _ = rating_version.value
        helpful = sum(1 for rating in ratings.values() if rating.value == 1)
        needs_work = sum(1 for rating in ratings.values() if rating.value == 0)
        return f"Helpful: {helpful} | Needs work: {needs_work}"

    rating_summary = use_computed(_rating_summary_text)

    def _finish_streaming(*, stopped: bool = False) -> None:
        if not stream_active_ref[0]:
            return
        stream_active_ref[0] = False
        stream_visible.value = False
        partial = stream_text.value
        if stopped:
            final_text = f"{partial}\n\n_(Streaming stopped.)_" if partial.strip() else "_(Streaming stopped.)_"
            status_state.value = "complete"
            status_label.value = "Stopped"
            if "Stopped" not in status_steps.value:
                status_steps.value = [*status_steps.value, "Stopped"]
        else:
            final_text = partial
        new_id = len(messages.value) + 1
        _rating_signal(new_id)
        messages.append(
            _StreamingChatMessage(
                id=new_id,
                role="assistant",
                name="Assistant",
                content=final_text,
                markdown=True,
                streaming=False,
            )
        )
        rating_version.value += 1
        is_streaming.value = False

    async def _stream_reply(prompt: str, generation: int) -> None:
        try:
            await asyncio.sleep(0.12)
            if generation != generation_ref[0]:
                return
            status_label.value = "Drafting response..."
            status_steps.value = ["Searching docs...", "Drafting response..."]
            await asyncio.sleep(0.12)
            if generation != generation_ref[0]:
                return
            status_state.value = "complete"
            status_label.value = "Response ready"
            status_steps.value = ["Searching docs...", "Drafting response...", "Response complete"]
            stream_visible.value = True
            text = ""
            for chunk in _chunk_lines(_draft_reply(prompt)):
                await asyncio.sleep(0.05)
                if generation != generation_ref[0]:
                    return
                text += chunk
                stream_text.value = text
        except asyncio.CancelledError:
            if generation == generation_ref[0]:
                _finish_streaming(stopped=True)
            raise
        else:
            if generation == generation_ref[0]:
                _finish_streaming()
        finally:
            if generation == generation_ref[0]:
                is_streaming.value = False
                task_ref[0] = None
                coro_ref[0] = None

    def _cancel_task() -> None:
        task = task_ref[0]
        if task is not None:
            with suppress(Exception):
                task.cancel()
            if not isinstance(task, asyncio.Task):
                coro = coro_ref[0]
                if coro is not None and inspect.getcoroutinestate(coro) == inspect.CORO_CREATED:
                    with suppress(Exception):
                        coro.close()
        task_ref[0] = None
        coro_ref[0] = None

    def _stop_streaming() -> None:
        if not stream_active_ref[0]:
            is_streaming.value = False
            return
        generation_ref[0] += 1
        _cancel_task()
        _finish_streaming(stopped=True)
        is_streaming.value = False

    def _submit_prompt(text: str) -> None:
        prompt = text.strip()
        if not prompt or is_streaming.value or stream_active_ref[0]:
            return
        generation_ref[0] += 1
        generation = generation_ref[0]
        stream_text.value = ""
        stream_visible.value = False
        stream_active_ref[0] = True
        messages.append(
            _StreamingChatMessage(
                id=len(messages.value) + 1,
                role="user",
                name="You",
                content=prompt,
                markdown=False,
                streaming=False,
            )
        )
        status_visible.value = True
        status_state.value = "running"
        status_label.value = "Searching docs..."
        status_steps.value = ["Searching docs..."]
        is_streaming.value = True
        coro = _stream_reply(prompt, generation)
        coro_ref[0] = coro
        if scheduler is not None:
            task_ref[0] = scheduler.schedule(coro)
        else:
            try:
                task_ref[0] = asyncio.create_task(coro)
            except RuntimeError:
                task_ref[0] = asyncio.ensure_future(coro)

    def _on_submit(text: str) -> None:
        _submit_prompt(text)

    def _make_preset_handler(prompt: str) -> Any:
        def _handler(_event: Any = None) -> None:
            _submit_prompt(prompt)

        return _handler

    @on_before_destroy
    def _cleanup_streaming() -> None:
        generation_ref[0] += 1
        _cancel_task()
        stream_active_ref[0] = False

    def _assistant_block(message: _StreamingChatMessage) -> Any:
        return div(cls="sc-message-block", key=message["id"])[
            ChatMessage(
                role=message["role"],
                name=message["name"],
                streaming=message["streaming"],
            )[
                slot(
                    lambda content=message["content"]: Markdown(
                        content=content, code_blocks=True, copyable_code_blocks=True
                    )
                )
            ],
            div(cls="sc-message-footer")[
                Feedback(
                    variant="thumbs",
                    value=_rating_signal(message["id"]),
                    clearable=True,
                    aria_label=f"Rate response {message['id']}",
                    on_change=_on_feedback_change,
                ),
                CopyButton(text=message["content"])["Copy response"],
            ],
        ]

    def _message_block(message: _StreamingChatMessage) -> Any:
        if message["role"] == "assistant":
            return _assistant_block(message)
        return ChatMessage(
            role=message["role"],
            content=message["content"],
            markdown=message["markdown"],
            name=message["name"],
            streaming=message["streaming"],
            key=message["id"],
        )

    def _streaming_block() -> Any:
        return div(cls="sc-message-block", key="streaming-reply")[
            ChatMessage(
                role="assistant",
                name="Assistant",
                streaming=is_streaming,
                key="streaming-reply",
            )[slot(lambda: Markdown(content=stream_text, code_blocks=True, copyable_code_blocks=True))]
        ]

    with reactive_view() as messages_view:
        if stream_visible.value:
            messages_view.set(
                div(cls="sc-messages")[
                    [_message_block(message) for message in messages.value],
                    _streaming_block(),
                ]
            )
        else:
            messages_view.set(div(cls="sc-messages")[[_message_block(message) for message in messages.value]])

    with reactive_view() as status_view:
        if status_visible.value:
            status_view.set(
                StatusBox(label=status_label, state=status_state, expanded=True, steps=status_steps)[
                    slot(
                        lambda: p(cls="sc-status-note")[
                            "This status box tracks the current turn: searching, drafting, then complete."
                        ]
                    )
                ]
            )
        else:
            status_view.set(div())

    return div(cls="sc-demo")[
        h1["Streaming Chat Assistant"],
        p(cls="sc-demo-lede")[
            "Ask about WebComPy, watch a StatusBox move from searching to drafting, "
            "then read the streamed Markdown reply. Press Stop to cancel mid-stream."
        ],
        div(cls="sc-presets")[
            span(cls="sc-presets-label")["Try a preset:"],
            Button(
                variant="secondary",
                size="sm",
                disabled=is_streaming,
                on_click=_make_preset_handler("Reactive state example"),
            )["Reactive state example"],
            Button(
                variant="secondary",
                size="sm",
                disabled=is_streaming,
                on_click=_make_preset_handler("Form validation snippet"),
            )["Form validation snippet"],
            Button(
                variant="secondary",
                size="sm",
                disabled=is_streaming,
                on_click=_make_preset_handler("Custom CSS with StyleSheet"),
            )["Custom CSS with StyleSheet"],
        ],
        p(id="streaming-chat-rating-summary", cls="sc-summary")[rating_summary],
        ChatThread(aria_label="Streaming chat conversation", auto_scroll=True, scroll_trigger=messages)[
            slot(lambda: messages_view)
        ],
        status_view,
        ChatInput(
            on_submit=_on_submit,
            on_stop=_stop_streaming,
            streaming=is_streaming,
            placeholder="Ask about WebComPy...",
            aria_label="Chat message composer",
            submit_label="Send",
            stop_label="Stop",
        ),
        p(cls="sc-note")[
            "Offline demo: replies are drafted locally. Thumbs ratings are kept in component state for this page only."
        ],
    ]


app = WebComPyApp(root_component=StreamingChatDemo)
app.run()
