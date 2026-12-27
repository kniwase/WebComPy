from __future__ import annotations

import contextlib
import zipfile
from collections.abc import AsyncGenerator, AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.di import InjectKey, inject, provide
from webcompy.elements import raw as html
from webcompy.rpc import Procedure, RpcError
from webcompy_cli._wheel_builder import make_browser_webcompy_wheel
from webcompy_cli.config import WebComPyServerConfig
from webcompy_server import (
    ServerPlugin,
    ServerRpcCall,
    compose_server_lifespan,
    configure_server_context,
)
from webcompy_server._asgi import _assemble_ssr_asgi
from webcompy_server.contrib.fastapi import create_webcompy_lifespan

_POOL_KEY: InjectKey[str] = InjectKey("pool")
_CACHE_KEY: InjectKey[str] = InjectKey("cache")
_USER_KEY: InjectKey[str] = InjectKey("user")


@dataclass
class _Empty:
    pass


def _make_simple_app() -> WebComPyApp:
    @define_component()
    def TestRoot(_ctx):
        return html.DIV({}, *["ok"])

    return WebComPyApp(root_component=TestRoot, config=WebComPyAppConfig())


@pytest.mark.asyncio
async def test_server_plugin_ordered_startup_reverse_shutdown_and_di() -> None:
    events: list[str] = []

    class PoolPlugin(ServerPlugin):
        name = "pool"

        async def on_startup(self, scope) -> None:
            events.append("pool:start")
            scope.provide(_POOL_KEY, "pg-pool")

        async def on_shutdown(self, scope) -> None:
            events.append("pool:stop")

    class CachePlugin(ServerPlugin):
        name = "cache"

        async def on_startup(self, scope) -> None:
            events.append("cache:start")
            scope.provide(_CACHE_KEY, f"redis+{scope.inject(_POOL_KEY)}")

        async def on_shutdown(self, scope) -> None:
            events.append("cache:stop")

    app = _make_simple_app()
    configure_server_context(app)
    get_deps = Procedure("get_deps", _Empty, dict)

    @app.rpc.bind(get_deps)
    async def _get_deps(_p: _Empty) -> dict:
        return {"pool": inject(_POOL_KEY), "cache": inject(_CACHE_KEY)}

    async def _dummy_html(_ctx) -> str:
        return "<html></html>"

    asgi = _assemble_ssr_asgi(
        app,
        html_generator=_dummy_html,
        hash_cache=[],
        server_plugins=[PoolPlugin(), CachePlugin()],
    )

    with TestClient(asgi) as client:
        assert events == ["pool:start", "cache:start"]
        resp = client.post("/_webcompy-rpc", json={"jsonrpc": "2.0", "method": "get_deps", "params": {}, "id": 1})
        assert resp.status_code == 200
        assert resp.json()["result"] == {"pool": "pg-pool", "cache": "redis+pg-pool"}

    assert events == ["pool:start", "cache:start", "cache:stop", "pool:stop"]


@pytest.mark.asyncio
async def test_server_plugin_startup_failure_rolls_back_started_plugins() -> None:
    events: list[str] = []

    class PluginA(ServerPlugin):
        name = "a"

        async def on_startup(self, scope) -> None:
            events.append("a:start")

        async def on_shutdown(self, scope) -> None:
            events.append("a:stop")

    class PluginB(ServerPlugin):
        name = "b"

        async def on_startup(self, scope) -> None:
            events.append("b:start")
            raise RuntimeError("DB unreachable")

        async def on_shutdown(self, scope) -> None:
            events.append("b:stop")

    lifespan = compose_server_lifespan([PluginA(), PluginB()])
    with pytest.raises(RuntimeError, match="DB unreachable"):
        async with lifespan(None):
            pass

    assert events == ["a:start", "b:start", "a:stop"]
    assert lifespan.server_scope._disposed is True


@pytest.mark.asyncio
async def test_create_webcompy_lifespan_composes_with_host_lifespan() -> None:
    events: list[str] = []

    class DataPlugin(ServerPlugin):
        name = "data"

        async def on_startup(self, scope) -> None:
            events.append("plugin:start")

        async def on_shutdown(self, scope) -> None:
            events.append("plugin:stop")

    @contextlib.asynccontextmanager
    async def host_lifespan(_app) -> AsyncGenerator[None]:
        events.append("host:enter")
        try:
            yield
        finally:
            events.append("host:exit")

    composed = create_webcompy_lifespan(DataPlugin(), host_lifespan=host_lifespan)
    asgi = Starlette(lifespan=composed)
    with TestClient(asgi):
        assert events == ["plugin:start", "host:enter"]
    assert events == ["plugin:start", "host:enter", "host:exit", "plugin:stop"]


@pytest.mark.asyncio
async def test_lazy_startup_fallback_under_httpx_asgi_transport() -> None:
    started = 0

    class AuthPlugin(ServerPlugin):
        name = "auth"

        async def on_startup(self, scope) -> None:
            nonlocal started
            started += 1
            scope.provide(_POOL_KEY, "lazy-pool")

        def get_server_rpc_middlewares(self):
            async def mw(call: ServerRpcCall, next_call):
                if call.request_context.header("authorization") != "Bearer ok":
                    raise RpcError(-32001, "Invalid token")
                provide(_USER_KEY, "u-42")
                return await next_call(call)

            return (mw,)

    app = _make_simple_app()
    configure_server_context(app)
    who = Procedure("who", _Empty, dict)

    @app.rpc.bind(who)
    async def _who(_p: _Empty) -> dict:
        return {"pool": inject(_POOL_KEY), "user": inject(_USER_KEY)}

    async def _dummy_html(_ctx) -> str:
        return "<html></html>"

    asgi = _assemble_ssr_asgi(app, html_generator=_dummy_html, hash_cache=[], server_plugins=[AuthPlugin()])

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url="http://test") as client:
        r1 = await client.post("/_webcompy-rpc", json={"jsonrpc": "2.0", "method": "who", "params": {}, "id": 1})
        assert r1.json()["error"]["code"] == -32001
        r2 = await client.post(
            "/_webcompy-rpc",
            headers={"Authorization": "Bearer ok"},
            json={"jsonrpc": "2.0", "method": "who", "params": {}, "id": 2},
        )
        assert r2.json()["result"] == {"pool": "lazy-pool", "user": "u-42"}
    assert started == 1


