"""Media & Chat components documentation page."""

import asyncio
import inspect
import io
import math
import struct
import wave
from contextlib import suppress
from typing import Any, ClassVar, Literal, TypedDict

from webcompy.components import ComponentContext, define_component, on_before_destroy, on_mounted
from webcompy.css import StyleSheet
from webcompy.di import inject
from webcompy.elements import div, h3, p, slot
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import Signal, use_reactive_list, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import AudioPlayer, ChatInput, ChatMessage, ChatThread, VideoPlayer

from ...components.docs_page import docs_page_template


class MediaAndChatDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".media-demo": {"display": "grid", "gap": "var(--space-4)", "margin": "var(--space-4) 0"},
        ".media-demo-preview": {
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
            "display": "grid",
            "gap": "var(--space-3)",
        },
        ".media-demo-messages": {"display": "grid", "gap": "var(--space-3)"},
        ".media-demo-note": {"font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".media-demo audio": {"width": "100%"},
        ".media-demo video": {"width": "100%", "border-radius": "var(--radius-sm)"},
    }


class ChatDemoMessage(TypedDict):
    id: int
    role: Literal["user", "assistant", "system"]
    name: str
    content: str
    markdown: bool
    streaming: bool


@define_component(cls=MediaAndChatDemoStyles.root)
def MediaAndChatDemo(context: ComponentContext[None]):
    try:
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    except Exception:
        scheduler = None

    def _make_wav_bytes() -> bytes:
        sample_rate = 8000
        duration_seconds = 0.5
        frame_count = int(sample_rate * duration_seconds)
        frames = b"".join(
            struct.pack(
                "<h",
                int(
                    12000 * math.sin(math.pi * index / frame_count) * math.sin(2 * math.pi * 440 * index / sample_rate)
                ),
            )
            for index in range(frame_count)
        )
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(frames)
        return buffer.getvalue()

    audio_src: Signal[bytes | None] = use_state(lambda: None)

    @on_mounted
    def _populate_audio_src() -> None:
        audio_src.value = _make_wav_bytes()

    messages = use_reactive_list(
        lambda: [
            ChatDemoMessage(
                id=1,
                role="system",
                name="System",
                content="Offline demo: replies are simulated locally in your browser.",
                markdown=False,
                streaming=False,
            ),
            ChatDemoMessage(
                id=2,
                role="user",
                name="You",
                content="Show me how streaming works.",
                markdown=False,
                streaming=False,
            ),
            ChatDemoMessage(
                id=3,
                role="assistant",
                name="Assistant",
                content=(
                    "**Streaming** replies appear token by token.\n\n"
                    "- Send a message with the composer below\n"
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
    task_ref: list[Any] = [None]
    coro_ref: list[Any] = [None]
    generation_ref: list[int] = [0]

    def _finish_streaming(suffix: str = "", generation: int | None = None) -> None:
        if generation is not None and generation != generation_ref[0]:
            return
        if not stream_visible.value:
            return
        final_text = stream_text.value + suffix
        stream_visible.value = False
        messages.append(
            ChatDemoMessage(
                id=len(messages.value) + 1,
                role="assistant",
                name="Assistant",
                content=final_text,
                markdown=True,
                streaming=False,
            )
        )
        is_streaming.value = False

    async def _stream_reply(prompt: str, generation: int) -> None:
        tokens = [
            "Echoing locally (no network call): ",
            prompt,
            "\n\n- Replies stream in token by token.\n",
            "- Press **Stop** to cancel mid-stream.\n",
            "- This demo ends cleanly when streaming finishes.",
        ]
        text = ""
        try:
            for token in tokens:
                await asyncio.sleep(0.22)
                if generation != generation_ref[0]:
                    return
                text += token
                stream_text.value = text
        except asyncio.CancelledError:
            _finish_streaming(suffix=" …", generation=generation)
            raise
        else:
            _finish_streaming(generation=generation)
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
        generation = generation_ref[0]
        generation_ref[0] = generation + 1
        _cancel_task()
        _finish_streaming(suffix=" …")
        is_streaming.value = False

    def _on_submit(text: str) -> None:
        prompt = text.strip()
        if not prompt or is_streaming.value:
            return
        generation_ref[0] += 1
        generation = generation_ref[0]
        stream_text.value = ""
        messages.append(
            ChatDemoMessage(
                id=len(messages.value) + 1,
                role="user",
                name="You",
                content=prompt,
                markdown=False,
                streaming=False,
            )
        )
        stream_visible.value = True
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

    @on_before_destroy
    def _cleanup_streaming() -> None:
        generation_ref[0] += 1
        _cancel_task()

    with reactive_view() as messages_view:
        if stream_visible.value:
            messages_view.set(
                div(cls="media-demo-messages")[
                    [
                        ChatMessage(
                            role=message["role"],
                            content=message["content"],
                            markdown=message["markdown"],
                            name=message["name"],
                            streaming=message["streaming"],
                            key=message["id"],
                        )
                        for message in messages.value
                    ],
                    ChatMessage(
                        role="assistant",
                        content=stream_text,
                        markdown=True,
                        name="Assistant",
                        streaming=is_streaming,
                        key="streaming-reply",
                    ),
                ]
            )
        else:
            messages_view.set(
                div(cls="media-demo-messages")[
                    [
                        ChatMessage(
                            role=message["role"],
                            content=message["content"],
                            markdown=message["markdown"],
                            name=message["name"],
                            streaming=message["streaming"],
                            key=message["id"],
                        )
                        for message in messages.value
                    ]
                ]
            )

    return div(cls="media-demo")[
        h3["AudioPlayer"],
        div(cls="media-demo-preview")[
            AudioPlayer(
                src=audio_src,
                mime_type="audio/wav",
                controls=True,
                downloadable=True,
                filename="sample-tone.wav",
                aria_label="Synthesized sine tone",
            ),
            p(cls="media-demo-note")[
                "A short 440 Hz sine tone synthesized in pure Python as WAV bytes and played through a blob URL."
            ],
        ],
        h3["VideoPlayer"],
        div(cls="media-demo-preview")[
            VideoPlayer(
                src=None,
                poster="/media/video-poster.svg",
                tracks=[
                    {
                        "src": "/media/sample-captions.vtt",
                        "kind": "captions",
                        "srclang": "en",
                        "label": "English",
                        "default": True,
                    }
                ],
                controls=True,
                aria_label="Offline video player preview",
                downloadable=False,
            ),
            p(cls="media-demo-note")[
                "No remote video URL is loaded: src is None, so the demo stays 100% offline "
                "with zero network errors. Attach a local file or an HTTPS/blob stream in your "
                "app to play a real video with this poster and captions track."
            ],
        ],
        h3["ChatThread, ChatMessage, and ChatInput"],
        div(cls="media-demo-preview")[
            ChatThread(aria_label="Demo conversation", auto_scroll=True, scroll_trigger=messages)[
                slot(lambda: messages_view),
            ],
            ChatInput(
                on_submit=_on_submit,
                on_stop=_stop_streaming,
                streaming=is_streaming,
                placeholder="Type a message and press Enter...",
                aria_label="Chat message composer",
                submit_label="Send",
                stop_label="Stop",
            ),
            p(cls="media-demo-note")[
                "Send a message to watch a simulated token-streaming reply. Press Stop to cancel it."
            ],
        ],
    ]


@define_component()
async def UiMediaAndChatPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_media_and_chat.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=MediaAndChatDemo(),
        before_heading_id="notes--caveats",
    )
