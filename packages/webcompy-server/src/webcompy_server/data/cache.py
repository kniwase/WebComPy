"""Fail-closed multi-tenant server query cache with singleflight deduplication."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Protocol, TypeVar

from webcompy.data.cache import canonical_params_key
from webcompy.di import InjectionError, inject
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.rpc._context import RpcRequestContext
from webcompy_server.data.config import CacheScope
from webcompy_server.data.secrets import ConnectionConfigError

if TYPE_CHECKING:
    from webcompy.data.contracts import QueryContract
    from webcompy_server.data.connection import BaseConnection

R = TypeVar("R")

GLOBAL_PRINCIPAL_KEY: Final[str] = "__global__"
"""Synthetic principal key used exclusively for explicitly ``cache_scope="global"`` entries."""

PrincipalResolver = Callable[[RpcRequestContext], str | None]
"""Callable extracting an authenticated principal identifier from :class:`RpcRequestContext`."""


@dataclass(frozen=True, slots=True)
class ServerCacheKey:
    """Composite cache key partitioning server query results by connection, contract, principal, and params.

    Args:
        conn_name: Logical database connection name.
        contract_name: :class:`~webcompy.data.QueryContract` name.
        principal_key: Authenticated principal identifier or ``"__global__"``.
        params_hash: SHA-256 hex digest of canonicalized query parameters.

    Attributes:
        conn_name: Logical database connection name.
        contract_name: Query contract name.
        principal_key: Principal partition key.
        params_hash: Canonical parameter digest.

    """

    conn_name: str
    contract_name: str
    principal_key: str
    params_hash: str


@dataclass(frozen=True, slots=True)
class CacheEntry:
    """Cached query value with expiration timestamp and invalidation metadata.

    Args:
        value: Stored query response value.
        expires_at: Monotonic deadline timestamp after which the entry expires.
        tags: Deduplicated tuple of cache invalidation tags.

    Attributes:
        value: Stored query response value.
        expires_at: Monotonic expiration timestamp.
        tags: Invalidation tags associated with this entry.

    """

    value: Any
    expires_at: float
    tags: tuple[str, ...] = ()


@dataclass(slots=True)
class _InFlightEntry:
    task: asyncio.Task[Any]
    tags: tuple[str, ...]
    waiters: int = 0


class ServerCacheBackend(Protocol):
    """Pluggable storage backend protocol for :class:`ServerCacheStore`."""

    def get(self, key: ServerCacheKey, *, now: float) -> CacheEntry | None:
        """Retrieve a non-expired entry for ``key``, or ``None``.

        Args:
            key: Composite :class:`ServerCacheKey`.
            now: Current monotonic timestamp.

        Returns:
            Matching :class:`CacheEntry` if present and unexpired, else ``None``.

        """
        ...

    def set(self, key: ServerCacheKey, entry: CacheEntry) -> None:
        """Store ``entry`` under ``key``.

        Args:
            key: Composite :class:`ServerCacheKey`.
            entry: Entry to store.

        """
        ...

    def invalidate(
        self,
        *,
        tags: Iterable[str] = (),
        contracts: Iterable[str] = (),
        conn_name: str | None = None,
    ) -> int:
        """Remove entries matching any supplied tag, contract name, or connection.

        Args:
            tags: Invalidation tag names.
            contracts: Contract names to evict.
            conn_name: Optional connection name filter.

        Returns:
            Number of evicted entries.

        """
        ...

    def clear(self) -> None:
        """Remove all stored cache entries."""
        ...


class InMemoryServerCacheBackend:
    """Bounded LRU + TTL in-memory implementation of :class:`ServerCacheBackend`.

    Args:
        max_entries: Maximum number of cached entries retained before LRU
            eviction. Defaults to ``1024``.

    Raises:
        ValueError: If ``max_entries`` is not a positive integer.

    """

    def __init__(self, *, max_entries: int = 1024) -> None:
        if isinstance(max_entries, bool) or max_entries <= 0:
            raise ValueError(f"max_entries must be a positive integer, got {max_entries!r}")
        self._max_entries = max_entries
        self._entries: OrderedDict[ServerCacheKey, CacheEntry] = OrderedDict()

    def get(self, key: ServerCacheKey, *, now: float) -> CacheEntry | None:
        """Return the cached entry if present and not expired, updating LRU order.

        Args:
            key: Composite :class:`ServerCacheKey`.
            now: Current monotonic timestamp.

        Returns:
            Valid :class:`CacheEntry` or ``None``.

        """
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.expires_at <= now:
            self._entries.pop(key, None)
            return None
        self._entries.move_to_end(key)
        return entry

    def set(self, key: ServerCacheKey, entry: CacheEntry) -> None:
        """Insert or update ``key`` and evict least-recently-used entries if over capacity.

        Args:
            key: Composite :class:`ServerCacheKey`.
            entry: Entry to store.

        """
        self._entries[key] = entry
        self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def invalidate(
        self,
        *,
        tags: Iterable[str] = (),
        contracts: Iterable[str] = (),
        conn_name: str | None = None,
    ) -> int:
        """Evict entries matching ``tags``, ``contracts``, or ``conn_name``.

        Args:
            tags: Invalidation tag names to match.
            contracts: Contract names to match.
            conn_name: Optional connection name filter.

        Returns:
            Count of removed cache entries.

        """
        tag_set = set(tags)
        contract_set = set(contracts)
        if not tag_set and not contract_set and conn_name is None:
            return 0
        to_delete: list[ServerCacheKey] = []
        for key, entry in self._entries.items():
            if conn_name is not None and key.conn_name != conn_name:
                continue
            if (
                (tag_set and any(t in tag_set for t in entry.tags))
                or (contract_set and key.contract_name in contract_set)
                or (not tag_set and not contract_set and conn_name is not None)
            ):
                to_delete.append(key)
        for key in to_delete:
            self._entries.pop(key, None)
        return len(to_delete)

    def clear(self) -> None:
        """Remove all cached entries from memory."""
        self._entries.clear()


def _hash_params(params: Any) -> str:
    canonical = canonical_params_key(params)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _current_request_context() -> RpcRequestContext | None:
    try:
        ctx = inject(RpcRequestContext)
    except (LookupError, InjectionError):
        return None
    return ctx if isinstance(ctx, RpcRequestContext) else None


class ServerCacheStore:
    """Fail-closed per-app server query cache with singleflight deduplication.

    Enforces strict principal partitioning when ``cache_scope == "user"`` (the
    default, and mandatory for ``scope="request"``): if no active
    :class:`RpcRequestContext` or verified non-empty principal key is available,
    queries bypass the cache entirely instead of sharing an anonymous bucket.

    Args:
        backend: Optional :class:`ServerCacheBackend` implementation. Defaults
            to :class:`InMemoryServerCacheBackend`.
        principal_resolver: Optional callable mapping :class:`RpcRequestContext`
            to an authenticated principal key string (or ``None``).
        clock: Optional monotonic clock function returning seconds as ``float``.

    Attributes:
        principal_resolver: Configured principal resolver callable, or ``None``.

    """

    def __init__(
        self,
        *,
        backend: ServerCacheBackend | None = None,
        principal_resolver: PrincipalResolver | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._backend: ServerCacheBackend = backend if backend is not None else InMemoryServerCacheBackend()
        self._principal_resolver = principal_resolver
        self._clock: Callable[[], float] = clock if clock is not None else time.monotonic
        self._inflight: dict[ServerCacheKey, _InFlightEntry] = {}
        self._server_scope: DIScope | None = None
        self._epoch: int = 0

    def bind_server_scope(self, scope: DIScope | None) -> None:
        """Associate the long-lived server ``DIScope`` used to parent singleflight task scopes.

        Args:
            scope: Application-owned server :class:`~webcompy.di.DIScope`, or
                ``None`` to detach on shutdown.

        """
        self._server_scope = scope

    @property
    def principal_resolver(self) -> PrincipalResolver | None:
        """Return the configured principal resolver callable, if any."""
        return self._principal_resolver

    def _resolve_principal_key(
        self,
        conn: BaseConnection[Any],
        effective_scope: CacheScope,
        req_ctx: RpcRequestContext | None,
    ) -> str | None:
        if effective_scope == "global":
            if conn.requires_user_scoped_cache:
                raise ConnectionConfigError(
                    f"Connection {conn.name!r} requires per-user cache isolation and cannot use cache_scope='global'"
                )
            return GLOBAL_PRINCIPAL_KEY

        if effective_scope != "user":
            return None

        if req_ctx is None or self._principal_resolver is None:
            return None

        resolved = self._principal_resolver(req_ctx)
        if isinstance(resolved, str) and resolved:
            return f"user:{resolved}"
        return None

    async def get_or_execute(
        self,
        conn: BaseConnection[Any],
        contract: QueryContract[Any, R],
        params: Any,
        fetcher: Callable[[], Awaitable[R]],
        *,
        ttl: float | None = None,
        cache_scope: CacheScope | None = None,
        extra_tags: Sequence[str] = (),
    ) -> R:
        """Return a cached query result or execute ``fetcher`` with singleflight deduplication.

        Args:
            conn: Active :class:`BaseConnection` executing the query.
            contract: :class:`~webcompy.data.QueryContract` being executed.
            params: Decoded query parameter object.
            fetcher: Zero-argument async callable executing the underlying query.
            ttl: Optional per-query TTL override in seconds.
            cache_scope: Optional per-query cache scope override.
            extra_tags: Optional additional invalidation tags.

        Returns:
            The cached or freshly computed query result.

        Raises:
            ConnectionConfigError: If ``cache_scope="global"`` is requested on a
                connection requiring user-scoped caching.

        """
        effective_ttl = conn.default_ttl if ttl is None else float(ttl)
        effective_scope: CacheScope = conn.cache_scope if cache_scope is None else cache_scope

        if effective_scope == "global" and conn.requires_user_scoped_cache:
            raise ConnectionConfigError(
                f"Connection {conn.name!r} requires per-user cache isolation and cannot use cache_scope='global'"
            )

        if effective_scope == "none" or effective_ttl <= 0:
            return await fetcher()

        req_ctx = _current_request_context()
        principal_key = self._resolve_principal_key(conn, effective_scope, req_ctx)
        if not principal_key:
            return await fetcher()

        key = ServerCacheKey(
            conn_name=conn.name,
            contract_name=contract.name,
            principal_key=principal_key,
            params_hash=_hash_params(params),
        )
        now = self._clock()
        cached = self._backend.get(key, now=now)
        if cached is not None:
            return cached.value

        entry = self._inflight.get(key)
        if entry is None or entry.task.done():
            tags = tuple(dict.fromkeys((*contract.tags, *extra_tags)))
            isolate_stack = conn.scope == "request" or conn.requires_user_scoped_cache or conn.uses_request_exit_stack
            start_epoch = self._epoch

            def _build_task_scope() -> DIScope:
                if self._server_scope is not None:
                    return self._server_scope.create_child()
                active = _active_di_scope.get(None)
                scope = DIScope()
                if active is not None:
                    chain: list[DIScope] = []
                    cur: DIScope | None = active
                    while cur is not None:
                        chain.append(cur)
                        cur = getattr(cur, "_parent", None)
                    for ancestor in reversed(chain):
                        for prov_key, prov_val in getattr(ancestor, "_providers", {}).items():
                            if prov_key is contextlib.AsyncExitStack:
                                continue
                            scope.provide(prov_key, prov_val)
                return scope

            async def _run() -> R:
                if isolate_stack:
                    task_scope = _build_task_scope()
                    task_stack = contextlib.AsyncExitStack()
                    task_scope.provide(contextlib.AsyncExitStack, task_stack)
                    if req_ctx is not None:
                        task_scope.provide(RpcRequestContext, req_ctx)
                    try:
                        with task_scope:
                            value = await fetcher()
                    finally:
                        try:
                            with task_scope:
                                await task_stack.aclose()
                        finally:
                            task_scope.dispose()
                else:
                    value = await fetcher()
                if self._epoch == start_epoch:
                    self._backend.set(
                        key,
                        CacheEntry(value=value, expires_at=self._clock() + effective_ttl, tags=tags),
                    )
                return value

            task = asyncio.create_task(_run())
            entry = _InFlightEntry(task=task, tags=tags, waiters=0)
            self._inflight[key] = entry

            def _cleanup(done_task: asyncio.Task[Any]) -> None:
                current = self._inflight.get(key)
                if current is not None and current.task is done_task:
                    self._inflight.pop(key, None)
                if not done_task.cancelled():
                    done_task.exception()

            task.add_done_callback(_cleanup)

        entry.waiters += 1
        try:
            return await asyncio.shield(entry.task)
        finally:
            entry.waiters -= 1
            if entry.waiters <= 0 and not entry.task.done():
                entry.task.cancel()

    def invalidate(
        self,
        *,
        tags: Iterable[str] = (),
        contracts: Iterable[str] = (),
        conn_name: str | None = None,
    ) -> int:
        """Invalidate cached entries matching ``tags``, ``contracts``, or ``conn_name``.

        Args:
            tags: Invalidation tag names.
            contracts: Contract names to invalidate.
            conn_name: Optional connection name filter.

        Returns:
            Number of invalidated entries.

        """
        tag_set = set(tags)
        contract_set = set(contracts)
        if tag_set or contract_set or conn_name is not None:
            self._epoch += 1
            for inflight_key, inflight_entry in list(self._inflight.items()):
                if conn_name is not None and inflight_key.conn_name != conn_name:
                    continue
                if (
                    (tag_set and any(t in tag_set for t in inflight_entry.tags))
                    or (contract_set and inflight_key.contract_name in contract_set)
                    or (not tag_set and not contract_set and conn_name is not None)
                ):
                    self._inflight.pop(inflight_key, None)
        return self._backend.invalidate(tags=tag_set, contracts=contract_set, conn_name=conn_name)

    def clear(self) -> None:
        """Clear all cached entries and cancel tracked in-flight tasks."""
        self._epoch += 1
        for entry in list(self._inflight.values()):
            if not entry.task.done():
                entry.task.cancel()
        self._inflight.clear()
        self._backend.clear()


__all__ = [
    "GLOBAL_PRINCIPAL_KEY",
    "CacheEntry",
    "InMemoryServerCacheBackend",
    "PrincipalResolver",
    "ServerCacheBackend",
    "ServerCacheKey",
    "ServerCacheStore",
]
