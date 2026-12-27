from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, cast

import httpx
import pytest
from starlette.applications import Starlette
from starlette.routing import Route, WebSocketRoute
from starlette.testclient import TestClient

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.di import DIScope, InjectKey, inject, provide
from webcompy.elements import raw as html
from webcompy.rpc import (
    Procedure,
    ProcedureRegistry,
    RpcHttpClient,
    RpcRequestContext,
    RpcResponseMeta,
    RpcResponseMetaError,
    StreamingProcedure,
)
from webcompy_server import ServerRpcCall, configure_server_context
from webcompy_server._asgi import _assemble_ssr_asgi
from webcompy_server.ports._fetch import ServerFetchPort
from webcompy_server.rpc import create_dispatcher_app, create_rpc_ws_endpoint

_ENTRY_KEY: InjectKey[str] = InjectKey("entry_local")
_SHARED_KEY: InjectKey[str] = InjectKey("shared_service")


@dataclass
class _Empty:
    pass


@dataclass
class _Val:
    v: str


@pytest.mark.asyncio
async def test_http_unary_batch_di_isolation_headers_cookies_and_asgi_state() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    server_scope.provide(_SHARED_KEY, "shared-db")
    cleanup_log: list[str] = []

    p1 = Procedure("p1", _Empty, dict)
    p2 = Procedure("p2", _Empty, dict)
    n1 = Procedure("n1", _Empty, int)

    @reg.bind(p1)
    async def _p1(_p: _Empty) -> dict:
        ctx = inject(RpcRequestContext)
        meta = inject(RpcResponseMeta)
        stack = inject(contextlib.AsyncExitStack)

        async def _clean() -> None:
            cleanup_log.append(f"p1:{inject(_ENTRY_KEY)}")

        stack.push_async_callback(_clean)
        provide(_ENTRY_KEY, "e1")
        meta.set_header("X-Batch-1", "ok")
        meta.set_header("Cache-Control", "private, no-store")
        return {
            "transport": ctx.transport,
            "auth": ctx.header("Authorization"),
            "cookie": ctx.cookies.get("sid"),
            "tags": list(ctx.query_params.get("tag", ())),
            "state": ctx.asgi_state.get("user_id"),
            "shared": inject(_SHARED_KEY),
        }

    @reg.bind(p2)
    async def _p2(_p: _Empty) -> dict:
        meta = inject(RpcResponseMeta)
        meta.set_cookie("sid", "rotated", httponly=True, secure=True, samesite="strict")
        return {"leaked": inject(_ENTRY_KEY, default=None)}

    @reg.bind(n1)
    async def _n1(_p: _Empty) -> int:
        inject(RpcResponseMeta).set_header("X-Notify", "yes")
        return 1

    dispatcher = create_dispatcher_app(reg, parent_scope=server_scope)

    async def _asgi_with_state(scope, receive, send):
        scope["state"] = {"user_id": "u-1"}
        await dispatcher(scope, receive, send)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_asgi_with_state), base_url="http://test") as client:
        resp = await client.post(
            "/_webcompy-rpc?tenant=acme&tag=a&tag=b",
            headers={"Authorization": "Bearer tok", "Cookie": "sid=xyz"},
            json=[
                {"jsonrpc": "2.0", "method": "p1", "params": {}, "id": 1},
                {"jsonrpc": "2.0", "method": "p2", "params": {}, "id": 2},
            ],
        )
        assert resp.status_code == 200
        assert resp.headers["x-batch-1"] == "ok"
        assert resp.headers["cache-control"] == "private, no-store"
        assert "sid=rotated" in resp.headers["set-cookie"]
        data = resp.json()
        assert data[0]["result"] == {
            "transport": "http",
            "auth": "Bearer tok",
            "cookie": "xyz",
            "tags": ["a", "b"],
            "state": "u-1",
            "shared": "shared-db",
        }
        assert data[1]["result"] == {"leaked": None}
        assert cleanup_log == ["p1:e1"]

        notify_resp = await client.post(
            "/_webcompy-rpc",
            json={"jsonrpc": "2.0", "method": "n1", "params": {}},
        )
        assert notify_resp.status_code == 204
        assert notify_resp.headers["x-notify"] == "yes"

    assert len(server_scope._children) == 0


