from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

from starlette.applications import Starlette
from starlette.routing import WebSocketRoute
from starlette.testclient import TestClient

from webcompy.di import DIScope, InjectKey, inject, provide
from webcompy.rpc import ProcedureRegistry, RpcError, RpcRequestContext, Subscription
from webcompy_server._plugin import ServerRpcCall
from webcompy_server.rpc import _subscriptions as subs_mod
from webcompy_server.rpc import create_rpc_ws_endpoint

_TENANT_KEY: InjectKey[str | None] = InjectKey("tenant")


@dataclass
class _RegionParams:
    region: str = "ap-northeast-1"


@dataclass
class _MetricEvent:
    tenant: str
    seq: int


def _extract_hub(endpoint) -> subs_mod.SubscriptionHub:
    return next(c.cell_contents for c in endpoint.__closure__ if isinstance(c.cell_contents, subs_mod.SubscriptionHub))


def test_partitioned_subscription_isolates_tenants_and_replays_per_partition() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    started_streams: list[int] = []

    def current_tenant() -> str | None:
        return inject(_TENANT_KEY, default=None)

    metrics = Subscription("metrics", _RegionParams, _MetricEvent, replay_size=10, partition_key=current_tenant)

    @reg.bind(metrics)
    async def _metrics(p: _RegionParams) -> AsyncIterator[_MetricEvent]:
        stream_no = len(started_streams) + 1
        started_streams.append(stream_no)
        for i in range(1, 4):
            yield _MetricEvent(tenant=f"stream-{stream_no}", seq=i)
            await asyncio.sleep(0.01)
        await asyncio.sleep(5)

    async def auth_mw(call: ServerRpcCall, next_call):
        auth = call.request_context.header("authorization")
        if auth and auth.startswith("Bearer "):
            provide(_TENANT_KEY, auth.removeprefix("Bearer "))
        return await next_call(call)

    endpoint = create_rpc_ws_endpoint(reg, parent_scope=server_scope, middlewares=[auth_mw])
    hub = _extract_hub(endpoint)
    asgi = Starlette(routes=[WebSocketRoute("/_webcompy-rpc", endpoint)])

    with TestClient(asgi) as client:
        # Unauthenticated client must fail closed (-32000) without starting any stream
        with client.websocket_connect("/_webcompy-rpc") as ws_unauth:
            ws_unauth.send_text(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "_webcompy.subscribe",
                        "params": {"method": "metrics", "params": {"region": "ap-northeast-1"}},
                        "id": 1,
                    }
                )
            )
            err = json.loads(ws_unauth.receive_text())
            assert err["error"]["code"] == -32000
            assert len(hub._streams) == 0

        # Tenant A and Tenant B with identical params get isolated streams
        with (
            client.websocket_connect("/_webcompy-rpc", headers={"authorization": "Bearer tenant-a"}) as ws_a,
            client.websocket_connect("/_webcompy-rpc", headers={"authorization": "Bearer tenant-b"}) as ws_b,
        ):
            ws_a.send_text(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "_webcompy.subscribe",
                        "params": {"method": "metrics", "params": {"region": "ap-northeast-1"}},
                        "id": 1,
                    }
                )
            )
            ack_a = json.loads(ws_a.receive_text())
            assert ack_a["result"]["resync_required"] is False
            ev_a1 = json.loads(ws_a.receive_text())

            ws_b.send_text(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "_webcompy.subscribe",
                        "params": {"method": "metrics", "params": {"region": "ap-northeast-1"}},
                        "id": 2,
                    }
                )
            )
            ack_b = json.loads(ws_b.receive_text())
            assert ack_b["result"]["resync_required"] is False
            ev_b1 = json.loads(ws_b.receive_text())

            assert ev_a1["params"]["data"]["tenant"] == "stream-1"
            assert ev_b1["params"]["data"]["tenant"] == "stream-2"
            assert len(started_streams) == 2

            # A second connection for Tenant A joins the existing tenant-a stream and replays from last_cursor
            with client.websocket_connect("/_webcompy-rpc", headers={"authorization": "Bearer tenant-a"}) as ws_a2:
                ws_a2.send_text(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "method": "_webcompy.subscribe",
                            "params": {
                                "method": "metrics",
                                "params": {"region": "ap-northeast-1"},
                                "last_cursor": 0,
                            },
                            "id": 3,
                        }
                    )
                )
                ack_a2 = json.loads(ws_a2.receive_text())
                assert ack_a2["result"]["resync_required"] is False
                ev_a2_1 = json.loads(ws_a2.receive_text())
                assert ev_a2_1["params"]["data"]["tenant"] == "stream-1"
                assert len(started_streams) == 2


