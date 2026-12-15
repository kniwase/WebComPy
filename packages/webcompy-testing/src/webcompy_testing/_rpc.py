"""Browserless RPC context testing helper for server procedures and middleware."""

from __future__ import annotations

import contextlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from webcompy.di._scope import DIScope
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta, RpcTransportKind


@dataclass(frozen=True, slots=True)
class RpcTestContextHandle:
    """Inspection handle yielded by :func:`test_rpc_context`.

    Args:
        request: Active :class:`RpcRequestContext` provided in ``scope``.
        response: Active :class:`RpcResponseMeta` provided in ``scope``.
        scope: Active child ``DIScope`` for the test call.
        exit_stack: Active ``contextlib.AsyncExitStack`` provided in ``scope``.

    Attributes:
        request: Active :class:`RpcRequestContext`.
        response: Active :class:`RpcResponseMeta`.
        scope: Active child ``DIScope``.
        exit_stack: Active ``contextlib.AsyncExitStack``.

    """

    request: RpcRequestContext
    response: RpcResponseMeta
    scope: DIScope
    exit_stack: contextlib.AsyncExitStack


class _RpcTestContextManager:
    def __init__(
        self,
        *,
        transport: RpcTransportKind = "in_process",
        path: str = "/_webcompy-rpc",
        headers: Mapping[str, str] | None = None,
        cookies: Mapping[str, str] | None = None,
        query_params: Mapping[str, Sequence[str] | str] | None = None,
        client: tuple[str, int] | None = None,
        asgi_state: Mapping[str, Any] | None = None,
        providers: Mapping[object, Any] | None = None,
        parent_scope: DIScope | None = None,
    ) -> None:
        normalized_qs: dict[str, tuple[str, ...]] = {}
        if query_params:
            for k, v in query_params.items():
                normalized_qs[k] = (v,) if isinstance(v, str) else tuple(v)
        self._request = RpcRequestContext(
            transport=transport,
            path=path,
            headers=headers or {},
            cookies=cookies or {},
            query_params=normalized_qs,
            client=client,
            asgi_state=asgi_state or {},
        )
        self._response = RpcResponseMeta(transport)
        self._parent_scope = parent_scope
        self._providers = dict(providers) if providers else {}
        self._scope: DIScope | None = None
        self._exit_stack: contextlib.AsyncExitStack | None = None

    def _enter_common(self) -> RpcTestContextHandle:
        scope = self._parent_scope.create_child() if self._parent_scope is not None else DIScope()
        exit_stack = contextlib.AsyncExitStack()
        scope.provide(RpcRequestContext, self._request)
        scope.provide(RpcResponseMeta, self._response)
        scope.provide(contextlib.AsyncExitStack, exit_stack)
        for key, value in self._providers.items():
            scope.provide(key, value)
        scope.__enter__()
        self._scope = scope
        self._exit_stack = exit_stack
        return RpcTestContextHandle(
            request=self._request,
            response=self._response,
            scope=scope,
            exit_stack=exit_stack,
        )

    def __enter__(self) -> RpcTestContextHandle:
        return self._enter_common()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        scope = self._scope
        exit_stack = self._exit_stack
        self._scope = None
        self._exit_stack = None
        if scope is None or exit_stack is None:
            return
        callbacks = getattr(exit_stack, "_exit_callbacks", None)
        has_async = bool(callbacks and any(not is_sync for is_sync, _ in callbacks))
        try:
            if has_async:
                if callbacks is not None:
                    callbacks.clear()
                raise RuntimeError(
                    "Async cleanup callbacks were registered on AsyncExitStack; "
                    "use 'async with test_rpc_context(...)' instead of synchronous 'with'."
                )
            sync_exit = exit_stack.pop_all()
            sync_callbacks = getattr(sync_exit, "_exit_callbacks", None)
            if sync_callbacks:
                temp_sync_stack = contextlib.ExitStack()
                for _, cb in sync_callbacks:
                    temp_sync_stack.push(cb)
                sync_callbacks.clear()
                temp_sync_stack.__exit__(exc_type, exc, tb)
        finally:
            try:
                scope.__exit__(exc_type, exc, tb)
            finally:
                scope.dispose()

    async def __aenter__(self) -> RpcTestContextHandle:
        return self._enter_common()

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        scope = self._scope
        exit_stack = self._exit_stack
        self._scope = None
        self._exit_stack = None
        if scope is None or exit_stack is None:
            return
        try:
            await exit_stack.aclose()
        finally:
            try:
                scope.__exit__(exc_type, exc, tb)
            finally:
                scope.dispose()


def test_rpc_context(
    *,
    transport: RpcTransportKind = "in_process",
    path: str = "/_webcompy-rpc",
    headers: Mapping[str, str] | None = None,
    cookies: Mapping[str, str] | None = None,
    query_params: Mapping[str, Sequence[str] | str] | None = None,
    client: tuple[str, int] | None = None,
    asgi_state: Mapping[str, Any] | None = None,
    providers: Mapping[object, Any] | None = None,
    parent_scope: DIScope | None = None,
) -> _RpcTestContextManager:
    """Create a sync/async context manager for browserless server RPC unit tests.

    Enters an isolated child ``DIScope`` providing :class:`RpcRequestContext`,
    :class:`RpcResponseMeta`, ``contextlib.AsyncExitStack``, and optional
    ``providers``. Exiting via ``async with`` awaits ``exit_stack.aclose()``
    while the scope is active before calling ``scope.dispose()``.

    Args:
        transport: Transport kind literal. Defaults to ``"in_process"``.
        path: Request URL path. Defaults to ``"/_webcompy-rpc"``.
        headers: Optional request headers mapping.
        cookies: Optional request cookies mapping.
        query_params: Optional query parameters mapping (single strings or
            sequences of strings).
        client: Optional remote ``(host, port)`` tuple.
        asgi_state: Optional upstream ASGI ``scope["state"]`` mapping.
        providers: Optional extra DI providers registered in the child scope.
        parent_scope: Optional parent ``DIScope`` (e.g. a server scope).

    Returns:
        A dual sync/async context manager yielding :class:`RpcTestContextHandle`.

    """
    return _RpcTestContextManager(
        transport=transport,
        path=path,
        headers=headers,
        cookies=cookies,
        query_params=query_params,
        client=client,
        asgi_state=asgi_state,
        providers=providers,
        parent_scope=parent_scope,
    )


test_rpc_context.__test__ = False  # type: ignore[attr-defined]


__all__ = [
    "RpcTestContextHandle",
    "test_rpc_context",
]