def test_server_config_plugins_and_zero_presence_in_browser_wheel(tmp_path: Path) -> None:
    from webcompy_cli._utils import get_webcompy_packge_dir

    cfg = WebComPyServerConfig(plugins=lambda: [ServerPlugin()])
    assert callable(cfg.plugins)
    assert len(list(cast("Any", cfg.plugins()))) == 1

    wheel_path = make_browser_webcompy_wheel(get_webcompy_packge_dir(), tmp_path, "0.0.1")
    with zipfile.ZipFile(wheel_path) as zf:
        names = zf.namelist()
    assert not any("webcompy_server" in name for name in names)


@pytest.mark.asyncio
async def test_lifespan_reentry_after_shutdown_allocates_fresh_server_scope() -> None:
    from starlette.testclient import TestClient

    cycles: list[str] = []
    start_count = 0

    class CyclePlugin(ServerPlugin):
        name = "cycle"

        async def on_startup(self, scope) -> None:
            nonlocal start_count
            start_count += 1
            cycles.append(f"start:{start_count}")
            scope.provide(_POOL_KEY, f"pool-{start_count}")

        async def on_shutdown(self, scope) -> None:
            cycles.append(f"stop:{scope.inject(_POOL_KEY)}")

    lifespan = compose_server_lifespan([CyclePlugin()])
    first_scope = lifespan.server_scope
    async with lifespan(None):
        assert lifespan.server_scope is first_scope
        assert lifespan.server_scope.inject(_POOL_KEY) == "pool-1"
    assert first_scope._disposed is True

    async with lifespan(None):
        assert lifespan.server_scope is not first_scope
        assert lifespan.server_scope._disposed is False
        assert lifespan.server_scope.inject(_POOL_KEY) == "pool-2"
    assert lifespan.server_scope._disposed is True

    fa_lifespan = create_webcompy_lifespan(CyclePlugin())
    fa_first = fa_lifespan.server_scope
    async with fa_lifespan(None):
        assert fa_lifespan.server_scope is fa_first
    async with fa_lifespan(None):
        assert fa_lifespan.server_scope is not fa_first
        assert fa_lifespan.server_scope._disposed is False

    app = _make_simple_app()
    configure_server_context(app)
    get_pool = Procedure("get_pool", _Empty, str)

    @app.rpc.bind(get_pool)
    async def _get_pool(_p: _Empty) -> str:
        return inject(_POOL_KEY)

    async def _dummy_html(_ctx) -> str:
        return "<html></html>"

    asgi = _assemble_ssr_asgi(app, html_generator=_dummy_html, hash_cache=[], server_plugins=[CyclePlugin()])

    with TestClient(asgi) as c1:
        r1 = c1.post("/_webcompy-rpc", json={"jsonrpc": "2.0", "method": "get_pool", "params": {}, "id": 1})
        assert r1.status_code == 200
        first_pool = r1.json()["result"]

    with TestClient(asgi) as c2:
        r2 = c2.post("/_webcompy-rpc", json={"jsonrpc": "2.0", "method": "get_pool", "params": {}, "id": 2})
        assert r2.status_code == 200
        second_pool = r2.json()["result"]

    assert first_pool != second_pool


def test_shared_ws_subscription_uses_refreshed_server_scope_after_lifespan_reentry() -> None:
    import json

    from webcompy.rpc import Subscription

    start_count = 0

    class PoolCyclePlugin(ServerPlugin):
        name = "pool-cycle"

        async def on_startup(self, scope) -> None:
            nonlocal start_count
            start_count += 1
            scope.provide(_POOL_KEY, f"ws-pool-{start_count}")

    app = _make_simple_app()
    configure_server_context(app)
    feed = Subscription("pool_feed", _Empty, str)

    @app.rpc.bind(feed)
    async def _pool_feed(_p: _Empty) -> AsyncIterator[str]:
        yield inject(_POOL_KEY)

    async def _dummy_html(_ctx) -> str:
        return "<html></html>"

    asgi = _assemble_ssr_asgi(app, html_generator=_dummy_html, hash_cache=[], server_plugins=[PoolCyclePlugin()])

    def _subscribe_once() -> str:
        with TestClient(asgi) as client, client.websocket_connect("/_webcompy-rpc") as ws:
            ws.send_text(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "_webcompy.subscribe",
                        "params": {"method": "pool_feed", "params": {}},
                        "id": 1,
                    }
                )
            )
            ack = json.loads(ws.receive_text())
            assert ack["result"]["subscription_id"] is not None
            ev = json.loads(ws.receive_text())
            assert ev["method"] == "_webcompy.event"
            return ev["params"]["data"]

    first_val = _subscribe_once()
    second_val = _subscribe_once()
    assert first_val == "ws-pool-1"
    assert second_val == "ws-pool-2"
