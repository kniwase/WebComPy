# browser-dualrun: skip
"""Tests for lazy optional port provisioning in BrowserRenderContext and ServerRenderContext."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.app._render_context import BrowserRenderContext
from webcompy.di._keys import RPC_MIDDLEWARE_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.plugin._plugin import WebComPyPlugin
from webcompy.ports._keys import (
    COOKIE_PORT_KEY,
    CUSTOM_ELEMENT_PORT_KEY,
    DOM_PORT_KEY,
    EVENT_SOURCE_PORT_KEY,
    FETCH_MIDDLEWARE_KEY,
    FETCH_PORT_KEY,
    MARKDOWN_PORT_KEY,
    MEDIA_QUERY_PORT_KEY,
    RESOURCE_PORT_KEY,
    STORAGE_PORT_KEY,
    TRANSITION_PORT_KEY,
    WEBSOCKET_PORT_KEY,
    WORKER_PORT_KEY,
)
from webcompy.ports._middleware import FetchRequest, _MiddlewareFetchPort, add_fetch_middleware
from webcompy.ports._resource import ResourcePort

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def _stub_core_browser_ports(monkeypatch, fake_dom: MagicMock | None = None) -> MagicMock:
    dom = fake_dom or MagicMock()
    dom.query_selector.return_value = None
    for mod, cls, kwargs in (
        ("webcompy.ports._browser._async_scheduler", "BrowserAsyncSchedulerPort", {}),
        ("webcompy.ports._browser._ffi", "BrowserFFIPort", {}),
        ("webcompy.ports._browser._history", "BrowserHistoryPort", {}),
        ("webcompy.ports._browser._host", "BrowserHostPort", {}),
    ):
        monkeypatch.setattr(f"{mod}.{cls}", MagicMock(**kwargs))
    monkeypatch.setattr("webcompy.ports._browser._dom.BrowserDOMPort", MagicMock(return_value=dom))
    return dom


pytestmark = pytest.mark.spec("INV-ARCH-012")


def test_server_render_context_defers_markdown_and_optional_port_factories_in_subprocess() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "\n".join(
                [
                    "import json, sys",
                    "from webcompy.app import WebComPyApp, WebComPyAppConfig",
                    "from webcompy.components import define_component",
                    "from webcompy_server._context import ServerRenderContext",
                    "from webcompy.ports._keys import (",
                    "    COOKIE_PORT_KEY, CUSTOM_ELEMENT_PORT_KEY, EVENT_SOURCE_PORT_KEY,",
                    "    FETCH_MIDDLEWARE_KEY, MARKDOWN_PORT_KEY, MEDIA_QUERY_PORT_KEY,",
                    "    TRANSITION_PORT_KEY, WEBSOCKET_PORT_KEY, WORKER_PORT_KEY,",
                    ")",
                    "@define_component('lazy-ssr-root')",
                    "def LazySsrRoot(ctx):",
                    "    from webcompy.elements import raw as html",
                    "    return html.DIV({}, 'hi')",
                    "app = WebComPyApp(root_component=LazySsrRoot, config=WebComPyAppConfig(), _render_context_class=ServerRenderContext)",
                    "ctx = app.create_render_context('/')",
                    "try:",
                    "    cookies = ctx.get_pending_set_cookie_headers()",
                    "    providers = ctx.di_scope._providers",
                    "    uninvoked = all(callable(providers[k]) and not isinstance(providers[k], type) for k in (",
                    "        COOKIE_PORT_KEY, CUSTOM_ELEMENT_PORT_KEY, EVENT_SOURCE_PORT_KEY,",
                    "        FETCH_MIDDLEWARE_KEY, MARKDOWN_PORT_KEY, MEDIA_QUERY_PORT_KEY,",
                    "        TRANSITION_PORT_KEY, WEBSOCKET_PORT_KEY, WORKER_PORT_KEY,",
                    "    ))",
                    "    cookie_still_uninvoked = providers[COOKIE_PORT_KEY] is ctx._lazy_cookie_factory",
                    "    has_md_before = 'webcompy.template._markdown_default' in sys.modules",
                    "    first_md = ctx.di_scope.inject(MARKDOWN_PORT_KEY)",
                    "    second_md = ctx.di_scope.inject(MARKDOWN_PORT_KEY)",
                    "    has_md_after = 'webcompy.template._markdown_default' in sys.modules",
                    "    print(json.dumps({",
                    "        'cookies': cookies,",
                    "        'uninvoked': uninvoked,",
                    "        'cookie_still_uninvoked': cookie_still_uninvoked,",
                    "        'has_md_before': has_md_before,",
                    "        'has_md_after': has_md_after,",
                    "        'same_instance': first_md is second_md,",
                    "    }))",
                    "finally:",
                    "    ctx.dispose()",
                ]
            ),
        ],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout.strip())
    assert data["cookies"] == []
    assert data["uninvoked"] is True
    assert data["cookie_still_uninvoked"] is True
    assert data["has_md_before"] is False
    assert data["has_md_after"] is True
    assert data["same_instance"] is True


def test_browser_render_context_skips_importing_optional_ports_in_isolated_subprocess() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "\n".join(
                [
                    "import json, sys",
                    "from unittest.mock import MagicMock",
                    "from webcompy.app._config import WebComPyAppConfig",
                    "from webcompy.app._render_context import BrowserRenderContext",
                    "from webcompy.di._scope import DIScope",
                    "dom = MagicMock()",
                    "dom.query_selector.return_value = None",
                    "import webcompy.ports._browser._async_scheduler as _a",
                    "import webcompy.ports._browser._dom as _d",
                    "import webcompy.ports._browser._ffi as _f",
                    "import webcompy.ports._browser._history as _h",
                    "import webcompy.ports._browser._host as _ho",
                    "_a.BrowserAsyncSchedulerPort = MagicMock()",
                    "_d.BrowserDOMPort = MagicMock(return_value=dom)",
                    "_f.BrowserFFIPort = MagicMock()",
                    "_h.BrowserHistoryPort = MagicMock()",
                    "_ho.BrowserHostPort = MagicMock()",
                    "inst = BrowserRenderContext.__new__(BrowserRenderContext)",
                    "inst._di_scope = DIScope()",
                    "inst._config = WebComPyAppConfig(base_url='/')",
                    "inst._router = None",
                    "BrowserRenderContext._register_ports(inst)",
                    "BrowserRenderContext._assemble_fetch_middleware(inst)",
                    "optional = (",
                    "    'webcompy.ports._browser._cookie',",
                    "    'webcompy.ports._browser._custom_element',",
                    "    'webcompy.ports._browser._event_source',",
                    "    'webcompy.ports._browser._fetch',",
                    "    'webcompy.ports._browser._media_query',",
                    "    'webcompy.ports._browser._resource',",
                    "    'webcompy.ports._browser._storage',",
                    "    'webcompy.ports._browser._transition',",
                    "    'webcompy.ports._browser._websocket',",
                    "    'webcompy.ports._browser._worker',",
                    "    'webcompy.template._markdown_default',",
                    ")",
                    "loaded = [m for m in optional if m in sys.modules]",
                    "print(json.dumps({'loaded': loaded, 'dom_queries': dom.query_selector.call_count}))",
                ]
            ),
        ],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout.strip())
    assert data["loaded"] == []
    assert data["dom_queries"] == 0


def test_browser_render_context_registers_optional_ports_lazily_and_caches_on_inject(monkeypatch) -> None:
    fake_dom = _stub_core_browser_ports(monkeypatch)
    monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", False)

    instance = BrowserRenderContext.__new__(BrowserRenderContext)
    instance._di_scope = DIScope()
    instance._config = WebComPyAppConfig(base_url="/")
    instance._router = None

    BrowserRenderContext._register_ports(instance)
    BrowserRenderContext._assemble_fetch_middleware(instance)

    fake_dom.query_selector.assert_not_called()
    for key in (
        COOKIE_PORT_KEY,
        CUSTOM_ELEMENT_PORT_KEY,
        EVENT_SOURCE_PORT_KEY,
        FETCH_PORT_KEY,
        RESOURCE_PORT_KEY,
        STORAGE_PORT_KEY,
        MEDIA_QUERY_PORT_KEY,
        MARKDOWN_PORT_KEY,
        TRANSITION_PORT_KEY,
        WEBSOCKET_PORT_KEY,
        WORKER_PORT_KEY,
        FETCH_MIDDLEWARE_KEY,
        RPC_MIDDLEWARE_KEY,
    ):
        raw = instance._di_scope._providers[key]
        assert callable(raw) and not isinstance(raw, type), f"Expected lazy factory for {key}"

    # Injecting twice returns the exact same cached instance.
    monkeypatch.setattr("webcompy.ports._browser._resource.is_live_client", lambda: True)
    res1 = instance._di_scope.inject(RESOURCE_PORT_KEY)
    res2 = instance._di_scope.inject(RESOURCE_PORT_KEY)
    assert isinstance(res1, ResourcePort)
    assert res1 is res2
    fake_dom.query_selector.assert_called_once_with('meta[name="webcompy-resource-version"]')


def test_load_hydration_payload_skips_fetch_port_when_fetches_empty(monkeypatch) -> None:
    import webcompy.hydration._payload as payload_mod

    data_el = MagicMock()
    data_el.textContent = json.dumps({"__webcompy_transfer_version__": 3})
    dom_port = MagicMock()
    dom_port.query_selector.return_value = data_el

    fake_payload = MagicMock()
    fake_payload.fetches = {}
    fake_payload.async_results = {}
    fake_payload.signals = {}
    fake_payload.resources = {}
    monkeypatch.setattr(payload_mod, "deserialize_payload", MagicMock(return_value=fake_payload))

    scope = DIScope()
    scope.provide(DOM_PORT_KEY, dom_port)
    fetch_calls = 0

    def _fail_if_called():
        nonlocal fetch_calls
        fetch_calls += 1
        return MagicMock()

    scope.provide(FETCH_PORT_KEY, _fail_if_called)

    instance = BrowserRenderContext.__new__(BrowserRenderContext)
    instance._di_scope = scope

    BrowserRenderContext._load_hydration_payload(instance)

    assert fetch_calls == 0
    assert callable(scope._providers[FETCH_PORT_KEY])


def test_load_hydration_payload_populates_fetch_port_when_fetches_present(monkeypatch) -> None:
    import webcompy.hydration._payload as payload_mod

    data_el = MagicMock()
    data_el.textContent = json.dumps({"__webcompy_transfer_version__": 3})
    dom_port = MagicMock()
    dom_port.query_selector.return_value = data_el

    fake_payload = MagicMock()
    fake_payload.fetches = {"/api/hello": {"status": 200}}
    fake_payload.async_results = {}
    fake_payload.signals = {}
    fake_payload.resources = {}
    monkeypatch.setattr(payload_mod, "deserialize_payload", MagicMock(return_value=fake_payload))

    fake_fetch = MagicMock()
    scope = DIScope()
    scope.provide(DOM_PORT_KEY, dom_port)
    scope.provide(FETCH_PORT_KEY, lambda: fake_fetch)

    instance = BrowserRenderContext.__new__(BrowserRenderContext)
    instance._di_scope = scope

    BrowserRenderContext._load_hydration_payload(instance)

    fake_fetch.populate_from_transfer.assert_called_once_with({"/api/hello": {"status": 200}})


def test_deferred_fetch_middleware_and_plugin_override_precedence() -> None:
    default_called = 0

    class _PluginFetchPort:
        pass

    plugin_port = _PluginFetchPort()

    class _OverrideFetchPlugin(WebComPyPlugin):
        name = "override-fetch"

        @staticmethod
        def get_providers():
            return {FETCH_PORT_KEY: plugin_port}

    app = WebComPyApp(root_component=cast("Any", lambda _: None), config=WebComPyAppConfig())
    app._plugin_manager._plugin_classes.append(_OverrideFetchPlugin)

    scope = DIScope()
    ctx = BrowserRenderContext.__new__(BrowserRenderContext)
    ctx._app = app
    ctx._config = app._config
    ctx._di_scope = scope
    ctx._disposed = False

    def _default_factory():
        nonlocal default_called
        default_called += 1
        return MagicMock()

    def _make_reg():
        from webcompy.ports._middleware import FetchMiddlewareRegistry

        return FetchMiddlewareRegistry()

    scope.provide(FETCH_PORT_KEY, _default_factory)
    scope.provide(FETCH_MIDDLEWARE_KEY, _make_reg)

    app._plugin_manager.init_render_context(ctx)
    BrowserRenderContext._assemble_fetch_middleware(ctx)

    assert default_called == 0
    assert callable(scope._providers[FETCH_PORT_KEY])

    token = _active_di_scope.set(scope)
    try:

        async def _mw(req: FetchRequest, nxt):
            return await nxt(req)

        add_fetch_middleware(_mw)
        resolved = scope.inject(FETCH_PORT_KEY)
        assert isinstance(resolved, _MiddlewareFetchPort)
        assert resolved._inner is plugin_port
        assert default_called == 0
    finally:
        _active_di_scope.reset(token)
