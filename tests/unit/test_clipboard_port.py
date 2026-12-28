"""Tests for ClipboardPort, its provisioning, and FakeClipboardPort."""

from __future__ import annotations

import inspect
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.di._scope import DIScope
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.ports._keys import CLIPBOARD_PORT_KEY
from webcompy_server import configure_server_context
from webcompy_testing import FakeClipboardPort, TestRenderer

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


class _AwaitableNone:
    def __await__(self):  # type: ignore[no-untyped-def]
        yield from ()
        return None


class _FakeClipboard:
    def __init__(self) -> None:
        self.written: list[str] = []

    def writeText(self, text: str) -> _AwaitableNone:
        self.written.append(text)
        return _AwaitableNone()


def _fake_browser_with_clipboard(clipboard: _FakeClipboard | None) -> SimpleNamespace:
    navigator = SimpleNamespace() if clipboard is None else SimpleNamespace(clipboard=clipboard)
    window = SimpleNamespace(navigator=navigator)
    return SimpleNamespace(
        navigator=navigator,
        window=window,
        globalThis=SimpleNamespace(navigator=navigator),
    )


def _stub_core_browser_ports(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    dom = MagicMock()
    dom.query_selector.return_value = None
    for mod, cls_name in (
        ("webcompy.ports._browser._async_scheduler", "BrowserAsyncSchedulerPort"),
        ("webcompy.ports._browser._ffi", "BrowserFFIPort"),
        ("webcompy.ports._browser._history", "BrowserHistoryPort"),
        ("webcompy.ports._browser._host", "BrowserHostPort"),
    ):
        monkeypatch.setattr(f"{mod}.{cls_name}", MagicMock())
    monkeypatch.setattr("webcompy.ports._browser._dom.BrowserDOMPort", MagicMock(return_value=dom))
    return dom


@pytest.mark.spec("TEST-PORT-040")
class TestClipboardPortContract:
    def test_exports_and_abstract_surface(self) -> None:
        import webcompy.ports as ports_ns
        from webcompy.ports import CLIPBOARD_PORT_KEY as key
        from webcompy.ports import ClipboardPort

        assert "ClipboardPort" in ports_ns.__all__
        assert "CLIPBOARD_PORT_KEY" in ports_ns.__all__
        assert key is CLIPBOARD_PORT_KEY
        assert ClipboardPort.noop is False
        assert inspect.iscoroutinefunction(ClipboardPort.write_text)
        assert tuple(inspect.signature(ClipboardPort.write_text).parameters) == ("self", "text")
        with pytest.raises(TypeError):
            cast("Any", ClipboardPort)()

    @pytest.mark.asyncio
    async def test_browser_main_guard(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ports._browser._clipboard as clip_mod

        monkeypatch.setattr(clip_mod, "IS_BROWSER_MAIN", False)
        monkeypatch.setattr(clip_mod, "_raw_browser", _fake_browser_with_clipboard(_FakeClipboard()))

        async def _construct_and_write() -> None:
            port = clip_mod.BrowserClipboardPort()
            await port.write_text("hello")

        with pytest.raises(WebComPyException):
            await _construct_and_write()

    @pytest.mark.asyncio
    async def test_browser_missing_clipboard_guard(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ports._browser._clipboard as clip_mod

        monkeypatch.setattr(clip_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(clip_mod, "_raw_browser", _fake_browser_with_clipboard(None))

        async def _construct_and_write() -> None:
            port = clip_mod.BrowserClipboardPort()
            await port.write_text("hello")

        with pytest.raises(WebComPyException):
            await _construct_and_write()

    @pytest.mark.asyncio
    async def test_browser_delegates_to_write_text(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ports._browser._clipboard as clip_mod

        clipboard = _FakeClipboard()
        monkeypatch.setattr(clip_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(clip_mod, "_raw_browser", _fake_browser_with_clipboard(clipboard))

        port = clip_mod.BrowserClipboardPort()
        assert port.noop is False
        await port.write_text("hello")
        assert clipboard.written == ["hello"]

    @pytest.mark.asyncio
    async def test_server_noop_returns_none(self) -> None:
        from webcompy_server.ports import ServerClipboardPort

        assert "ServerClipboardPort" in __import__("webcompy_server.ports", fromlist=["__all__"]).__all__
        port = ServerClipboardPort()
        assert port.noop is True
        assert await port.write_text("hello") is None


@pytest.mark.spec("TEST-PORTPROV-020")
class TestClipboardPortProvisioning:
    def test_browser_render_context_lazy_factory(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ports._browser._clipboard as clip_mod
        from webcompy.app._render_context import BrowserRenderContext
        from webcompy.ports._browser._clipboard import BrowserClipboardPort

        _stub_core_browser_ports(monkeypatch)

        instance = BrowserRenderContext.__new__(BrowserRenderContext)
        instance._di_scope = DIScope()
        instance._config = WebComPyAppConfig(base_url="/")
        instance._router = None

        BrowserRenderContext._register_ports(instance)

        raw = instance._di_scope._providers[CLIPBOARD_PORT_KEY]
        assert callable(raw) and not isinstance(raw, type), "Expected lazy factory for CLIPBOARD_PORT_KEY"

        clipboard = _FakeClipboard()
        monkeypatch.setattr(clip_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(clip_mod, "_raw_browser", _fake_browser_with_clipboard(clipboard))

        port = instance._di_scope.inject(CLIPBOARD_PORT_KEY)
        assert isinstance(port, BrowserClipboardPort)
        assert port.noop is False
        assert instance._di_scope.inject(CLIPBOARD_PORT_KEY) is port

        override = FakeClipboardPort()
        instance._di_scope.provide(CLIPBOARD_PORT_KEY, override)
        assert instance._di_scope.inject(CLIPBOARD_PORT_KEY) is override

    def test_server_render_context_lazy_factory(self) -> None:
        from webcompy_server.ports import ServerClipboardPort

        app = WebComPyApp(root_component=cast("Any", lambda _: None), config=WebComPyAppConfig())
        configure_server_context(app)
        ctx = app.create_render_context("/", initial_theme=None)
        try:
            raw = ctx.di_scope._providers[CLIPBOARD_PORT_KEY]
            assert callable(raw) and not isinstance(raw, type), "Expected lazy factory for CLIPBOARD_PORT_KEY"

            port = ctx.di_scope.inject(CLIPBOARD_PORT_KEY)
            assert isinstance(port, ServerClipboardPort)
            assert port.noop is True
            assert ctx.di_scope.inject(CLIPBOARD_PORT_KEY) is port

            override = FakeClipboardPort()
            ctx.di_scope.provide(CLIPBOARD_PORT_KEY, override)
            assert ctx.di_scope.inject(CLIPBOARD_PORT_KEY) is override
        finally:
            ctx.dispose()

    def test_test_renderer_default_and_parent_override(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-clipboard-prov-page"))
        def Page(ctx: ComponentContext[None]) -> Any:
            return html.DIV({}, "page")

        with TestRenderer.render(Page) as result:
            assert isinstance(result.clipboard_port, FakeClipboardPort)
            assert result.clipboard_port is not None
            assert result.clipboard_port.noop is False

        override = FakeClipboardPort()
        parent = DIScope()
        parent.provide(CLIPBOARD_PORT_KEY, override)
        with TestRenderer.render(Page, parent_scope=parent) as result:
            assert result.clipboard_port is override


@pytest.mark.spec("TEST-TESTMOD-025")
class TestFakeClipboardPort:
    def test_import_and_defaults(self) -> None:
        import webcompy_testing

        assert "FakeClipboardPort" in webcompy_testing.__all__
        port = FakeClipboardPort()
        assert port.noop is False
        assert port.written == []
        assert port.fail_with is None

    @pytest.mark.asyncio
    async def test_written_recording(self) -> None:
        port = FakeClipboardPort()
        await port.write_text("abc")
        await port.write_text("def")
        assert port.written == ["abc", "def"]

    @pytest.mark.asyncio
    async def test_fail_with_raises_without_appending(self) -> None:
        port = FakeClipboardPort(fail_with=PermissionError("denied"))
        with pytest.raises(PermissionError, match="denied"):
            await port.write_text("abc")
        assert port.written == []

    @pytest.mark.asyncio
    async def test_result_exposure_via_test_renderer(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-clipboard-fake-page"))
        def Page(ctx: ComponentContext[None]) -> Any:
            return html.DIV({}, "page")

        with TestRenderer.render(Page) as result:
            port = result.clipboard_port
            assert isinstance(port, FakeClipboardPort)
            assert port.noop is False
            await port.write_text("abc")
            assert port.written == ["abc"]
