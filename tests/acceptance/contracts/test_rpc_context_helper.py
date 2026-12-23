from __future__ import annotations

import contextlib
from dataclasses import dataclass

import pytest

from webcompy.di import DIScope, InjectionError, InjectKey, inject
from webcompy.rpc import RpcRequestContext, RpcResponseMeta, RpcResponseMetaError
from webcompy_testing import test_rpc_context

_DB_KEY: InjectKey[str] = InjectKey("db")
_SERVER_KEY: InjectKey[str] = InjectKey("server_val")


@dataclass
class _Req:
    item_id: str


@pytest.mark.asyncio
@pytest.mark.spec("TEST-CTX-007")
async def test_rpc_context_async_with_providers_cookies_and_exit_stack() -> None:
    parent = DIScope({_SERVER_KEY: "from-server"})
    cleaned: list[str] = []

    async def handler(params: _Req) -> str:
        req = inject(RpcRequestContext)
        meta = inject(RpcResponseMeta)
        db = inject(_DB_KEY)
        srv = inject(_SERVER_KEY)
        stack = inject(contextlib.AsyncExitStack)

        async def _cleanup() -> None:
            cleaned.append(f"closed:{inject(_DB_KEY)}")

        stack.push_async_callback(_cleanup)
        meta.set_header("X-Item", params.item_id)
        meta.set_cookie("sid", "new-sid", httponly=True, secure=True)
        return f"{req.header('authorization')}|{req.cookies['sid']}|{db}|{srv}"

    async with test_rpc_context(
        headers={"Authorization": "Bearer t1"},
        cookies={"sid": "old"},
        query_params={"q": "1", "tags": ("a", "b")},
        providers={_DB_KEY: "fake-db"},
        parent_scope=parent,
    ) as ctx:
        result = await handler(_Req("42"))
        assert result == "Bearer t1|old|fake-db|from-server"
        assert ctx.request.transport == "in_process"
        assert ctx.request.query_params["q"] == ("1",)
        assert ctx.request.query_params["tags"] == ("a", "b")
        assert ctx.response.headers == (("X-Item", "42"),)
        assert len(ctx.response.cookies) == 1
        assert "sid=new-sid" in ctx.response.cookies[0]

    assert cleaned == ["closed:fake-db"]
    with parent, pytest.raises(InjectionError):
        inject(_DB_KEY)


@pytest.mark.spec("TEST-CTX-007")
def test_rpc_context_sync_with_sync_callback_and_async_callback_rejection() -> None:
    cleaned: list[str] = []

    with test_rpc_context(headers={"X-Trace": "abc"}) as ctx:
        assert inject(RpcRequestContext).header("x-trace") == "abc"
        ctx.exit_stack.callback(cleaned.append, "sync-done")

    assert cleaned == ["sync-done"]

    with pytest.raises(RuntimeError, match="async with"), test_rpc_context() as ctx:

        async def _async_cb() -> None:
            pass

        ctx.exit_stack.push_async_callback(_async_cb)


@pytest.mark.spec("TEST-RPCCON-001")
def test_rpc_context_ws_transport_locks_response_meta() -> None:
    with test_rpc_context(transport="ws") as ctx:
        assert ctx.request.transport == "ws"
        with pytest.raises(RpcResponseMetaError):
            inject(RpcResponseMeta).set_cookie("sid", "x")