@pytest.mark.asyncio
async def test_sse_stream_di_middleware_order_and_locked_response_meta() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    lifecycle: list[str] = []

    stream_ok = StreamingProcedure("stream_ok", _Empty, int)
    stream_meta_fail = StreamingProcedure("stream_meta_fail", _Empty, int)

    @reg.bind(stream_ok)
    async def _stream_ok(_p: _Empty) -> AsyncIterator[int]:
        ctx = inject(RpcRequestContext)
        assert ctx.transport == "sse"
        stack = inject(contextlib.AsyncExitStack)

        async def _clean() -> None:
            lifecycle.append("stack:closed")

        stack.push_async_callback(_clean)
        lifecycle.append("gen:start")
        yield 1
        yield 2
        lifecycle.append("gen:end")

    @reg.bind(stream_meta_fail)
    async def _stream_meta_fail(_p: _Empty) -> AsyncIterator[int]:
        inject(RpcResponseMeta).set_cookie("sid", "nope")
        yield 1

    async def mw_outer(call: ServerRpcCall, next_call):
        lifecycle.append("outer:enter")
        try:
            return await next_call(call)
        finally:
            lifecycle.append("outer:exit")

    async def mw_inner(call: ServerRpcCall, next_call):
        lifecycle.append("inner:enter")
        try:
            return await next_call(call)
        finally:
            lifecycle.append("inner:exit")

    dispatcher = create_dispatcher_app(reg, parent_scope=server_scope, middlewares=[mw_outer, mw_inner])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dispatcher), base_url="http://test") as client:
        r = await client.post(
            "/_webcompy-rpc",
            json={"jsonrpc": "2.0", "method": "stream_ok", "params": {}, "id": 1, "stream": True},
        )
        assert r.status_code == 200
        assert "event: item" in r.text
        assert "event: done" in r.text

        r_err = await client.post(
            "/_webcompy-rpc",
            json={"jsonrpc": "2.0", "method": "stream_meta_fail", "params": {}, "id": 2, "stream": True},
        )
        assert r_err.status_code == 200
        assert "event: error" in r_err.text

    assert lifecycle[:6] == [
        "outer:enter",
        "inner:enter",
        "gen:start",
        "gen:end",
        "inner:exit",
        "outer:exit",
    ]
    assert "stack:closed" in lifecycle
    assert len(server_scope._children) == 0


@pytest.mark.asyncio
async def test_sse_stream_pre_start_cancellation_leaks_zero_scopes(monkeypatch: pytest.MonkeyPatch) -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    started: list[str] = []

    slow_sse = StreamingProcedure("slow_sse", _Empty, int)

    @reg.bind(slow_sse)
    async def _slow_sse(_p: _Empty) -> AsyncIterator[int]:
        started.append("started")
        yield 1

    real_create_task = asyncio.create_task

    def _cancel_pump_before_start(coro: Any, *args: Any, **kwargs: Any) -> asyncio.Task[Any]:
        task = real_create_task(coro, *args, **kwargs)
        if getattr(coro, "__qualname__", "").endswith("_run_pump"):
            task.cancel()
        return task

    monkeypatch.setattr(asyncio, "create_task", _cancel_pump_before_start)

    dispatcher = create_dispatcher_app(reg, parent_scope=server_scope)
    body = json.dumps({"jsonrpc": "2.0", "method": "slow_sse", "params": {}, "id": 1, "stream": True}).encode("utf-8")
    sent_body = False
    never = asyncio.Event()

    async def receive() -> dict[str, Any]:
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body, "more_body": False}
        await never.wait()
        return {"type": "http.disconnect"}

    async def send(_message: dict[str, Any]) -> None:
        return None

    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/_webcompy-rpc",
        "headers": [(b"content-type", b"application/json")],
        "query_string": b"",
    }
    await dispatcher(scope, receive, send)

    assert started == []
    assert len(server_scope._children) == 0


