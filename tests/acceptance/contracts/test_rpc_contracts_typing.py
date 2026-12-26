from __future__ import annotations

from collections.abc import Coroutine
from dataclasses import dataclass
from typing import Any, assert_type

import pytest

from webcompy.rpc import (
    Procedure,
    RpcCall,
    RpcError,
    RpcHttpClient,
    RpcStream,
    StreamingProcedure,
    Subscription,
    batch,
    notify,
)


@dataclass
class AddParams:
    a: int
    b: int = 0


@dataclass
class GetUserParams:
    id: int


@dataclass
class User:
    id: int
    name: str


@dataclass
class Item:
    n: int


add = Procedure("add", AddParams, int)
get_user = Procedure("get_user", GetUserParams, User)
stream_proc = StreamingProcedure("produce", GetUserParams, Item)
sub_proc = Subscription("ticker", GetUserParams, Item)


@pytest.mark.spec("TEST-RPCCON-008")
def test_batch_heterogeneous_tuple_inference() -> None:
    client = RpcHttpClient()
    c1 = add(client, AddParams(a=1))
    c2 = get_user(client, GetUserParams(id=1))
    reveal = batch(c1, c2)
    assert_type(reveal, Coroutine[Any, Any, tuple[int, User]])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]


@pytest.mark.spec("TEST-RPCCON-008")
def test_batch_empty_inference() -> None:
    empty = batch()
    assert_type(empty, Coroutine[Any, Any, tuple[()]])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]


@pytest.mark.spec("TEST-RPCCON-008")
def test_batch_return_exceptions_inference() -> None:
    client = RpcHttpClient()
    c1 = add(client, AddParams(a=1))
    c2 = get_user(client, GetUserParams(id=1))
    reveal = batch(c1, c2, return_exceptions=True)
    assert_type(reveal, Coroutine[Any, Any, tuple[int | RpcError, User | RpcError]])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]


@pytest.mark.spec("TEST-RPCCON-008")
def test_batch_variadic_fallback_inference() -> None:
    client = RpcHttpClient()
    calls = [add(client, AddParams(a=n)) for n in range(3)]
    variadic = batch(*calls)
    assert_type(variadic, Coroutine[Any, Any, tuple[Any, ...]])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]


@pytest.mark.spec("TEST-RPCCON-002")
def test_notify_returns_none() -> None:
    client = RpcHttpClient()
    c = add(client, AddParams(a=1))
    reveal = notify(c)
    assert_type(reveal, Coroutine[Any, Any, None])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]
    empty = notify()
    assert_type(empty, Coroutine[Any, Any, None])  # pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]


@pytest.mark.spec("TEST-RPCCON-002")
def test_rpc_stream_element_type() -> None:
    import warnings

    from webcompy.components import define_component
    from webcompy.elements import raw as html
    from webcompy.ports import FETCH_PORT_KEY
    from webcompy_testing import create_test_app

    @define_component()
    def ScopeRootComp(context):
        return html.DIV({}, "ok")

    class _NoopPort:
        noop = True

        async def fetch(self, *args, **kwargs): ...

        async def stream(self, *args, **kwargs): ...

    app = create_test_app(root_component=ScopeRootComp)
    ctx = app.create_render_context("/")
    ctx.di_scope.__enter__()
    try:
        ctx.di_scope.provide(FETCH_PORT_KEY, _NoopPort())
        client = RpcHttpClient()
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            s = stream_proc(client, GetUserParams(id=1))
        assert_type(s, RpcStream[Item])
        assert isinstance(s, RpcStream)
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-RPCCON-002")
def test_rpc_subscription_element_type() -> None:
    assert_type(sub_proc, Subscription[GetUserParams, Item])


@pytest.mark.spec("TEST-RPCCON-001")
def test_rpc_call_generic() -> None:
    client = RpcHttpClient()
    c = add(client, AddParams(a=1))
    assert_type(c, RpcCall[AddParams, int])
