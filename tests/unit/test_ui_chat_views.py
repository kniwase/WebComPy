"""Unit tests for ChatMessage, ChatInput, and ChatThread chat views."""

from __future__ import annotations

import contextlib
import importlib
import re
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import provide
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FFI_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import (
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    TestRenderer,
    create_test_app,
    render_app_html,
    run_sync,
)

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _attr(node: Any, name: str) -> Any:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    return getter(name)


def _classes(node: Any) -> list[str]:
    return cast("list[str]", (_attr(node, "class") or "").split())


def _search_root(result: Any) -> Any:
    body = result.body_node
    if body is not None:
        return body
    return result._root_node


def _find_by_class_fragment(root: Any, fragment: str) -> Any:
    matches = _find_all(root, lambda n: fragment in (_attr(n, "class") or ""))
    assert matches, f"no element carries class fragment {fragment!r}"
    return matches[0]


def _find_by_attr(root: Any, name: str, value: str) -> Any:
    matches = _find_all(root, lambda n: _attr(n, name) == value)
    assert matches, f"no element carries {name}={value!r}"
    return matches[0]


def _find_tag(root: Any, tag: str) -> Any:
    matches = _find_all(root, lambda n: getattr(n, "nodeName", "").upper() == tag.upper())
    assert matches, f"expected a <{tag.lower()}> element"
    return matches[0]


def _maybe_tag(root: Any, tag: str) -> Any:
    matches = _find_all(root, lambda n: getattr(n, "nodeName", "").upper() == tag.upper())
    return matches[0] if matches else None


def _find_button(root: Any, fragment: str) -> Any:
    needle = fragment.lower()

    def _is_matching(node: Any) -> bool:
        if getattr(node, "nodeName", "").upper() != "BUTTON":
            return False
        haystack = " ".join(str(_attr(node, attr_name) or "") for attr_name in ("aria-label", "title"))
        haystack += " " + (getattr(node, "textContent", "") or "")
        return needle in haystack.lower()

    matches = _find_all(root, _is_matching)
    assert matches, f"expected a button containing {fragment!r}"
    return matches[0]


def _maybe_button(root: Any, fragment: str) -> Any:
    needle = fragment.lower()

    def _is_matching(node: Any) -> bool:
        if getattr(node, "nodeName", "").upper() != "BUTTON":
            return False
        haystack = " ".join(str(_attr(node, attr_name) or "") for attr_name in ("aria-label", "title"))
        haystack += " " + (getattr(node, "textContent", "") or "")
        return needle in haystack.lower()

    matches = _find_all(root, _is_matching)
    return matches[0] if matches else None


def _make_observer_ctor(host: Any, kind: str) -> Any:
    class _FakeObserver:
        def __init__(self, callback: Any = None) -> None:
            self.callback = callback
            self.observed: list[Any] = []
            self.disconnect_calls = 0
            host.observers.append((kind, self))

        def observe(self, target: Any, options: Any = None) -> None:
            self.observed.append((target, options))

        def unobserve(self, target: Any) -> None:
            del target

        def disconnect(self) -> None:
            self.disconnect_calls += 1

        def fire(self) -> None:
            if callable(self.callback):
                self.callback([], self)

    return _FakeObserver


class _FakeChatHostPort(FakeBrowserHostPort):
    """Fake host port serving synthetic MutationObserver/ResizeObserver constructors."""

    def __init__(self) -> None:
        super().__init__()
        self.observers: list[tuple[str, Any]] = []
        self.requested_globals: list[str] = []
        self.window_registrations: list[str] = []

    def add_window_event_listener(self, event_type: str, handler: Any) -> Any:
        self.window_registrations.append(event_type)
        return super().add_window_event_listener(event_type, handler)

    def create_js_global_getter(self, name: str, *, wrapper: Any = None, default: Any = None) -> Any:
        self.requested_globals.append(name)
        if name in ("MutationObserver", "ResizeObserver"):
            ctor = _make_observer_ctor(self, name)

            def _getter(_ctor: Any = ctor, _wrapper: Any = wrapper, _default: Any = default) -> Any:
                if _wrapper is not None:
                    return _wrapper(_ctor)
                return _ctor

            return _getter
        if name == "window":
            fake_window = SimpleNamespace(
                MutationObserver=_make_observer_ctor(self, "MutationObserver"),
                ResizeObserver=_make_observer_ctor(self, "ResizeObserver"),
                addEventListener=lambda event_type, handler: self.add_window_event_listener(event_type, handler),
                removeEventListener=lambda event_type, handler: None,
            )

            def _window_getter(_window: Any = fake_window, _wrapper: Any = wrapper, _default: Any = default) -> Any:
                if _wrapper is not None:
                    return _wrapper(_window)
                return _window

            return _window_getter
        return super().create_js_global_getter(name, wrapper=wrapper, default=default)

    def live_window_listener_count(self, event_type: str) -> int:
        return len(self._window_listeners.get(event_type, ()))


