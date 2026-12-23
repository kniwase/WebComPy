from __future__ import annotations

import logging
from typing import Literal

from tests.unit.conftest import FakeBrowserModule, MockHistoryPort
from webcompy_server.ports._history import ServerHistoryPort


def _make_browser_port(mode: Literal["hash", "history"], base_url: str = ""):
    from webcompy.ports._browser._history import BrowserHistoryPort

    port = BrowserHistoryPort.__new__(BrowserHistoryPort)
    port._browser = FakeBrowserModule()
    port._mode = mode
    port._base_url = base_url.strip().strip("/")
    return port


class TestBuildUrl:
    def test_hash_mode(self):
        assert _make_browser_port("hash")._build_url("/about") == "#/about/"

    def test_hash_mode_root(self):
        assert _make_browser_port("hash")._build_url("/") == "#/"

    def test_hash_mode_query_preserved(self):
        assert _make_browser_port("hash")._build_url("/s/?q=1") == "#/s/?q=1"

    def test_history_mode_no_base(self):
        assert _make_browser_port("history")._build_url("/about") == "/about/"

    def test_history_mode_with_base(self):
        assert _make_browser_port("history", "/myapp")._build_url("/about") == "/myapp/about/"

    def test_history_mode_base_slashes_normalized(self):
        assert _make_browser_port("history", "/myapp/")._build_url("/about") == "/myapp/about/"


class TestNormalizePath:
    def test_hash_mode(self):
        port = _make_browser_port("hash")
        assert port._normalize_path("#/about/") == "/about/"
        assert port._normalize_path("#/about") == "/about/"
        assert port._normalize_path("/about/") == "/about/"

    def test_history_mode_no_base(self):
        port = _make_browser_port("history")
        assert port._normalize_path("/about") == "/about/"
        assert port._normalize_path("/about/") == "/about/"
        assert port._normalize_path("/") == "/"

    def test_history_mode_with_base(self):
        port = _make_browser_port("history", "/myapp")
        assert port._normalize_path("/myapp/about/") == "/about/"
        assert port._normalize_path("/myapp/about") == "/about/"
        assert port._normalize_path("/myapp/") == "/"
        assert port._normalize_path("/myapp") == "/"
        assert port._normalize_path("/myappx/about/") == "/myappx/about/"

    def test_query_preserved(self):
        port = _make_browser_port("hash")
        assert port._normalize_path("/search?q=1") == "/search/?q=1"


class TestPopstateNormalization:
    def test_on_popstate_passes_normalized_path_to_callback_and_scroll_manager(self):
        from unittest.mock import MagicMock

        port = _make_browser_port("history", "/myapp")
        port._value = "/"
        received: list[tuple[str, dict | None]] = []
        port.set_navigation_callback(lambda p, s: received.append((p, s)))
        manager = MagicMock()
        port._scroll_manager = manager
        port._browser.window.location.pathname = "/myapp/about/"
        port._browser.window.location.search = ""
        port._on_popstate(None)
        assert received == [("/about/", None)]
        manager.on_pop.assert_called_once_with("/", "/about/")

    def test_on_popstate_default_path_normalizes(self):
        from webcompy.ports._history import HistoryPort

        port = _make_browser_port("hash")
        HistoryPort.__init__(port, "/", mode="hash")
        port.set_navigation_callback(None)
        port._browser.window.location.hash = "#/about"
        port._on_popstate(None)
        assert port._value == "/about/"


class TestHistoryStateJsProxyConversion:
    def test_popstate_converts_js_proxy_with_to_py_without_to_dict(self):
        from webcompy.ports._history import HistoryPort

        class _FakeJsProxy:
            def __init__(self, value):
                self._value = value

            def to_py(self):
                return self._value

        port = _make_browser_port("history")
        HistoryPort.__init__(port, "/", mode="history")
        port._browser.window.location.pathname = "/next/"
        port._browser.window.location.search = ""
        port._browser.window.history._state = _FakeJsProxy({"scroll": 120})
        received: list[tuple[str, dict | None]] = []
        port.set_navigation_callback(lambda p, s: received.append((p, s)))

        port._on_popstate(None)
        assert received == [("/next/", {"scroll": 120})]

    def test_refresh_from_window_handles_to_py_dict_non_dict_and_error(self, monkeypatch):
        from webcompy.ports._history import HistoryPort

        class _FakeJsProxy:
            def __init__(self, value=None, exc: Exception | None = None):
                self._value = value
                self._exc = exc

            def to_py(self):
                if self._exc is not None:
                    raise self._exc
                return self._value

        warnings: list[object] = []
        monkeypatch.setattr("webcompy.logging.warn", lambda *args: warnings.append(args))

        port = _make_browser_port("history")
        HistoryPort.__init__(port, "/", mode="history")
        port._browser.window.location.pathname = "/one"
        port._browser.window.location.search = ""

        port._browser.window.history._state = _FakeJsProxy({"k": "v"})
        port.refresh_from_window()
        assert port._state == {"k": "v"}

        port._browser.window.history._state = _FakeJsProxy(["not", "a", "dict"])
        port.refresh_from_window()
        assert port._state is None

        port._browser.window.history._state = {"direct": True}
        port.refresh_from_window()
        assert port._state == {"direct": True}

        port._browser.window.history._state = _FakeJsProxy(exc=RuntimeError("ffi boom"))
        port.refresh_from_window()
        assert port._state is None
        assert len(warnings) == 1

        port._browser.window.history._state = None
        port.refresh_from_window()
        assert port._state is None

        monkeypatch.setattr("webcompy.ports._browser._history.is_js_none", lambda _v: True)
        port._browser.window.history._state = _FakeJsProxy({"ignored": 1})
        port.refresh_from_window()
        assert port._state is None


