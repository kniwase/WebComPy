"""Thin generic wrapper integrating async-native database and HTTP clients with ``DataServerPlugin``."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, ClassVar, Generic, TypeVar

from webcompy.di import InjectionError, inject
from webcompy.rpc._context import RpcRequestContext
from webcompy_server.data.config import CacheScope, ConnectionScope
from webcompy_server.data.connection import BaseConnection
from webcompy_server.data.secrets import ConnectionConfigError

TClient = TypeVar("TClient")

AsyncOpenFn = Callable[[], Awaitable[TClient] | TClient]
"""Callable initializing an async-native database or HTTP client."""

AsyncCloseFn = Callable[[TClient], Awaitable[None] | None]
"""Optional callable closing an async-native database or HTTP client."""

AsyncHealthcheckFn = Callable[[TClient], Awaitable[bool] | bool]
"""Optional callable verifying health of an async-native client."""

AsyncRequestScopeFn = Callable[[TClient, RpcRequestContext, contextlib.AsyncExitStack], Awaitable[TClient]]
"""Optional async hook deriving a per-request client/session and registering cleanup on ``AsyncExitStack``."""


class AsyncClientConnection(BaseConnection[TClient], Generic[TClient]):
    """Generic :class:`BaseConnection` wrapper for async-native database and HTTP clients.

    Integrates libraries such as ``SQLAlchemy AsyncEngine``, ``asyncpg``,
    ``psycopg.AsyncConnection``, or ``httpx.AsyncClient`` (for Cloudflare D1 or
    internal REST services) into :class:`DataServerPlugin` without adding
    third-party dependencies to ``webcompy-server``. Bound handlers receive
    ``(client, params)`` directly and automatically inherit
    :class:`ServerCacheStore`, timeout enforcement, ``AsyncExitStack``
    teardown, and credential-safe error sanitization.

    See https://webcompy.net/llms.txt for LLM-readable data-server docs.

    Args:
        open_fn: Sync or async callable creating and returning the underlying
            client/pool during ``on_startup`` (or lazily on first use).
        name: Logical connection name. Defaults to ``"default"``.
        close_fn: Optional sync or async callable disposing the client during
            ``on_shutdown``.
        healthcheck_fn: Optional sync or async callable checking client health.
        request_scope_fn: Optional async hook
            ``(client, req_ctx, exit_stack) -> scoped_client`` invoked once per
            request ``AsyncExitStack`` to open per-request sessions,
            transactions, or RLS contexts and register cleanup on
            ``exit_stack``.
        scope: Connection lifecycle scope (``"singleton"`` or ``"request"``).
            When ``request_scope_fn`` is used for per-user isolation (such as
            RLS), set ``scope="request"`` to forbid ``cache_scope="global"``.
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default query cache scope. Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.
        strict_permissions: Strict POSIX secret-file permission flag.

    Attributes:
        client: Initialized base async client handle (available after
            :meth:`open`).

    Raises:
        ConnectionConfigError: If ``open_fn`` is not callable or base
            connection invariants fail.

    """

    connector_type: ClassVar[str] = "async_client"
    config_schema: ClassVar[Mapping[str, type[Any]]] = {}

    def __init__(
        self,
        open_fn: AsyncOpenFn[TClient],
        *,
        name: str = "default",
        close_fn: AsyncCloseFn[TClient] | None = None,
        healthcheck_fn: AsyncHealthcheckFn[TClient] | None = None,
        request_scope_fn: AsyncRequestScopeFn[TClient] | None = None,
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None:
        if not callable(open_fn):
            raise ConnectionConfigError(f"AsyncClientConnection {name!r} requires a callable 'open_fn'")
        self._open_fn = open_fn
        self._close_fn = close_fn
        self._healthcheck_fn = healthcheck_fn
        self._request_scope_fn = request_scope_fn
        self._client: TClient | None = None
        self._is_open = False
        self._open_lock = asyncio.Lock()

        super().__init__(
            name=name,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
            strict_permissions=strict_permissions,
        )

    @property
    def uses_request_exit_stack(self) -> bool:
        """Return ``True`` when ``scope="request"`` or ``request_scope_fn`` is configured."""
        return self.scope == "request" or self._request_scope_fn is not None

    @property
    def client(self) -> TClient:
        """Return the initialized base async client.

        Returns:
            The opened ``TClient`` instance.

        Raises:
            ConnectionConfigError: If the connection has not been opened yet.

        """
        if not self._is_open or self._client is None:
            raise ConnectionConfigError(f"AsyncClientConnection {self.name!r} has not been opened yet")
        return self._client

    async def _ensure_open(self) -> TClient:
        if self._is_open and self._client is not None:
            return self._client
        async with self._open_lock:
            if not self._is_open:
                maybe = self._open_fn()
                self._client = await maybe if inspect.isawaitable(maybe) else maybe
                self._is_open = True
            assert self._client is not None
            return self._client

    async def open(self) -> None:
        """Initialize the wrapped async client via ``open_fn``."""
        await self._ensure_open()

    async def close(self) -> None:
        """Dispose the wrapped async client via ``close_fn`` if configured."""
        async with self._open_lock:
            client = self._client
            was_open = self._is_open
            self._client = None
            self._is_open = False
        if was_open and client is not None and self._close_fn is not None:
            maybe = self._close_fn(client)
            if inspect.isawaitable(maybe):
                await maybe

    async def healthcheck(self) -> bool:
        """Verify client health via ``healthcheck_fn`` (or return ``True`` when unset).

        Returns:
            ``True`` when the client is healthy.

        """
        client = await self._ensure_open()
        if self._healthcheck_fn is None:
            return True
        maybe = self._healthcheck_fn(client)
        return bool(await maybe if inspect.isawaitable(maybe) else maybe)

    async def acquire_client(self) -> TClient:
        """Return the base async client or invoke ``request_scope_fn`` bound to ``AsyncExitStack``.

        Requires an active ``AsyncExitStack`` and ``RpcRequestContext`` in DI
        when ``request_scope_fn`` is configured.

        Returns:
            The singleton or per-request scoped ``TClient`` handle.

        """
        base_client = await self._ensure_open()
        if self._request_scope_fn is None:
            return base_client
        return await self._acquire_scoped_client(base_client)

    async def _acquire_scoped_client(self, base_client: TClient) -> TClient:
        assert self._request_scope_fn is not None
        try:
            stack = inject(contextlib.AsyncExitStack)
        except (LookupError, InjectionError) as err:
            raise ConnectionConfigError(
                f"AsyncClientConnection {self.name!r} with request_scope_fn requires an active AsyncExitStack in DI"
            ) from err
        try:
            req_ctx = inject(RpcRequestContext)
        except (LookupError, InjectionError) as err:
            raise ConnectionConfigError(
                f"AsyncClientConnection {self.name!r} with request_scope_fn requires an active RpcRequestContext in DI"
            ) from err

        existing = self._request_clients.get(stack)
        if existing is not None:
            return existing

        scoped = await self._request_scope_fn(base_client, req_ctx, stack)
        self._request_clients[stack] = scoped

        async def _evict() -> None:
            self._request_clients.pop(stack, None)

        stack.push_async_callback(_evict)
        return scoped


__all__ = [
    "AsyncClientConnection",
    "AsyncCloseFn",
    "AsyncHealthcheckFn",
    "AsyncOpenFn",
    "AsyncRequestScopeFn",
]