class _RecordingFFIPort(FakeBrowserFFIPort):
    """Fake FFI port recording proxy creation and destruction."""

    def __init__(self) -> None:
        super().__init__()
        self.created_proxies: list[Any] = []
        self.destroyed_proxies: list[Any] = []

    def create_proxy(self, obj: Any) -> Any:
        proxy = super().create_proxy(obj)
        self.created_proxies.append(proxy)
        return proxy

    def destroy_proxy(self, proxy: Any) -> None:
        self.destroyed_proxies.append(proxy)
        super().destroy_proxy(proxy)


def _enable_live_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    with contextlib.suppress(Exception):
        monkeypatch.setattr("webcompy.utils.is_live_client", lambda: True)
    for module_name in (
        "webcompy.ui.headless._chat_input",
        "webcompy.ui.headless._chat_message",
        "webcompy.ui.headless._chat_thread",
        "webcompy.ui.components._chat_input",
        "webcompy.ui.components._chat_message",
        "webcompy.ui.components._chat_thread",
    ):
        module = importlib.import_module(module_name)
        if hasattr(module, "is_live_client"):
            monkeypatch.setattr(module, "is_live_client", lambda: True)


def _render(
    component: Any,
    props: dict[str, Any],
    slots: Any = None,
    host: Any = None,
    ffi: Any = None,
) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-chat-page"))
    def Page(
        ctx: ComponentContext[Any],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _host: Any = host,
        _ffi: Any = ffi,
    ) -> Any:
        del ctx
        if _host is not None:
            provide(HOST_PORT_KEY, _host)
        if _ffi is not None:
            provide(FFI_PORT_KEY, _ffi)
        if _slots is not None:
            return _component(dict(_props), slots=_slots)
        return _component(dict(_props))

    return TestRenderer.render(Page)


def _render_ssr(component: Any, props: dict[str, Any], slots: Any = None) -> str:
    @define_component(custom_element_name=_next_page_name("test-ui-chat-ssr-page"))
    def Page(ctx: ComponentContext[Any], _component: Any = component, _props: Any = props, _slots: Any = slots) -> Any:
        del ctx
        if _slots is not None:
            return _component(dict(_props), slots=_slots)
        return _component(dict(_props))

    app = create_test_app(root_component=Page)
    return render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = getattr(result, "transition_port", None)
    if transition_port is not None:
        with contextlib.suppress(Exception):
            transition_port.flush_frame()
    if scheduler is not None:
        run_sync(scheduler.drain())


def _dispatch(node: Any, event_type: str, **attrs: Any) -> Any:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    for name, value in attrs.items():
        setattr(event, name, value)
    node.dispatchEvent(event)
    return event


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _chat_components(name: str) -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", getattr(headless_ns, name)), ("themed", getattr(ui_ns, name))]


def _textarea(result: Any) -> Any:
    return _find_tag(_search_root(result), "TEXTAREA")


def _textarea_text(node: Any) -> str:
    value = getattr(node, "value", None)
    if isinstance(value, str) and value:
        return value
    text = getattr(node, "textContent", None)
    if isinstance(text, str) and text:
        return text
    return value if isinstance(value, str) else ""


def _type_text(result: Any, text: str, value_sig: Any = None) -> Any:
    if value_sig is not None:
        value_sig.value = text
        _drain(result)
    textarea = _textarea(result)
    textarea.value = text
    with contextlib.suppress(Exception):
        textarea.textContent = text
    _dispatch(textarea, "input")
    _drain(result)
    return _textarea(result)


def _press_enter(result: Any, **attrs: Any) -> Any:
    textarea = _textarea(result)
    event = _dispatch(textarea, "keydown", key="Enter", **attrs)
    _drain(result)
    return event


def _input_was_cleared(result: Any, value_sig: Any, changes: list[str]) -> bool:
    if value_sig is not None and value_sig.value == "":
        return True
    if changes and changes[-1] == "":
        return True
    textarea = _maybe_tag(_search_root(result), "TEXTAREA")
    return textarea is not None and _textarea_text(textarea) == ""