def test_partition_key_raising_rpc_error_propagates_code() -> None:
    reg = ProcedureRegistry()

    def reject_key() -> str | None:
        raise RpcError(-32003, "Forbidden tenant")

    sub = Subscription("secret_feed", _RegionParams, _MetricEvent, partition_key=reject_key)

    @reg.bind(sub)
    async def _secret(_p: _RegionParams) -> AsyncIterator[_MetricEvent]:
        yield _MetricEvent("x", 1)

    asgi = Starlette(routes=[WebSocketRoute("/_webcompy-rpc", create_rpc_ws_endpoint(reg))])
    with TestClient(asgi) as client, client.websocket_connect("/_webcompy-rpc") as ws:
        ws.send_text(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "_webcompy.subscribe",
                    "params": {"method": "secret_feed", "params": {"region": "us"}},
                    "id": 1,
                }
            )
        )
        resp = json.loads(ws.receive_text())
        assert resp["error"] == {"code": -32003, "message": "Forbidden tenant"}


def test_connection_scoped_subscription_inherits_middleware_di_and_tears_down_immediately() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    cleaned_count = 0

    inbox = Subscription("inbox", _RegionParams, _MetricEvent, scope="connection")

    @reg.bind(inbox)
    async def _inbox(_p: _RegionParams) -> AsyncIterator[_MetricEvent]:
        nonlocal cleaned_count
        tenant = inject(_TENANT_KEY)
        ctx = inject(RpcRequestContext)
        stack = inject(contextlib.AsyncExitStack)

        async def _clean() -> None:
            nonlocal cleaned_count
            cleaned_count += 1

        stack.push_async_callback(_clean)
        assert tenant is not None
        yield _MetricEvent(tenant=f"{tenant}:{ctx.transport}", seq=1)
        await asyncio.sleep(10)

    async def auth_mw(call: ServerRpcCall, next_call):
        provide(_TENANT_KEY, call.request_context.header("x-user", "anon"))
        return await next_call(call)

    endpoint = create_rpc_ws_endpoint(reg, parent_scope=server_scope, middlewares=[auth_mw])
    hub = _extract_hub(endpoint)
    asgi = Starlette(routes=[WebSocketRoute("/_webcompy-rpc", endpoint)])

    with TestClient(asgi) as client, client.websocket_connect("/_webcompy-rpc", headers={"x-user": "alice"}) as ws:
        ws.send_text(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "_webcompy.subscribe",
                    "params": {"method": "inbox", "params": {"region": "jp"}},
                    "id": 1,
                }
            )
        )
        ack = json.loads(ws.receive_text())
        assert ack["result"]["subscription_id"] is not None
        ev = json.loads(ws.receive_text())
        assert ev["params"]["data"] == {"tenant": "alice:ws", "seq": 1}
        assert len(hub._streams) == 1

    # Immediately reaped and cleaned up on disconnect without waiting for 60s idle timeout
    assert len(hub._streams) == 0
    assert cleaned_count == 1
    assert len(server_scope._children) == 0


def test_resync_required_on_missing_stream_leaks_zero_scopes() -> None:
    reg = ProcedureRegistry()
    server_scope = DIScope()
    shared_sub = Subscription("shared_feed", _RegionParams, _MetricEvent)
    conn_sub = Subscription("conn_feed", _RegionParams, _MetricEvent, scope="connection")

    @reg.bind(shared_sub)
    async def _shared(_p: _RegionParams) -> AsyncIterator[_MetricEvent]:
        yield _MetricEvent("s", 1)

    @reg.bind(conn_sub)
    async def _conn(_p: _RegionParams) -> AsyncIterator[_MetricEvent]:
        yield _MetricEvent("c", 1)

    endpoint = create_rpc_ws_endpoint(reg, parent_scope=server_scope)
    hub = _extract_hub(endpoint)
    asgi = Starlette(routes=[WebSocketRoute("/_webcompy-rpc", endpoint)])

    with TestClient(asgi) as client, client.websocket_connect("/_webcompy-rpc") as ws:
        for req_id, method in ((1, "shared_feed"), (2, "conn_feed")):
            ws.send_text(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "_webcompy.subscribe",
                        "params": {"method": method, "params": {"region": "jp"}, "last_cursor": 5},
                        "id": req_id,
                    }
                )
            )
            resp = json.loads(ws.receive_text())
            assert resp["result"] == {"subscription_id": None, "resync_required": True}

    assert len(hub._streams) == 0
    assert len(server_scope._children) == 0
