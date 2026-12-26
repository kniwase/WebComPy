"""Server-only plugin lifecycle, RPC middleware, and ASGI lifespan composition."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypeAlias

from webcompy.di._scope import DIScope
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta

_logger = logging.getLogger(__name__)

ServerRpcCallKind: TypeAlias = Literal["unary", "notify", "stream", "subscribe"]
"""Operation kinds intercepted by :class:`ServerRpcMiddleware`."""


@dataclass(frozen=True, slots=True)
class ServerRpcCall:
    """Immutable descriptor of a server-side RPC operation passed to middleware.

    Args:
        method: Registered RPC method or subscription name.
        params: Decoded parameters object for the RPC call.
        kind: Operation kind (``"unary"``, ``"notify"``, ``"stream"``, or
            ``"subscribe"``).
        request_context: Transport-normalized request metadata for the call.
        response_meta: Response header/cookie collector for the call.

    Attributes:
        method: Registered RPC method or subscription name.
        params: Decoded parameters object for the RPC call.
        kind: Operation kind literal.
        request_context: Transport-normalized request metadata for the call.
        response_meta: Response header/cookie collector for the call.

    """

    method: str
    params: Any
    kind: ServerRpcCallKind
    request_context: RpcRequestContext
    response_meta: RpcResponseMeta


NextServerRpcCall: TypeAlias = Callable[[ServerRpcCall], Awaitable[Any]]
"""Continuation callable invoking the next server RPC middleware or handler."""


class ServerRpcMiddleware(Protocol):
    """Protocol for server-side RPC middleware wrapping RPC operations.

    Middlewares execute outermost-first (``middlewares[0]`` enters first)
    inside the active per-operation ``DIScope``.
    """

    async def __call__(self, call: ServerRpcCall, next_call: NextServerRpcCall) -> Any:
        """Intercept a server RPC operation.

        Args:
            call: Descriptor for the active RPC operation.
            next_call: Continuation invoking the next middleware or handler.

        Returns:
            The result returned by ``next_call`` (or a replacement value).

        """
        ...


class ServerPlugin:
    """Base class for server-only lifecycle plugins.

    Subclasses provision server-lifetime resources (such as database pools or
    caches) into the ASGI application's ``server_scope`` during ``on_startup``,
    dispose them during ``on_shutdown``, and optionally supply
    :class:`ServerRpcMiddleware` instances.

    Attributes:
        name: Human-readable plugin name used in diagnostics and logs.

    """

    name: str = ""

    async def on_startup(self, scope: DIScope) -> None:
        """Initialize server-lifetime resources in ``scope``.

        Args:
            scope: Application-owned server ``DIScope``.

        """

    async def on_shutdown(self, scope: DIScope) -> None:
        """Release server-lifetime resources provisioned in ``scope``.

        Args:
            scope: Application-owned server ``DIScope``.

        """

    def get_server_rpc_middlewares(self) -> Sequence[ServerRpcMiddleware]:
        """Return server RPC middlewares contributed by this plugin.

        Returns:
            Sequence of :class:`ServerRpcMiddleware` callables in outermost-first
            order.

        """
        return ()


async def run_server_rpc_middlewares(
    middlewares: Sequence[ServerRpcMiddleware],
    call: ServerRpcCall,
    terminal: NextServerRpcCall,
) -> Any:
    """Execute ``middlewares`` outermost-first around ``terminal``.

    Args:
        middlewares: Ordered sequence of server RPC middlewares.
        call: Initial :class:`ServerRpcCall` descriptor.
        terminal: Terminal coroutine invoking the bound handler.

    Returns:
        The value returned by the middleware chain.

    """
    if not middlewares:
        return await terminal(call)

    async def _invoke(index: int, current_call: ServerRpcCall) -> Any:
        if index >= len(middlewares):
            return await terminal(current_call)
        mw = middlewares[index]

        async def _next(next_call_obj: ServerRpcCall) -> Any:
            return await _invoke(index + 1, next_call_obj)

        return await mw(current_call, _next)

    return await _invoke(0, call)


class ServerPluginRunner:
    """Lifecycle coordinator owning a per-app ``server_scope`` and plugins.

    Guarantees sequential startup, reverse-order rollback on startup failure,
    reverse-order shutdown with error isolation, and one-time lazy startup for
    ASGI transports that do not drive ASGI lifespan events.

    Args:
        plugins: Ordered sequence of :class:`ServerPlugin` instances.
        scope: Optional pre-created ``DIScope`` to use as ``server_scope``.

    Attributes:
        server_scope: The server-lifetime ``DIScope`` owned by this runner.
        plugins: Tuple of configured :class:`ServerPlugin` instances.

    """

    def __init__(
        self,
        plugins: Sequence[ServerPlugin] = (),
        *,
        scope: DIScope | None = None,
    ) -> None:
        self._owns_scope: bool = scope is None
        self.server_scope: DIScope = scope if scope is not None else DIScope()
        self.plugins: tuple[ServerPlugin, ...] = tuple(plugins)
        self._started: list[ServerPlugin] = []
        self._is_started: bool = False
        self._is_shut_down: bool = False
        self._lock: asyncio.Lock = asyncio.Lock()

    def collect_middlewares(self) -> tuple[ServerRpcMiddleware, ...]:
        """Collect all middlewares from registered plugins in declaration order.

        Returns:
            Tuple of :class:`ServerRpcMiddleware` instances.

        """
        collected: list[ServerRpcMiddleware] = []
        for plugin in self.plugins:
            collected.extend(plugin.get_server_rpc_middlewares())
        return tuple(collected)

    async def startup(self) -> None:
        """Run ``on_startup`` for all plugins in declaration order.

        If any plugin raises during startup, already-started plugins have their
        ``on_shutdown`` awaited in reverse order and ``server_scope`` is
        disposed before the startup exception propagates.
        """
        async with self._lock:
            if self._is_started:
                return
            if self._owns_scope and self.server_scope._disposed:
                self.server_scope = DIScope()
            self._is_shut_down = False
            for plugin in self.plugins:
                try:
                    await plugin.on_startup(self.server_scope)
                except BaseException:
                    for started_plugin in reversed(self._started):
                        try:
                            await started_plugin.on_shutdown(self.server_scope)
                        except Exception:
                            _logger.exception(
                                "ServerPlugin %r failed during startup rollback shutdown",
                                started_plugin.name or type(started_plugin).__name__,
                            )
                    self._started.clear()
                    self._is_shut_down = True
                    self.server_scope.dispose()
                    raise
                self._started.append(plugin)
            self._is_started = True

    async def ensure_started(self) -> None:
        """Start plugins lazily once if ASGI lifespan startup has not run."""
        if not self._is_started and (self.plugins or (self._owns_scope and self.server_scope._disposed)):
            await self.startup()

    async def shutdown(self) -> None:
        """Run ``on_shutdown`` for started plugins in reverse order and dispose ``server_scope``."""
        async with self._lock:
            if self._is_shut_down:
                return
            for plugin in reversed(self._started):
                try:
                    await plugin.on_shutdown(self.server_scope)
                except Exception:
                    _logger.exception(
                        "ServerPlugin %r failed during shutdown",
                        plugin.name or type(plugin).__name__,
                    )
            self._started.clear()
            self._is_started = False
            self._is_shut_down = True
            self.server_scope.dispose()


class _ServerLifespanCallable:
    def __init__(self, runner: ServerPluginRunner) -> None:
        self.runner = runner

    @property
    def server_scope(self) -> DIScope:
        return self.runner.server_scope

    @contextlib.asynccontextmanager
    async def __call__(self, _app: Any) -> AsyncGenerator[None]:
        await self.runner.startup()
        try:
            yield
        finally:
            await self.runner.shutdown()


def compose_server_lifespan(
    plugins: Sequence[ServerPlugin],
    *,
    scope: DIScope | None = None,
) -> _ServerLifespanCallable:
    """Create a Starlette-compatible ASGI lifespan managing ``plugins``.

    The returned callable can be passed directly as ``Starlette(..., lifespan=...)``
    and exposes ``.server_scope`` and ``.runner`` attributes for wiring RPC
    endpoints.

    Args:
        plugins: Ordered sequence of :class:`ServerPlugin` instances.
        scope: Optional pre-created ``DIScope`` to use as ``server_scope``.

    Returns:
        An async-context-manager lifespan factory for ASGI applications.

    """
    runner = ServerPluginRunner(plugins, scope=scope)
    return _ServerLifespanCallable(runner)


__all__ = [
    "NextServerRpcCall",
    "ServerPlugin",
    "ServerPluginRunner",
    "ServerRpcCall",
    "ServerRpcCallKind",
    "ServerRpcMiddleware",
    "compose_server_lifespan",
    "run_server_rpc_middlewares",
]