@pytest.mark.asyncio
async def test_sse_stream_mid_stream_disconnect_cleans_stack_and_scope() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    cleaned = False

    long_sse = StreamingProcedure("long_sse", _Empty, int)

    @reg.bind(long_sse)
    async def _long_sse(_p: _Empty) -> AsyncIterator[int]:
        stack = inject(contextlib.AsyncExitStack)

        async def _cleanup() -> None:
            nonlocal cleaned
            cleaned = True

        stack.push_async_callback(_cleanup)
        yield 1
        await asyncio.sleep(10)
        yield 2

    dispatcher = create_dispatcher_app(reg, parent_scope=server_scope)
    body = json.dumps({"jsonrpc": "2.0", "method": "long_sse", "params": {}, "id": 1, "stream": True}).encode("utf-8")
    sent_body = False
    disconnect_event = asyncio.Event()

    async def receive() -> dict[str, Any]:
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body, "more_body": False}
        await disconnect_event.wait()
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        if message["type"] == "http.response.body" and b"event: item" in message.get("body", b""):
            disconnect_event.set()

    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/_webcompy-rpc",
        "headers": [(b"content-type", b"application/json")],
        "query_string": b"",
    }
    await dispatcher(scope, receive, send)

    assert cleaned is True
    assert len(server_scope._children) == 0


def test_ws_rpc_handshake_cookies_locked_meta_and_stream_cancel_cleanup() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    cleaned_stream = False

    get_session = Procedure("get_session", _Empty, dict)
    try_cookie = Procedure("try_cookie", _Empty, str)
    slow_stream = StreamingProcedure("slow_stream", _Empty, int)

    @reg.bind(get_session)
    async def _get_session(_p: _Empty) -> dict:
        ctx = inject(RpcRequestContext)
        return {"transport": ctx.transport, "session": ctx.cookies.get("session")}

    @reg.bind(try_cookie)
    async def _try_cookie(_p: _Empty) -> str:
        try:
            inject(RpcResponseMeta).set_header("X-Test", "1")
        except RpcResponseMetaError:
            return "locked"
        return "mutated"

    @reg.bind(slow_stream)
    async def _slow_stream(_p: _Empty) -> AsyncIterator[int]:
        nonlocal cleaned_stream
        ctx = inject(RpcRequestContext)
        assert ctx.cookies.get("session") == "ws-tok"
        stack = inject(contextlib.AsyncExitStack)

        async def _clean() -> None:
            nonlocal cleaned_stream
            cleaned_stream = True

        stack.push_async_callback(_clean)
        yield 1
        await asyncio.sleep(10)
        yield 2

    asgi = Starlette(
        routes=[
            Route("/_webcompy-rpc", create_dispatcher_app(reg, parent_scope=server_scope), methods=["POST"]),
            WebSocketRoute("/_webcompy-rpc", create_rpc_ws_endpoint(reg, parent_scope=server_scope)),
        ]
    )
    with (
        TestClient(asgi) as client,
        client.websocket_connect("/_webcompy-rpc", headers={"cookie": "session=ws-tok"}) as ws,
    ):
        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "get_session", "params": {}, "id": 1}))
        assert json.loads(ws.receive_text())["result"] == {"transport": "ws", "session": "ws-tok"}

        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "try_cookie", "params": {}, "id": 2}))
        assert json.loads(ws.receive_text())["result"] == "locked"

        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "slow_stream", "params": {}, "id": 3, "stream": True}))
        ack = json.loads(ws.receive_text())
        stream_id = ack["result"]["stream_id"]
        item1 = json.loads(ws.receive_text())
        assert item1["params"]["data"] == 1
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"stream_id": stream_id}})
        )

    assert cleaned_stream is True
    assert len(server_scope._children) == 0


