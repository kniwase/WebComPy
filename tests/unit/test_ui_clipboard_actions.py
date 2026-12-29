"""Unit tests for CopyButton and DownloadButton clipboard/download actions."""

from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di._scope import DIScope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import DownloadRecord, FakeClipboardPort, TestRenderer, run_sync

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


def _button(result: Any) -> Any:
    buttons = result.query_selector_all("button")
    assert buttons, "expected a <button> element"
    return buttons[0]


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _drain(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _click_and_drain(result: Any) -> None:
    _click(_button(result))
    _drain(result)


def _data_state(result: Any) -> str | None:
    root = result.body_node
    assert root is not None
    for node in _find_all(root, lambda n: n.getAttribute("data-state") in ("idle", "copied", "error")):
        return node.getAttribute("data-state")
    return None


def _status_text(result: Any) -> str:
    root = result.body_node
    assert root is not None

    def _is_status(node: Any) -> bool:
        return node.getAttribute("role") == "status" or node.getAttribute("aria-live") in ("polite", "assertive")

    for node in _find_all(root, _is_status):
        text = (node.textContent or "").strip()
        if text:
            return text
    return ""


def _parent_with_clipboard(port: FakeClipboardPort) -> DIScope:
    parent = DIScope()
    parent.provide(CLIPBOARD_PORT_KEY, port)
    return parent


def _copy_page(component: Any, props: dict[str, Any], label: str = "Copy") -> Any:
    @define_component(custom_element_name=_next_page_name("test-copy-btn-page"))
    def Page(ctx: ComponentContext[None], _component: Any = component, _props: Any = props) -> Any:
        return _component(dict(_props), slots={"default": lambda: label})

    return Page


def _download_page(component: Any, props: dict[str, Any], label: str = "Download") -> Any:
    @define_component(custom_element_name=_next_page_name("test-download-btn-page"))
    def Page(ctx: ComponentContext[None], _component: Any = component, _props: Any = props) -> Any:
        return _component(dict(_props), slots={"default": lambda: label})

    return Page


@pytest.mark.spec("TEST-UIPARAM-008")
class TestCopyButtonClipboardActions:
    """CopyButton transitions across idle, copied, error, and noop states."""

    def test_success_sets_copied_and_records_written(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort()
        page = _copy_page(CopyButton, {"text": "hello"})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            assert _data_state(result) == "idle"
            _click_and_drain(result)
            assert _data_state(result) == "copied"
            assert fake.written == ["hello"]

    def test_headless_success_sets_copied(self) -> None:
        from webcompy.ui.headless import CopyButton

        fake = FakeClipboardPort()
        page = _copy_page(CopyButton, {"text": "hello"})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            assert _data_state(result) == "idle"
            _click_and_drain(result)
            assert _data_state(result) == "copied"
            assert fake.written == ["hello"]

    def test_empty_text_copied_without_raising(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort()
        page = _copy_page(CopyButton, {"text": ""})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            _click_and_drain(result)
            assert _data_state(result) == "copied"
            assert fake.written == [""]

    def test_failure_sets_error_with_status_announcement(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort(fail_with=PermissionError("denied"))
        page = _copy_page(CopyButton, {"text": "hello"})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            assert _data_state(result) == "idle"
            _click_and_drain(result)
            assert _data_state(result) == "error"
            assert fake.written == []
            assert _status_text(result) != ""

    def test_text_change_and_reset_key_return_to_idle(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort()
        text_signal: Signal[str] = Signal("hello")
        reset_signal: Signal[int] = Signal(0)
        page = _copy_page(CopyButton, {"text": text_signal, "reset_key": reset_signal})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            _click_and_drain(result)
            assert _data_state(result) == "copied"
            assert fake.written == ["hello"]

            text_signal.value = "world"
            assert _data_state(result) == "idle"

            _click_and_drain(result)
            assert _data_state(result) == "copied"
            assert fake.written == ["hello", "world"]

            reset_signal.value = 1
            assert _data_state(result) == "idle"

    def test_raising_clipboard_factory_sets_error_with_status(self) -> None:
        from webcompy.ui import CopyButton

        def _boom() -> Any:
            raise RuntimeError("clipboard unavailable")

        parent = DIScope()
        parent.provide(CLIPBOARD_PORT_KEY, _boom)
        page = _copy_page(CopyButton, {"text": "hello"})
        with TestRenderer.render(page, parent_scope=parent) as result:
            assert _data_state(result) == "idle"
            _click(_button(result))
            assert _data_state(result) == "error"
            assert _status_text(result) == "Copy failed"

    def test_stale_in_flight_write_ignored_after_reset(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort()
        text_signal: Signal[str] = Signal("hello")
        page = _copy_page(CopyButton, {"text": text_signal})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            _click(_button(result))
            assert fake.written == []
            text_signal.value = "world"
            assert _data_state(result) == "idle"
            _drain(result)
            assert fake.written == ["hello"]
            assert _data_state(result) == "idle"

    def test_noop_stays_idle_without_writing(self) -> None:
        from webcompy.ui import CopyButton

        fake = FakeClipboardPort()
        fake.noop = True
        page = _copy_page(CopyButton, {"text": "hello"})
        with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
            assert _data_state(result) == "idle"
            _click_and_drain(result)
            assert _data_state(result) == "idle"
            assert fake.written == []


@pytest.mark.spec("TEST-UIPARAM-009")
class TestDownloadButtonDownloadActions:
    """DownloadButton dispatches str/bytes/callable payloads to the download port."""

    def test_str_data_default_mime(self) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(DownloadButton, {"data": "hello", "filename": "hello.txt"})
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            assert result.download_port.downloads == []
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="hello.txt", data=b"hello", mime_type="text/plain;charset=utf-8")
            ]

    def test_bytes_data_default_mime(self) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(DownloadButton, {"data": b"\x00\x01", "filename": "blob.bin"})
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="blob.bin", data=b"\x00\x01", mime_type="application/octet-stream")
            ]

    def test_callable_str_evaluated_on_click(self) -> None:
        from webcompy.ui import DownloadButton

        calls: list[str] = []

        def produce() -> str:
            calls.append("called")
            return "lazy"

        page = _download_page(DownloadButton, {"data": produce, "filename": "lazy.txt"})
        with TestRenderer.render(page) as result:
            assert calls == []
            assert result.download_port is not None
            _click(_button(result))
            assert calls == ["called"]
            assert result.download_port.downloads == [
                DownloadRecord(filename="lazy.txt", data=b"lazy", mime_type="text/plain;charset=utf-8")
            ]

    def test_callable_bytes_evaluated_on_click(self) -> None:
        from webcompy.ui import DownloadButton

        calls: list[str] = []

        def produce() -> bytes:
            calls.append("called")
            return b"\xff"

        page = _download_page(DownloadButton, {"data": produce, "filename": "lazy.bin"})
        with TestRenderer.render(page) as result:
            assert calls == []
            assert result.download_port is not None
            _click(_button(result))
            assert calls == ["called"]
            assert result.download_port.downloads == [
                DownloadRecord(filename="lazy.bin", data=b"\xff", mime_type="application/octet-stream")
            ]

    def test_empty_str_payload_recorded(self) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(DownloadButton, {"data": "", "filename": "empty.txt"})
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="empty.txt", data=b"", mime_type="text/plain;charset=utf-8")
            ]

    def test_empty_bytes_payload_recorded(self) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(DownloadButton, {"data": b"", "filename": "empty.bin"})
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="empty.bin", data=b"", mime_type="application/octet-stream")
            ]

    def test_explicit_mime_type_overrides_default(self) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(
            DownloadButton,
            {"data": "a,b\n1,2\n", "filename": "data.csv", "mime_type": "text/csv"},
        )
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="data.csv", data=b"a,b\n1,2\n", mime_type="text/csv")
            ]

    def test_headless_str_download(self) -> None:
        from webcompy.ui.headless import DownloadButton

        page = _download_page(DownloadButton, {"data": "hello", "filename": "hello.txt"})
        with TestRenderer.render(page) as result:
            assert result.download_port is not None
            _click(_button(result))
            assert result.download_port.downloads == [
                DownloadRecord(filename="hello.txt", data=b"hello", mime_type="text/plain;charset=utf-8")
            ]

    @pytest.mark.parametrize("blank", ["", "   "])
    def test_blank_filename_raises_value_error(self, blank: str) -> None:
        from webcompy.ui import DownloadButton

        page = _download_page(DownloadButton, {"data": "x", "filename": blank})
        with pytest.raises(ValueError, match="filename"), TestRenderer.render(page):
            pass


