from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from webcompy.ports._browser import _host as browser_host_module
from webcompy.ports._browser._host import BrowserHostPort
from webcompy_server.ports import ServerHostPort
from webcompy_testing import FakeBrowserDOMPort, FakeBrowserHostPort


class _TrackedProxy:
    def __init__(self, fn: Any) -> None:
        self._fn = fn
        self.destroyed = False

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        assert not self.destroyed
        return self._fn(*args, **kwargs)

    def destroy(self) -> None:
        self.destroyed = True


class TestBrowserHostPort:
    def _make_port(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> tuple[BrowserHostPort, list[tuple[Any, int]], list[_TrackedProxy]]:
        scheduled: list[tuple[Any, int]] = []
        proxies: list[_TrackedProxy] = []

        def _create_proxy(fn: Any) -> _TrackedProxy:
            proxy = _TrackedProxy(fn)
            proxies.append(proxy)
            return proxy

        import sys
        from types import ModuleType

        pyodide_mod = ModuleType("pyodide")
        ffi_mod = ModuleType("pyodide.ffi")
        ffi_mod.create_proxy = _create_proxy  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
        monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)

        fake_browser = SimpleNamespace(
            pyodide=SimpleNamespace(ffi=ffi_mod),
            window=SimpleNamespace(setTimeout=lambda cb, delay: scheduled.append((cb, delay))),
        )
        monkeypatch.setattr(browser_host_module, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_host_module, "_raw_browser", fake_browser)
        return BrowserHostPort(), scheduled, proxies

    def test_schedule_macro_task_wraps_callback_in_self_destroying_proxy(self, monkeypatch: pytest.MonkeyPatch) -> None:
        port, scheduled, proxies = self._make_port(monkeypatch)
        calls: list[str] = []

        port.schedule_macro_task(lambda: calls.append("ran"))

        assert len(scheduled) == 1
        cb, delay = scheduled[0]
        assert delay == 0
        assert isinstance(cb, _TrackedProxy)
        assert proxies == [cb]
        assert not cb.destroyed

        cb()
        assert calls == ["ran"]
        assert cb.destroyed

    def test_schedule_macro_task_destroys_proxy_when_callback_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        port, scheduled, _ = self._make_port(monkeypatch)

        def _boom() -> None:
            raise RuntimeError("boom")

        port.schedule_macro_task(_boom)
        cb, _ = scheduled[0]
        assert isinstance(cb, _TrackedProxy)
        with pytest.raises(RuntimeError, match="boom"):
            cb()
        assert cb.destroyed


class TestServerHostPort:
    def test_add_window_event_listener_returns_cleanup(self):
        host = ServerHostPort()
        remove = host.add_window_event_listener("resize", lambda _ev: None)
        assert callable(remove)
        remove()


class TestFakeBrowserHostPort:
    def test_add_window_event_listener_returns_cleanup(self):
        host = FakeBrowserHostPort()
        remove = host.add_window_event_listener("resize", lambda _ev: None)
        assert callable(remove)
        remove()

    def test_window_event_listener_cleanup_is_idempotent(self):
        host = FakeBrowserHostPort()
        remove = host.add_window_event_listener("resize", lambda _ev: None)
        remove()
        remove()

    def test_dispatch_window_event_invokes_registered_handlers(self):
        host = FakeBrowserHostPort()
        calls: list[Any] = []
        host.add_window_event_listener("resize", lambda ev: calls.append(ev))
        host.dispatch_window_event("resize", {"innerWidth": 800})
        assert calls == [{"innerWidth": 800}]

    def test_dispatch_window_event_skips_handler_removed_during_dispatch(self):
        host = FakeBrowserHostPort()
        calls: list[str] = []
        remove_other = None

        def remover(_ev: Any) -> None:
            assert remove_other is not None
            remove_other()
            calls.append("remover")

        host.add_window_event_listener("resize", remover)
        remove_other = host.add_window_event_listener("resize", lambda _ev: calls.append("removed"))
        host.add_window_event_listener("resize", lambda _ev: calls.append("kept"))
        host.dispatch_window_event("resize", None)
        assert calls == ["remover", "kept"]


class TestFakeBrowserDOMPort:
    def test_add_document_event_listener_returns_cleanup(self):
        dom = FakeBrowserDOMPort()
        remove = dom.add_document_event_listener("visibilitychange", lambda _ev: None)
        assert callable(remove)
        remove()

    def test_document_event_listener_cleanup_is_idempotent(self):
        dom = FakeBrowserDOMPort()
        remove = dom.add_document_event_listener("visibilitychange", lambda _ev: None)
        remove()
        remove()

    def test_dispatch_document_event_invokes_registered_handlers(self):
        dom = FakeBrowserDOMPort()
        calls: list[Any] = []
        dom.add_document_event_listener("visibilitychange", lambda ev: calls.append(ev))
        dom.dispatch_document_event("visibilitychange", {"state": "hidden"})
        assert calls == [{"state": "hidden"}]

    def test_dispatch_document_event_skips_handler_removed_during_dispatch(self):
        dom = FakeBrowserDOMPort()
        calls: list[str] = []
        remove_other = None

        def remover(_ev: Any) -> None:
            assert remove_other is not None
            remove_other()
            calls.append("remover")

        dom.add_document_event_listener("visibilitychange", remover)
        remove_other = dom.add_document_event_listener("visibilitychange", lambda _ev: calls.append("removed"))
        dom.add_document_event_listener("visibilitychange", lambda _ev: calls.append("kept"))
        dom.dispatch_document_event("visibilitychange", None)
        assert calls == ["remover", "kept"]
