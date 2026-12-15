from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest

from webcompy.exception import WebComPyException
from webcompy.rpc import (
    Procedure,
    ProcedureRegistry,
    RpcError,
    RpcRequestContext,
    RpcResponseMeta,
    RpcResponseMetaError,
    StreamingProcedure,
    Subscription,
)
from webcompy.rpc._dispatch import dispatch_payload


@dataclass
class _EmptyParams:
    pass


@dataclass
class _Msg:
    text: str


def test_rpc_request_context_immutability_and_header_normalization() -> None:
    ctx = RpcRequestContext(
        transport="http",
        path="/_webcompy-rpc",
        headers={"Authorization": "Bearer tok", "X-Custom": "one", "x-custom": "two"},
        cookies={"sid": "xyz"},
        query_params={"tag": ("a", "b")},
        client=("127.0.0.1", 5555),
        asgi_state={"user_id": "u-1"},
    )
    assert ctx.transport == "http"
    assert ctx.header("Authorization") == "Bearer tok"
    assert ctx.header("authorization") == "Bearer tok"
    assert ctx.headers["authorization"] == "Bearer tok"
    assert ctx.headers["x-custom"] == "one, two"
    assert ctx.header("missing", "fallback") == "fallback"
    assert ctx.cookies["sid"] == "xyz"
    assert ctx.query_params["tag"] == ("a", "b")
    assert ctx.client == ("127.0.0.1", 5555)
    assert ctx.asgi_state["user_id"] == "u-1"

    with pytest.raises(TypeError):
        ctx.headers["x"] = "y"  # type: ignore[index]
    with pytest.raises(TypeError):
        ctx.cookies["sid"] = "new"  # type: ignore[index]
    with pytest.raises(TypeError):
        ctx.query_params["tag"] = ("c",)  # type: ignore[index]
    with pytest.raises(TypeError):
        ctx.asgi_state["user_id"] = "u-2"  # type: ignore[index]


def test_rpc_request_context_invalid_transport() -> None:
    with pytest.raises(ValueError, match="Invalid RPC transport"):
        RpcRequestContext(transport="grpc")  # type: ignore[arg-type]


def test_rpc_response_meta_headers_cookies_and_guards() -> None:
    meta = RpcResponseMeta("http")
    assert meta.is_mutable is True
    meta.set_header("Cache-Control", "private, no-store")
    meta.set_header("cache-control", "no-cache")
    meta.append_header("Vary", "Cookie")
    meta.append_header("Vary", "Authorization")
    meta.set_cookie("sid", "rotated", httponly=True, secure=True, samesite="strict", max_age=3600)
    meta.delete_cookie("old_sid", path="/app")

    assert meta.headers == (
        ("cache-control", "no-cache"),
        ("Vary", "Cookie"),
        ("Vary", "Authorization"),
    )
    assert len(meta.cookies) == 2
    assert "sid=rotated" in meta.cookies[0]
    assert "HttpOnly" in meta.cookies[0]
    assert "Secure" in meta.cookies[0]
    assert "SameSite=strict" in meta.cookies[0]
    assert "old_sid=" in meta.cookies[1]
    assert "Max-Age=0" in meta.cookies[1]

    asgi_headers = meta.to_asgi_headers()
    assert (b"cache-control", b"no-cache") in asgi_headers
    assert sum(1 for k, _ in asgi_headers if k == b"set-cookie") == 2

    with pytest.raises(ValueError, match="protected"):
        meta.set_header("content-type", "text/plain")
    with pytest.raises(ValueError, match="protected"):
        meta.append_header("Content-Length", "0")
    with pytest.raises(ValueError, match="CR or LF"):
        meta.set_header("X-Bad\r\nInject", "1")
    with pytest.raises(ValueError, match="CR or LF"):
        meta.set_header("X-Good", "val\nnext")
    with pytest.raises(ValueError, match="whitespace"):
        meta.set_header(" content-type ", "text/plain")
    with pytest.raises(ValueError, match="whitespace"):
        meta.append_header("X Bad", "1")


@pytest.mark.parametrize("transport", ["ws", "sse"])
def test_rpc_response_meta_locked_on_ws_and_sse(transport: str) -> None:
    meta = RpcResponseMeta(transport)  # type: ignore[arg-type]
    assert meta.is_mutable is False
    with pytest.raises(RpcResponseMetaError):
        meta.set_header("X-Test", "1")
    with pytest.raises(RpcResponseMetaError):
        meta.append_header("X-Test", "1")
    with pytest.raises(RpcResponseMetaError):
        meta.set_cookie("sid", "x")
    with pytest.raises(RpcResponseMetaError):
        meta.delete_cookie("sid")