class TestClipboardActionsValidationAndParity:
    """cls/cls_* ordering, legacy class rejection, and three-namespace parity."""

    def test_copy_button_cls_and_cls_status_append_after_defaults(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        cases = (
            (headless_ns.CopyButton, "webcompy-headless-copy-button", "webcompy-headless-copy-button-status"),
            (ui_ns.CopyButton, "webcompy-copy-button", "webcompy-copy-button-status"),
        )
        fake = FakeClipboardPort()
        for component, framework_class, status_class in cases:
            page = _copy_page(
                component,
                {"text": "hi", "cls": "user-copy-root", "cls_status": "user-copy-status"},
            )
            with TestRenderer.render(page, parent_scope=_parent_with_clipboard(fake)) as result:
                html_text = result.to_html()
                assert "user-copy-root" in html_text
                assert "user-copy-status" in html_text
                assert html_text.index(framework_class) < html_text.index("user-copy-root")
                assert html_text.index(status_class) < html_text.index("user-copy-status")

    def test_download_button_cls_and_cls_label_append_after_defaults(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        cases = (
            (
                headless_ns.DownloadButton,
                "webcompy-headless-download-button",
                "webcompy-headless-download-button-label",
            ),
            (ui_ns.DownloadButton, "webcompy-download-button", "webcompy-download-button-label"),
        )
        for component, framework_class, label_class in cases:
            page = _download_page(
                component,
                {
                    "data": "hi",
                    "filename": "hi.txt",
                    "cls": "user-download-root",
                    "cls_label": "user-download-label",
                },
            )
            with TestRenderer.render(page) as result:
                html_text = result.to_html()
                assert "user-download-root" in html_text
                assert "user-download-label" in html_text
                assert html_text.index(framework_class) < html_text.index("user-download-root")
                assert html_text.index(label_class) < html_text.index("user-download-label")

    def test_legacy_class_props_rejected_for_both_controls(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        cases: tuple[tuple[Any, dict[str, Any], str], ...] = (
            (headless_ns.CopyButton, {"text": "hi", "class_name": "legacy"}, "class_name"),
            (headless_ns.CopyButton, {"text": "hi", "class_status": "legacy"}, "class_status"),
            (headless_ns.DownloadButton, {"data": "x", "filename": "f.txt", "class_name": "legacy"}, "class_name"),
            (headless_ns.DownloadButton, {"data": "x", "filename": "f.txt", "class_label": "legacy"}, "class_label"),
            (ui_ns.CopyButton, {"text": "hi", "class_name": "legacy"}, "class_name"),
            (ui_ns.CopyButton, {"text": "hi", "class_status": "legacy"}, "class_status"),
            (ui_ns.DownloadButton, {"data": "x", "filename": "f.txt", "class_name": "legacy"}, "class_name"),
            (ui_ns.DownloadButton, {"data": "x", "filename": "f.txt", "class_label": "legacy"}, "class_label"),
        )
        for component, props, key in cases:
            is_copy = "text" in props

            @define_component(custom_element_name=_next_page_name("test-clipboard-legacy-page"))
            def Page(ctx: ComponentContext[None], _c: Any = component, _p: Any = props) -> Any:
                return _c(cast("Any", dict(_p)), slots={"default": lambda: "ACT"})

            parent = _parent_with_clipboard(FakeClipboardPort()) if is_copy else None
            with pytest.raises(TypeError, match=key), TestRenderer.render(Page, parent_scope=parent):
                pass

    def test_three_namespace_parity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in ("CopyButton", "DownloadButton"):
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert name in ui_ns.__all__, name
            assert name in components_ns.__all__, name
            assert name in headless_ns.__all__, name
            assert f"{name}Props" in ui_ns.__all__, name
            assert f"{name}Props" in components_ns.__all__, name
            assert f"{name}Props" in headless_ns.__all__, name

        kebab = {"CopyButton": "copy-button", "DownloadButton": "download-button"}
        for name, kebab_name in kebab.items():
            assert getattr(headless_ns, name).custom_element_name == f"headless-{kebab_name}", name
            assert getattr(components_ns, name).custom_element_name == f"webcompy-{kebab_name}", name