def _input_props(value_sig: Any, changes: list[str], submits: list[str], **extra: Any) -> dict[str, Any]:
    def _on_change(value: str) -> None:
        changes.append(value)
        if value_sig is not None:
            value_sig.value = value

    props: dict[str, Any] = {
        "on_change": _on_change,
        "on_submit": submits.append,
        "placeholder": "Type a message",
        "aria_label": "Message input",
    }
    if value_sig is not None:
        props["value"] = value_sig
    props.update(extra)
    return props


def _stub_scroll_metrics(node: Any, *, scroll_height: int, client_height: int, scroll_top: int) -> list[Any]:
    scroll_calls: list[Any] = []
    node.scrollHeight = scroll_height
    node.clientHeight = client_height
    node.scrollTop = scroll_top

    def _record_scroll_to(*args: Any, **kwargs: Any) -> None:
        scroll_calls.append((args, kwargs))
        top: Any = kwargs.get("top")
        if top is None and args:
            first = args[0]
            if isinstance(first, dict):
                top = first.get("top")
            elif len(args) > 1:
                top = args[1]
        if isinstance(top, (int, float)):
            node.scrollTop = top

    node.scrollTo = _record_scroll_to
    return scroll_calls


def _scrolled_to_bottom(node: Any, scroll_calls: list[Any], bottom: int) -> bool:
    if float(getattr(node, "scrollTop", 0) or 0) >= bottom:
        return True
    for args, kwargs in scroll_calls:
        top: Any = kwargs.get("top")
        if top is None and args:
            first = args[0]
            if isinstance(first, dict):
                top = first.get("top")
            elif len(args) > 1:
                top = args[1]
        if isinstance(top, (int, float)) and top >= bottom:
            return True
    return False


def _fire_observers(host: _FakeChatHostPort) -> None:
    for _kind, observer in list(host.observers):
        observer.fire()


def _log_element(result: Any) -> Any:
    return _find_by_attr(_search_root(result), "role", "log")


def _assert_cls_order(result: Any, user_class: str) -> None:
    node = _find_by_class_fragment(_search_root(result), user_class)
    classes = _classes(node)
    assert classes, f"expected classes on element carrying {user_class!r}"
    assert classes[0].startswith("webcompy-"), f"framework default must come first in {classes!r}"
    assert classes[-1] == user_class, f"user class {user_class!r} must come last in {classes!r}"