def test_subscription_scope_and_partition_key_validation() -> None:
    def get_tenant() -> str | None:
        return "acme"

    default_sub = Subscription("default_sub", _EmptyParams, _Msg)
    assert default_sub.scope == "shared"
    assert default_sub.partition_key is None

    conn_sub = Subscription("inbox", _EmptyParams, _Msg, scope="connection")
    assert conn_sub.scope == "connection"
    assert conn_sub.partition_key is None

    part_sub = Subscription("feed", _EmptyParams, _Msg, partition_key=get_tenant)
    assert part_sub.scope == "shared"
    assert part_sub.partition_key is get_tenant

    with pytest.raises(ValueError, match="scope"):
        Subscription("bad_scope", _EmptyParams, _Msg, scope="per-user")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="partition_key"):
        Subscription("bad_pk", _EmptyParams, _Msg, partition_key="not-callable")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="cannot be combined"):
        Subscription("bad_combo", _EmptyParams, _Msg, scope="connection", partition_key=get_tenant)


def test_registry_bind_subscription_partition_key_override() -> None:
    def resolve_tenant() -> str | None:
        return "t1"

    reg = ProcedureRegistry()
    feed = Subscription("feed", _EmptyParams, _Msg)

    @reg.bind(feed, partition_key=resolve_tenant)
    async def _feed(p: _EmptyParams) -> AsyncIterator[_Msg]:
        yield _Msg("hi")

    info = reg.get_subscription("feed")
    assert info is not None
    assert info.scope == "shared"
    assert info.partition_key is resolve_tenant

    proc = Procedure("p", _EmptyParams, int)

    async def _p(p: _EmptyParams) -> int:
        return 1

    with pytest.raises(WebComPyException, match="only supported for Subscription"):
        reg.bind(proc, _p, partition_key=resolve_tenant)

    stream = StreamingProcedure("s", _EmptyParams, int)

    async def _s(p: _EmptyParams) -> AsyncIterator[int]:
        yield 1

    with pytest.raises(WebComPyException, match="only supported for Subscription"):
        reg.bind(stream, _s, partition_key=resolve_tenant)

    conn_sub = Subscription("priv", _EmptyParams, _Msg, scope="connection")

    async def _priv(p: _EmptyParams) -> AsyncIterator[_Msg]:
        yield _Msg("priv")

    with pytest.raises(WebComPyException, match="cannot be combined"):
        reg.bind(conn_sub, _priv, partition_key=resolve_tenant)


@pytest.mark.asyncio
async def test_dispatch_payload_preserves_rpc_error_and_sanitizes_unexpected() -> None:
    reg = ProcedureRegistry()
    auth_proc = Procedure("auth_fail", _EmptyParams, int)
    boom_proc = Procedure("boom", _EmptyParams, int)

    @reg.bind(auth_proc)
    async def _auth_fail(p: _EmptyParams) -> int:
        raise RpcError(-32001, "Unauthorized", {"realm": "api"})

    @reg.bind(boom_proc)
    async def _boom(p: _EmptyParams) -> int:
        raise RuntimeError("db password leaked")

    res_auth = await dispatch_payload({"jsonrpc": "2.0", "method": "auth_fail", "params": {}, "id": 1}, reg)
    assert res_auth == {
        "jsonrpc": "2.0",
        "error": {"code": -32001, "message": "Unauthorized", "data": {"realm": "api"}},
        "id": 1,
    }

    res_boom = await dispatch_payload({"jsonrpc": "2.0", "method": "boom", "params": {}, "id": 2}, reg)
    assert res_boom == {
        "jsonrpc": "2.0",
        "error": {"code": -32603, "message": "Internal error"},
        "id": 2,
    }

    res_notify = await dispatch_payload({"jsonrpc": "2.0", "method": "auth_fail", "params": {}}, reg)
    assert res_notify is None


def test_rpc_response_meta_set_cookie_integer_and_string_expires() -> None:
    meta = RpcResponseMeta("http")
    meta.set_cookie("sid", "abc", expires=3600)
    meta.set_cookie("sid2", "def", expires="Thu, 01 Jan 1970 00:00:00 GMT")

    assert len(meta.cookies) == 2
    assert "expires=3600" not in meta.cookies[0]
    assert "expires=" in meta.cookies[0] and "GMT" in meta.cookies[0]
    assert "expires=Thu, 01 Jan 1970 00:00:00 GMT" in meta.cookies[1]
