"""Tests for StoragePort ABC and Browser/Server/FakeStoragePort implementations."""

from __future__ import annotations

import logging as std_logging
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ports._browser._storage as browser_storage_mod
from webcompy import use_local_storage, use_session_storage
from webcompy.di._scope import DIScope
from webcompy.exception import WebComPyException
from webcompy.ports import STORAGE_PORT_KEY, StoragePort
from webcompy.ports._browser._storage import BrowserStoragePort
from webcompy_server.ports import ServerStoragePort
from webcompy_testing import FakeStoragePort, create_test_app


class _FakeWebStorageArea:
    def __init__(self, initial: dict[str, str] | None = None, *, raise_on: str | None = None) -> None:
        self.data: dict[str, str] = dict(initial or {})
        self.raise_on = raise_on

    def getItem(self, key: str) -> str | None:
        if self.raise_on == "read":
            raise RuntimeError("SecurityError")
        return self.data.get(key)

    def setItem(self, key: str, value: str) -> None:
        if self.raise_on == "write":
            raise RuntimeError("QuotaExceededError")
        self.data[key] = value

    def removeItem(self, key: str) -> None:
        if self.raise_on == "remove":
            raise RuntimeError("SecurityError")
        self.data.pop(key, None)


class _FakeProxy:
    def __init__(self, handler: Any) -> None:
        self.handler = handler
        self.destroyed = False

    def __call__(self, event: Any) -> None:
        self.handler(event)

    def destroy(self) -> None:
        self.destroyed = True


class _FakeWindow:
    def __init__(self, local: _FakeWebStorageArea, session: _FakeWebStorageArea) -> None:
        self.localStorage = local
        self.sessionStorage = session
        self.listeners: dict[str, list[Any]] = {}

    def addEventListener(self, name: str, proxy: Any) -> None:
        self.listeners.setdefault(name, []).append(proxy)

    def removeEventListener(self, name: str, proxy: Any) -> None:
        self.listeners.get(name, []).remove(proxy)

    def dispatch_storage(self, key: str | None, new_value: str | None, area: Any = None) -> None:
        ev = SimpleNamespace(key=key, newValue=new_value, storageArea=area)
        for proxy in list(self.listeners.get("storage", [])):
            proxy(ev)


def test_storage_port_abc_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        cast("Any", StoragePort)()  # type: ignore[abstract]


def test_server_storage_port_is_marked_noop_and_skips_io() -> None:
    port = ServerStoragePort()
    assert port.noop is True
    assert port.get_item("local", "theme") is None
    port.set_item("local", "theme", '"dark"')
    port.set_item("session", "draft", '"hello"')
    port.remove_item("local", "theme")
    assert port.get_item("local", "theme") is None
    unsub = port.subscribe_storage("theme", lambda _: None)
    unsub()
    port.dispose()


def test_server_render_context_provisions_server_storage_port() -> None:
    from webcompy.components._generator import define_component
    from webcompy.elements import raw as html

    @define_component()
    def StorageRoot(_):
        return html.DIV({}, "ok")

    app = create_test_app(root_component=StorageRoot)
    ctx = app.create_render_context("/")
    try:
        port = ctx.di_scope.inject(STORAGE_PORT_KEY)
        assert isinstance(port, ServerStoragePort)
        assert port.noop is True
        with ctx.di_scope:
            sig = use_local_storage("theme", "light", sync_tabs=True)
            assert sig.value == "light"
    finally:
        ctx.dispose()


def test_browser_storage_port_requires_browser_environment() -> None:
    with pytest.raises(WebComPyException, match="browser environment"):
        BrowserStoragePort()


def test_browser_storage_port_crud_and_shared_listener_lifecycle(monkeypatch) -> None:
    import sys
    from types import ModuleType

    local = _FakeWebStorageArea({"theme": '"dark"'})
    session = _FakeWebStorageArea({"tab": '"1"'})
    win = _FakeWindow(local, session)
    pyodide_mod = ModuleType("pyodide")
    ffi_mod = ModuleType("pyodide.ffi")
    cast("Any", ffi_mod).is_none = lambda v: v is None  # type: ignore[attr-defined]
    cast("Any", ffi_mod).create_proxy = lambda fn: _FakeProxy(fn)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)
    fake_browser = SimpleNamespace(window=win, pyodide=SimpleNamespace(ffi=ffi_mod))

    monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(browser_storage_mod, "_raw_browser", fake_browser)

    port = BrowserStoragePort()
    assert port.noop is False
    assert port.get_item("local", "theme") == '"dark"'
    assert port.get_item("session", "tab") == '"1"'
    port.set_item("local", "accent", '"teal"')
    assert local.data["accent"] == '"teal"'
    port.remove_item("local", "accent")
    assert "accent" not in local.data

    events_a: list[str | None] = []
    events_b: list[str | None] = []
    unsub_a = port.subscribe_storage("k", events_a.append)
    unsub_b = port.subscribe_storage("m", events_b.append)
    assert len(win.listeners.get("storage", [])) == 1
    proxy = win.listeners["storage"][0]

    win.dispatch_storage("k", '"v1"', area=local)
    win.dispatch_storage("m", '"ignore-session"', area=session)
    assert events_a == ['"v1"']
    assert events_b == []

    win.dispatch_storage(None, None, area=local)
    assert events_a == ['"v1"', None]
    assert events_b == [None]

    unsub_a()
    unsub_a()
    assert len(win.listeners["storage"]) == 1
    assert not proxy.destroyed

    unsub_b()
    assert win.listeners["storage"] == []
    assert proxy.destroyed


def test_fake_storage_port_composables_and_cross_tab_clear() -> None:
    fake = FakeStoragePort(local_initial={"bad": "{invalid"}, session_initial={"draft": '"abc"'})
    scope = DIScope({STORAGE_PORT_KEY: fake})
    with scope:
        bad = use_local_storage("bad", lambda: {"ok": True}, sync_tabs=True)
        assert bad.value == {"ok": True}

        theme = use_local_storage("theme", "light", sync_tabs=True)
        draft = use_session_storage("draft", "")
        assert theme.value == "light"
        assert draft.value == "abc"

        theme.value = "dark"
        assert fake.local["theme"] == '"dark"'

        fake.set_calls.clear()
        fake.simulate_remote_storage_event("theme", '"system"')
        assert theme.value == "system"
        assert fake.set_calls == []

        fake.simulate_remote_storage_event(None, None)
        assert theme.value == "light"
        assert bad.value == {"ok": True}

    scope.dispose()


def test_fake_storage_port_quota_failure_is_non_fatal(caplog) -> None:
    fake = FakeStoragePort(fail_on_write=True)
    scope = DIScope({STORAGE_PORT_KEY: fake})
    with scope, caplog.at_level(std_logging.WARNING):
        sig = use_local_storage("k", 0)
        sig.value = 99
    assert sig.value == 99
    assert any("failed to write key" in r.message for r in caplog.records)