@pytest.mark.asyncio
async def test_ssr_self_site_header_forwarding_and_external_isolation() -> None:
    from webcompy.components import use_async_result
    from webcompy.signal import Computed
    from webcompy_server import generate_html

    whoami = Procedure("whoami", _Empty, _Val)
    client_rpc = RpcHttpClient()

    @define_component()
    def TestRoot(_ctx):
        res = use_async_result(cast("Any", lambda: whoami(client_rpc, _Empty())))
        label = Computed(lambda: res.data.value.v if res.data.value is not None else "loading")
        return html.DIV({"id": "user"}, label)

    app = WebComPyApp(root_component=TestRoot, config=WebComPyAppConfig())
    configure_server_context(app)

    @app.rpc.bind(whoami)
    async def _whoami(_p: _Empty) -> _Val:
        ctx = inject(RpcRequestContext)
        return _Val(f"{ctx.cookies.get('sid', 'none')}|{ctx.header('authorization', 'none')}")

    from functools import partial

    html_gen = partial(
        generate_html,
        app_package_name="test_app",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_app-0.0.1-py3-none-any.whl",
    )
    asgi = _assemble_ssr_asgi(app, html_generator=html_gen, hash_cache=[])

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url="http://test") as http_client:
        r1 = await http_client.get("/", headers={"Cookie": "sid=user-1", "Authorization": "Bearer tok-1"})
        r2 = await http_client.get("/", headers={"Cookie": "sid=user-2", "Authorization": "Bearer tok-2"})
        assert "user-1|Bearer tok-1" in r1.text
        assert "user-2|Bearer tok-2" in r2.text

    # External URLs must NEVER receive forwarded Cookie / Authorization headers
    captured_external_headers: dict[str, str] = {}

    def _external_handler(request: httpx.Request) -> httpx.Response:
        captured_external_headers.update(dict(request.headers))
        return httpx.Response(200, text="public")

    ext_client = httpx.AsyncClient(transport=httpx.MockTransport(_external_handler))
    port = ServerFetchPort(external_client=ext_client)
    cloned = port._clone_for_context(forwarded_headers={"cookie": "sid=secret", "authorization": "Bearer secret"})
    res = await cloned.fetch("https://api.example.com/public")
    assert res.text == "public"
    assert "cookie" not in {k.lower() for k in captured_external_headers}
    assert "authorization" not in {k.lower() for k in captured_external_headers}
    await ext_client.aclose()


@pytest.mark.asyncio
async def test_ssr_rpc_set_cookie_does_not_leak_across_requests() -> None:
    from functools import partial

    from webcompy.components import use_async_result
    from webcompy.signal import Computed
    from webcompy_server import generate_html

    issue_or_read = Procedure("issue_or_read", _Empty, _Val)
    client_rpc = RpcHttpClient()

    @define_component()
    def TestCookieRoot(_ctx):
        res = use_async_result(cast("Any", lambda: issue_or_read(client_rpc, _Empty())))
        label = Computed(lambda: res.data.value.v if res.data.value is not None else "loading")
        return html.DIV({"id": "cookie-check"}, label)

    app = WebComPyApp(root_component=TestCookieRoot, config=WebComPyAppConfig())
    configure_server_context(app)

    @app.rpc.bind(issue_or_read)
    async def _issue_or_read(_p: _Empty) -> _Val:
        ctx = inject(RpcRequestContext)
        meta = inject(RpcResponseMeta)
        if ctx.header("authorization") == "Bearer user-a":
            meta.set_cookie("session", "secret-a", path="/")
            return _Val("issued-a")
        return _Val(f"seen:{ctx.cookies.get('session', 'none')}")

    html_gen = partial(
        generate_html,
        app_package_name="test_cookie_app",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_cookie_app-0.0.1-py3-none-any.whl",
    )
    asgi = _assemble_ssr_asgi(app, html_generator=html_gen, hash_cache=[])

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url="http://test") as http_client:
        r_a = await http_client.get("/", headers={"Authorization": "Bearer user-a"})
        assert "issued-a" in r_a.text
        r_b = await http_client.get("/")
        assert "seen:none" in r_b.text
        assert "secret-a" not in r_b.text


@pytest.mark.asyncio
async def test_cookie_header_with_malformed_token_does_not_drop_subsequent_cookies() -> None:
    reg = ProcedureRegistry()
    read_cookies = Procedure("read_cookies", _Empty, dict)

    @reg.bind(read_cookies)
    async def _read_cookies(_p: _Empty) -> dict:
        ctx = inject(RpcRequestContext)
        return dict(ctx.cookies)

    dispatcher = create_dispatcher_app(reg)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dispatcher), base_url="http://test") as client:
        res = await client.post(
            "/_webcompy-rpc",
            headers={"Cookie": 'a=1; bad:name=ignored; session="secret-val"'},
            json={"jsonrpc": "2.0", "method": "read_cookies", "params": {}, "id": 1},
        )
    assert res.status_code == 200
    cookies = res.json()["result"]
    assert cookies["a"] == "1"
    assert cookies["session"] == "secret-val"