@pytest.mark.spec("TEST-UICHAT-001")
class TestChatMessageRendering:
    """ChatMessage role, streaming, avatar safety, escaping, and Markdown delegation."""

    @pytest.mark.parametrize("role", ["user", "assistant", "system"])
    def test_roles_expose_data_role(self, role: str) -> None:
        for _name, component in _chat_components("ChatMessage"):
            with _render(component, {"role": role, "content": "hello"}) as result:
                _drain(result)
                root = _find_by_attr(_search_root(result), "data-role", role)
                assert root is not None

    def test_streaming_exposes_data_streaming(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            for streaming, expected in ((True, "true"), (False, "false")):
                with _render(component, {"role": "assistant", "content": "hi", "streaming": streaming}) as result:
                    _drain(result)
                    _find_by_attr(_search_root(result), "data-streaming", expected)
            with _render(component, {"role": "assistant", "content": "hi"}) as result:
                _drain(result)
                _find_by_attr(_search_root(result), "data-streaming", "false")

    def test_timestamp_and_name_render(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {
                "role": "user",
                "content": "hi",
                "name": "Ada",
                "timestamp": "2026-12-30 10:24",
            }
            with _render(component, props) as result:
                _drain(result)
                html_text = result.to_html()
                assert "Ada" in html_text
                assert "2026-12-30 10:24" in html_text

    def test_safe_avatar_renders_img(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {
                "role": "assistant",
                "content": "hi",
                "avatar": "https://example.com/avatar.png",
                "avatar_alt": "Ada avatar",
            }
            with _render(component, props) as result:
                _drain(result)
                img = _find_tag(_search_root(result), "IMG")
                assert img.getAttribute("src") == "https://example.com/avatar.png"
                assert img.getAttribute("alt") == "Ada avatar"

    @pytest.mark.parametrize(
        "avatar",
        [
            " JaVa\tScRiPt:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "vbscript:msgbox(1)",
            "&#106;avascript:alert(1)",
            "java\tscript:alert(1)",
            "JaVaScRiPt:alert(1)",
        ],
    )
    def test_unsafe_avatar_urls_omit_img_entirely(self, avatar: str) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {"role": "assistant", "content": "hi", "avatar": avatar, "avatar_alt": "evil"}
            with _render(component, props) as result:
                _drain(result)
                _find_by_attr(_search_root(result), "data-role", "assistant")
                assert _maybe_tag(_search_root(result), "IMG") is None
                assert "<img" not in result.to_html().lower()

    def test_raw_script_content_is_escaped(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {"role": "assistant", "content": "<script>alert(1)</script>"}
            with _render(component, props) as result:
                _drain(result)
                html_text = result.to_html()
                assert result.query_selector("script") is None
                assert "<script" not in html_text.lower()
                assert "&lt;script&gt;" in html_text
                assert "alert(1)" in html_text

    def test_markdown_true_delegates_to_sanitized_markdown(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {
                "role": "assistant",
                "content": "# Title\n\n<script>alert(1)</script>",
                "markdown": True,
            }
            with _render(component, props) as result:
                _drain(result)
                html_text = result.to_html()
                heading = result.query_selector("h1")
                assert heading is not None
                assert (heading.textContent or "").strip() == "Title"
                assert result.query_selector("script") is None
                assert "<script" not in html_text.lower()

    def test_default_slot_passes_markdown_children_through(self) -> None:
        import webcompy.ui as ui_ns

        for _name, component in _chat_components("ChatMessage"):

            def _slot() -> Any:
                return ui_ns.Markdown({"content": "## Slot heading"})

            with _render(component, {"role": "assistant"}, slots={"default": _slot}) as result:
                _drain(result)
                root = _find_by_attr(_search_root(result), "data-role", "assistant")
                heading = _find_tag(root, "H2")
                assert (heading.textContent or "").strip() == "Slot heading"


@pytest.mark.spec("TEST-UICHAT-002")
class TestChatInputKeyboard:
    """ChatInput Enter guards, trim/clear, Stop toggle, auto-grow, and SSR rows."""

    def test_enter_submits_trimmed_text_once_and_clears_input(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, " hello ", value_sig)
                _press_enter(result)
                assert submits == ["hello"]
                assert _input_was_cleared(result, value_sig, changes)

    def test_uncontrolled_enter_submits_typed_text_and_clears(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(None, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "hi there")
                _press_enter(result)
                assert submits == ["hi there"]
                assert _input_was_cleared(result, None, changes)

    def test_clicking_submit_submits_trimmed_text_and_clears(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits, submit_label="Send")
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, " hello ", value_sig)
                _click(_find_button(_search_root(result), "Send"))
                _drain(result)
                assert submits == ["hello"]
                assert _input_was_cleared(result, value_sig, changes)

    def test_shift_enter_does_not_submit(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "hello", value_sig)
                _press_enter(result, shiftKey=True)
                assert submits == []
                _press_enter(result)
                assert submits == ["hello"]

    def test_whitespace_only_enter_does_not_submit(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "   ", value_sig)
                _press_enter(result)
                assert submits == []

    def test_enter_with_is_composing_does_not_submit(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "hello", value_sig)
                _press_enter(result, isComposing=True)
                assert submits == []
                _press_enter(result)
                assert submits == ["hello"]

    def test_enter_with_keycode_229_does_not_submit(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "hello", value_sig)
                _press_enter(result, keyCode=229)
                assert submits == []
                _press_enter(result)
                assert submits == ["hello"]

    def test_enter_during_composition_events_does_not_submit(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                textarea = _type_text(result, "hello", value_sig)
                _dispatch(textarea, "compositionstart")
                _drain(result)
                _press_enter(result)
                assert submits == []
                _dispatch(_textarea(result), "compositionend")
                _drain(result)
                _press_enter(result)
                assert submits == ["hello"]

    def test_enter_while_streaming_does_not_submit_and_stop_button_works(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            stops: list[str] = []

            def _on_stop(*_args: Any, _stops: list[str] = stops) -> None:
                _stops.append("stop")

            props = _input_props(
                value_sig,
                changes,
                submits,
                streaming=True,
                submit_label="Send",
                stop_label="Stop",
                on_stop=_on_stop,
            )
            with _render(component, props) as result:
                _drain(result)
                _type_text(result, "hello", value_sig)
                _press_enter(result)
                assert submits == []
                assert _maybe_button(_search_root(result), "Send") is None
                _click(_find_button(_search_root(result), "Stop"))
                _drain(result)
                assert stops == ["stop"]

    def test_csr_auto_grow_caps_at_max_rows(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits, rows=1, max_rows=3)
            with _render(component, props) as result:
                _drain(result)
                many_lines = "\n".join(f"line {index}" for index in range(10))
                textarea = _type_text(result, many_lines, value_sig)
                rows_attr = textarea.getAttribute("rows")
                rows_value = int(rows_attr) if rows_attr and str(rows_attr).isdigit() else None
                style = (textarea.getAttribute("style") or "").lower()
                if rows_value is not None:
                    assert rows_value <= 3
                assert rows_value == 3 or "height" in style

    def test_ssr_keeps_fixed_rows_and_zero_inline_height_style(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            props = {
                "value": "draft",
                "rows": 2,
                "max_rows": 6,
                "placeholder": "Type a message",
                "aria_label": "Message input",
            }
            html_text = _render_ssr(component, props)
            match = re.search(r"<textarea\b[^>]*>", html_text, flags=re.IGNORECASE)
            assert match is not None
            tag = match.group(0)
            assert 'rows="2"' in tag
            style_match = re.search(r'style="([^"]*)"', tag, flags=re.IGNORECASE)
            style = style_match.group(1).lower() if style_match else ""
            assert "height" not in style

    def test_initial_multiline_value_renders_base_rows_when_live_client(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatInput"):
            props = _input_props(Signal("a\nb\nc"), [], [], rows=1, max_rows=6)
            with _render(component, props) as result:
                _drain(result)
                textarea = _textarea(result)
                assert textarea.getAttribute("rows") == "1"

    def test_submit_clears_value_without_wiping_text_child(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            value_sig: Signal[str] = Signal("")
            changes: list[str] = []
            submits: list[str] = []
            props = _input_props(value_sig, changes, submits)
            with _render(component, props) as result:
                _drain(result)
                textarea = _textarea(result)
                textarea.value = "hello"
                _dispatch(textarea, "input")
                _drain(result)
                textarea = _textarea(result)
                child_nodes = getattr(textarea, "childNodes", None)
                assert child_nodes is not None
                assert child_nodes.length == 1
                text_child = child_nodes[0]
                assert getattr(text_child, "nodeName", "") == "#text"
                _press_enter(result)
                assert submits == ["hello"]
                assert value_sig.value == ""
                textarea_after = _textarea(result)
                assert getattr(textarea_after, "value", None) in ("", None)
                children_after = getattr(textarea_after, "childNodes", None)
                assert children_after is not None
                assert children_after.length == 1
                assert children_after[0] is text_child


@pytest.mark.spec("TEST-UICHAT-003")
class TestChatThreadAutoScroll:
    """ChatThread log semantics, pin tracking, growth auto-scroll, SSR safety, and teardown."""

    def test_log_semantics_and_aria(self) -> None:
        for _name, component in _chat_components("ChatThread"):
            props = {"aria_label": "Conversation", "bottom_threshold": 24}
            with _render(component, props, slots={"default": lambda: "hello"}) as result:
                _drain(result)
                log = _log_element(result)
                assert log.getAttribute("aria-label") == "Conversation"
                assert log.getAttribute("aria-live") == "polite"

    def test_append_and_inplace_growth_autoscroll_only_when_pinned(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            trigger: Signal[int] = Signal(0)
            messages: list[str] = ["first"]
            props: dict[str, Any] = {"bottom_threshold": 0, "scroll_trigger": trigger}
            with _render(
                component,
                props,
                slots={"default": lambda _messages=messages: list(_messages)},
                host=host,
            ) as result:
                _drain(result)
                log = _log_element(result)
                scroll_calls = _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
                _dispatch(log, "scroll")
                _drain(result)

                messages.append("second")
                log.scrollHeight = 1200
                _drain(result)
                _fire_observers(host)
                trigger.value += 1
                _drain(result)
                assert _scrolled_to_bottom(_log_element(result), scroll_calls, 1200)

                log = _log_element(result)
                scroll_calls.clear()
                log.scrollTop = 0
                _dispatch(log, "scroll")
                _drain(result)
                log.scrollHeight = 1400
                _fire_observers(host)
                trigger.value += 1
                _drain(result)
                assert not _scrolled_to_bottom(_log_element(result), scroll_calls, 1400)
                assert float(getattr(_log_element(result), "scrollTop", 0) or 0) == 0

    def test_scroll_up_pauses_and_jump_button_repins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            with _render(component, props, slots={"default": lambda: "hello"}, host=host) as result:
                _drain(result)
                log = _log_element(result)
                scroll_calls = _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
                _dispatch(log, "scroll")
                _drain(result)
                assert _maybe_button(_search_root(result), "Jump to bottom") is None

                log.scrollTop = 0
                _dispatch(log, "scroll")
                _drain(result)
                jump_button = _find_button(_search_root(result), "Jump to bottom")

                _click(jump_button)
                _drain(result)
                assert _scrolled_to_bottom(_log_element(result), scroll_calls, 1000)

                _fire_observers(host)
                _drain(result)
                assert _maybe_button(_search_root(result), "Jump to bottom") is None

    def test_bottom_threshold_clamped_to_zero(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            trigger: Signal[int] = Signal(0)
            props: dict[str, Any] = {
                "bottom_threshold": -5,
                "jump_label": "Jump to bottom",
                "scroll_trigger": trigger,
            }
            with _render(component, props, slots={"default": lambda: "hello"}, host=host) as result:
                _drain(result)
                log = _log_element(result)
                scroll_calls = _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=803)
                _dispatch(log, "scroll")
                _drain(result)
                assert _maybe_button(_search_root(result), "Jump to bottom") is None
                log.scrollHeight = 1100
                _fire_observers(host)
                trigger.value += 1
                _drain(result)
                assert _scrolled_to_bottom(_log_element(result), scroll_calls, 1100)

    def test_non_live_render_registers_no_observers_or_window_listeners(self) -> None:
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            with _render(component, props, slots={"default": lambda: "hello"}, host=host) as result:
                _drain(result)
                assert host.observers == []
                assert "MutationObserver" not in host.requested_globals
                assert "ResizeObserver" not in host.requested_globals
                assert host.live_window_listener_count("resize") == 0
                assert _maybe_button(_search_root(result), "Jump to bottom") is None
                _log_element(result)

    def test_ssr_renders_log_without_jump_button_or_observers(self) -> None:
        for _name, component in _chat_components("ChatThread"):
            props = {
                "aria_label": "Conversation",
                "bottom_threshold": 0,
                "jump_label": "Jump to bottom",
            }
            html_text = _render_ssr(component, props, slots={"default": lambda: "hello"})
            assert 'role="log"' in html_text
            assert 'aria-live="polite"' in html_text
            assert 'aria-label="Conversation"' in html_text
            assert "Jump to bottom" not in html_text

    def test_unmount_disconnects_observers_removes_listeners_and_destroys_proxies(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            ffi = _RecordingFFIPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            with _render(component, props, slots={"default": lambda: "hello"}, host=host, ffi=ffi) as result:
                _drain(result)
                log = _log_element(result)
                _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
                _dispatch(log, "scroll")
                _drain(result)
                _fire_observers(host)
                _drain(result)
                assert host.observers, "expected at least one registered observer"
                assert any(observer.observed for _kind, observer in host.observers)

                result._instance._remove_element()
                _drain(result)

                assert all(observer.disconnect_calls >= 1 for _kind, observer in host.observers)
                assert host.live_window_listener_count("resize") == 0
                assert ffi.created_proxies, "expected FFI proxies to be created for observers/listeners"
                assert set(ffi.created_proxies) <= set(ffi.destroyed_proxies)

    def test_resize_listener_receives_raw_callable_not_ffi_proxy(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            ffi = _RecordingFFIPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            with _render(component, props, slots={"default": lambda: "hello"}, host=host, ffi=ffi) as result:
                _drain(result)
                resize_handlers = list(host._window_listeners.get("resize", []))
                assert resize_handlers, "expected a window resize listener"
                assert ffi.created_proxies, "expected FFI proxies for the growth observers"
                for handler in resize_handlers:
                    assert callable(handler)
                    assert all(handler is not proxy for proxy in ffi.created_proxies)

    def test_observers_retry_until_real_dom_node_mounts(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from webcompy.elements.types._abstract import ElementAbstract
        from webcompy.ports._keys import DOM_PORT_KEY

        _enable_live_client(monkeypatch)

        class _QueuedChatHostPort(_FakeChatHostPort):
            def __init__(self) -> None:
                super().__init__()
                self.queue: list[Any] = []

            def schedule_macro_task(self, callback: Any) -> None:
                self.queue.append(callback)

            def flush_one(self) -> None:
                cb = self.queue.pop(0)
                cb()

            def flush_all(self) -> None:
                while self.queue:
                    cb = self.queue.pop(0)
                    cb()

        for _name, component in _chat_components("ChatThread"):
            host = _QueuedChatHostPort()
            ffi = _RecordingFFIPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            orig_get_node = ElementAbstract._get_node
            with _render(component, props, slots={"default": lambda: "hello"}, host=host, ffi=ffi) as result:
                dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
                assert dom_port is not None
                orig_get_element_by_id = dom_port.get_element_by_id
                log_node = _log_element(result)
                scroll_calls = _stub_scroll_metrics(log_node, scroll_height=1000, client_height=200, scroll_top=800)

                assert len(host.queue) == 1
                hide_node = [True]

                def _hidden_get_node(self: Any, _orig: Any = orig_get_node, _hide: list[bool] = hide_node) -> Any:
                    if _hide[0]:
                        return None
                    return _orig(self)

                def _hidden_get_element(
                    element_id: str,
                    _orig: Any = orig_get_element_by_id,
                    _hide: list[bool] = hide_node,
                ) -> Any:
                    if _hide[0]:
                        return None
                    return _orig(element_id)

                monkeypatch.setattr(ElementAbstract, "_get_node", _hidden_get_node)
                monkeypatch.setattr(dom_port, "get_element_by_id", _hidden_get_element)
                try:
                    host.flush_one()
                    assert host.observers == []
                    assert host.live_window_listener_count("resize") == 0
                    assert ffi.created_proxies == []
                    assert len(host.queue) == 1

                    hide_node[0] = False
                finally:
                    monkeypatch.setattr(ElementAbstract, "_get_node", orig_get_node)
                    monkeypatch.setattr(dom_port, "get_element_by_id", orig_get_element_by_id)

                host.flush_one()
                assert len(host.observers) == 2
                assert all(
                    observer.observed and observer.observed[0][0] is log_node for _kind, observer in host.observers
                )
                assert host.live_window_listener_count("resize") == 1

                log_node.scrollHeight = 1250
                _fire_observers(host)
                _drain(result)
                assert _scrolled_to_bottom(log_node, scroll_calls, 1250)

                result._instance._remove_element()
                _drain(result)
                assert all(observer.disconnect_calls >= 1 for _kind, observer in host.observers)
                assert host.live_window_listener_count("resize") == 0
                assert set(ffi.created_proxies) <= set(ffi.destroyed_proxies)

    def test_unmount_during_observer_retry_stops_and_registers_nothing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from webcompy.elements.types._abstract import ElementAbstract
        from webcompy.ports._keys import DOM_PORT_KEY

        _enable_live_client(monkeypatch)

        class _QueuedChatHostPort(_FakeChatHostPort):
            def __init__(self) -> None:
                super().__init__()
                self.queue: list[Any] = []

            def schedule_macro_task(self, callback: Any) -> None:
                self.queue.append(callback)

            def flush_one(self) -> None:
                cb = self.queue.pop(0)
                cb()

            def flush_all(self) -> None:
                while self.queue:
                    cb = self.queue.pop(0)
                    cb()

        for _name, component in _chat_components("ChatThread"):
            host = _QueuedChatHostPort()
            ffi = _RecordingFFIPort()
            props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
            orig_get_node = ElementAbstract._get_node
            with _render(component, props, slots={"default": lambda: "hello"}, host=host, ffi=ffi) as result:
                dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
                assert dom_port is not None
                orig_get_element_by_id = dom_port.get_element_by_id

                assert len(host.queue) == 1
                monkeypatch.setattr(ElementAbstract, "_get_node", lambda _self: None)
                monkeypatch.setattr(dom_port, "get_element_by_id", lambda _element_id: None)
                try:
                    host.flush_one()
                    assert len(host.queue) == 1
                    assert host.observers == []
                    result._instance._remove_element()
                    _drain(result)
                    host.flush_all()
                finally:
                    monkeypatch.setattr(ElementAbstract, "_get_node", orig_get_node)
                    monkeypatch.setattr(dom_port, "get_element_by_id", orig_get_element_by_id)

                assert host.observers == []
                assert host.live_window_listener_count("resize") == 0
                assert ffi.created_proxies == []


@pytest.mark.spec("TEST-UICHAT-004")
class TestChatNamespaceParity:
    """Three-namespace identity, custom-element tags, cls ordering, and legacy rejection."""

    @pytest.mark.parametrize(
        ("name", "props_name", "headless_tag", "webcompy_tag", "themed_props_type"),
        [
            (
                "ChatMessage",
                "ChatMessageProps",
                "headless-chat-message",
                "webcompy-chat-message",
                "ThemedChatMessageProps",
            ),
            ("ChatInput", "ChatInputProps", "headless-chat-input", "webcompy-chat-input", "ThemedChatInputProps"),
            ("ChatThread", "ChatThreadProps", "headless-chat-thread", "webcompy-chat-thread", "ThemedChatThreadProps"),
        ],
    )
    def test_three_namespace_identity_and_custom_element_tags(
        self, name: str, props_name: str, headless_tag: str, webcompy_tag: str, themed_props_type: str
    ) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        ui_component = getattr(ui_ns, name)
        components_component = getattr(components_ns, name)
        headless_component = getattr(headless_ns, name)
        assert ui_component is components_component
        assert ui_component is not headless_component
        assert headless_component.custom_element_name == headless_tag
        assert components_component.custom_element_name == webcompy_tag
        assert ui_component.custom_element_name == webcompy_tag

        ui_props = getattr(ui_ns, props_name)
        components_props = getattr(components_ns, props_name)
        headless_props = getattr(headless_ns, props_name)
        assert ui_props is components_props
        assert ui_props is not headless_props

        module_suffix = {"ChatMessage": "chat_message", "ChatInput": "chat_input", "ChatThread": "chat_thread"}[name]
        themed_module = importlib.import_module(f"webcompy.ui.components._{module_suffix}")
        themed_props = getattr(themed_module, themed_props_type)
        assert ui_props is themed_props
        assert components_props is themed_props

        for namespace in (ui_ns, components_ns, headless_ns):
            assert name in namespace.__all__
            assert props_name in namespace.__all__

    def test_chat_message_cls_ordering_after_defaults(self) -> None:
        for _name, component in _chat_components("ChatMessage"):
            props = {
                "role": "assistant",
                "content": "hi",
                "name": "Ada",
                "timestamp": "10:24",
                "streaming": True,
                "avatar": "https://example.com/avatar.png",
                "avatar_alt": "Ada avatar",
                "cls": "user-root",
                "cls_avatar": "user-avatar",
                "cls_body": "user-body",
                "cls_header": "user-header",
                "cls_content": "user-content",
                "cls_timestamp": "user-timestamp",
                "cls_streaming": "user-streaming",
            }
            with _render(component, props) as result:
                _drain(result)
                for user_class in (
                    "user-root",
                    "user-avatar",
                    "user-body",
                    "user-header",
                    "user-content",
                    "user-timestamp",
                    "user-streaming",
                ):
                    _assert_cls_order(result, user_class)

    def test_chat_input_cls_ordering_after_defaults(self) -> None:
        for _name, component in _chat_components("ChatInput"):
            props = _input_props(
                Signal(""),
                [],
                [],
                submit_label="Send",
                cls="user-root",
                cls_textarea="user-textarea",
                cls_actions="user-actions",
                cls_submit="user-submit",
            )
            with _render(component, props) as result:
                _drain(result)
                for user_class in ("user-root", "user-textarea", "user-actions", "user-submit"):
                    _assert_cls_order(result, user_class)

            streaming_props = _input_props(
                Signal(""),
                [],
                [],
                streaming=True,
                stop_label="Stop",
                on_stop=lambda: None,
                cls_stop="user-stop",
            )
            with _render(component, streaming_props) as result:
                _drain(result)
                _assert_cls_order(result, "user-stop")

    def test_chat_thread_cls_ordering_after_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_live_client(monkeypatch)
        for _name, component in _chat_components("ChatThread"):
            host = _FakeChatHostPort()
            props: dict[str, Any] = {
                "bottom_threshold": 0,
                "jump_label": "Jump to bottom",
                "cls": "user-root",
                "cls_list": "user-list",
                "cls_jump_button": "user-jump",
            }
            with _render(component, props, slots={"default": lambda: "hello"}, host=host) as result:
                _drain(result)
                _assert_cls_order(result, "user-root")
                _assert_cls_order(result, "user-list")
                log = _log_element(result)
                _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
                _dispatch(log, "scroll")
                _drain(result)
                log.scrollTop = 0
                _dispatch(log, "scroll")
                _drain(result)
                _assert_cls_order(result, "user-jump")

    @pytest.mark.parametrize(
        ("name", "legacy_keys", "extra_props"),
        [
            ("ChatMessage", ["class_name", "class_body"], {"role": "user", "content": "hi"}),
            ("ChatInput", ["class_name", "class_textarea"], {}),
            ("ChatThread", ["class_name", "class_list"], {}),
        ],
    )
    def test_legacy_class_props_raise_type_error(
        self, name: str, legacy_keys: list[str], extra_props: dict[str, Any]
    ) -> None:
        for _namespace, component in _chat_components(name):
            for legacy_key in legacy_keys:
                props: dict[str, Any] = {**extra_props, legacy_key: "legacy"}
                with pytest.raises(TypeError, match=re.escape(legacy_key)), _render(component, props):
                    pass