class TestInitialPathNormalization:
    def _install_fake_ffi(self, monkeypatch):
        import sys
        from types import ModuleType

        pyodide_mod = ModuleType("pyodide")
        ffi_mod = ModuleType("pyodide.ffi")
        ffi_mod.create_proxy = lambda fn: fn  # type: ignore[attr-defined]
        ffi_mod.to_js = lambda val, **_kw: val  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
        monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)

    def test_ctor_initial_path_normalized(self, monkeypatch):
        from webcompy.ports._browser._history import BrowserHistoryPort

        self._install_fake_ffi(monkeypatch)
        fake = FakeBrowserModule()
        monkeypatch.setattr("webcompy.ports._browser._history.IS_BROWSER_MAIN", True)
        monkeypatch.setattr("webcompy.ports._browser._history._raw_browser", fake)
        fake.window.location.pathname = "/scroll-long"
        fake.window.location.search = ""
        fake.window.location.hash = ""
        hist = BrowserHistoryPort(mode="history")
        assert hist.value == "/scroll-long/"

    def test_ctor_initial_path_with_base_url_normalized(self, monkeypatch):
        from webcompy.ports._browser._history import BrowserHistoryPort

        self._install_fake_ffi(monkeypatch)
        fake = FakeBrowserModule()
        monkeypatch.setattr("webcompy.ports._browser._history.IS_BROWSER_MAIN", True)
        monkeypatch.setattr("webcompy.ports._browser._history._raw_browser", fake)
        fake.window.location.pathname = "/myapp/about"
        fake.window.location.search = ""
        fake.window.location.hash = ""
        hist = BrowserHistoryPort(mode="history", base_url="/myapp")
        assert hist.value == "/about/"


class TestBrowserPushReplace:
    def test_push_url_calls_pushState(self, monkeypatch):
        import sys
        from types import ModuleType, SimpleNamespace

        js_mod = ModuleType("js")
        js_mod.Object = SimpleNamespace(fromEntries=lambda v: v)  # type: ignore[attr-defined]
        pyodide_mod = ModuleType("pyodide")
        ffi_mod = ModuleType("pyodide.ffi")
        ffi_mod.to_js = lambda val, **_kw: val  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "js", js_mod)
        monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
        monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)

        port = _make_browser_port("hash")
        port.push_url("/about", {"k": "v"})
        port._browser.window.history.pushState.assert_called_once_with({"k": "v"}, None, "#/about/")

    def test_replace_url_calls_replaceState(self):
        port = _make_browser_port("history", "/myapp")
        port.replace_url("/login", None)
        port._browser.window.history.replaceState.assert_called_once_with(None, None, "/myapp/login/")

    def test_non_serializable_state_becomes_none(self, caplog):
        port = _make_browser_port("hash")
        with caplog.at_level(logging.WARNING):
            port.push_url("/about", {"bad": object()})  # type: ignore[dict-item]
        port._browser.window.history.pushState.assert_called_once_with(None, None, "#/about/")
        assert "json-serializable" in caplog.text


class TestNoOpPorts:
    def test_server_port_noop(self):
        port = ServerHistoryPort(mode="history")
        port.push_url("/x", None)
        port.replace_url("/x", None)

    def test_fake_recording(self):
        port = MockHistoryPort(mode="hash")
        port.push_url("/a", None)
        port.replace_url("/b", {"s": 1})
        assert port.pushed_urls == [("/a", None)]
        assert port.replaced_urls == [("/b", {"s": 1})]
