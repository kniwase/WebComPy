"""Per-DIScope L1 SWR query cache with singleflight deduplication and tag invalidation."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import json
import time
import warnings
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, TypeVar

from webcompy.data.contracts import QueryContract, _normalize_tags
from webcompy.data.datasource import inject_data_source
from webcompy.di import DIScope, InjectKey
from webcompy.di._scope import _active_di_scope, _get_app_di_scope
from webcompy.hydration._transfer_meta import encode_with_meta

P = TypeVar("P")
R = TypeVar("R")


def _retrieve_task_exception(task: asyncio.Task[Any]) -> None:
    if not task.cancelled():
        task.exception()


def _canonicalize_value(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        digest = hashlib.sha256(bytes(value)).hexdigest()
        return {"__wcp_bytes_sha256__": digest, "len": len(value)}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _canonicalize_value(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Mapping):
        return {str(k): _canonicalize_value(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_canonicalize_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_canonicalize_value(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")))
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    encoded, meta = encode_with_meta(value)
    if meta:
        return {"__v__": encoded, "__m__": meta}
    return encoded


def canonical_params_key(params: Any) -> str:
    """Compute a deterministic, SHA-256-safe canonical cache key string for ``params``.

    Binary fields (``bytes``, ``bytearray``, ``memoryview``) are hashed via
    SHA-256 rather than Base64-encoded so multi-megabyte binary parameters stay
    compact in cache dictionaries.

    Args:
        params: Dataclass or JSON-compatible query parameter object.

    Returns:
        Deterministic canonical JSON string.

    """
    canonical = _canonicalize_value(params)
    return json.dumps(canonical, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class CacheKey:
    """Composite cache key identifying a cached query result.

    Args:
        source_name: Logical :class:`~webcompy.data.DataSource` name.
        contract_name: :class:`~webcompy.data.QueryContract` name.
        params_key: Canonicalized parameter key string.

    Attributes:
        source_name: Logical data source name.
        contract_name: Query contract name.
        params_key: Canonicalized parameter key string.

    """

    source_name: str
    contract_name: str
    params_key: str


@dataclass
class _CacheEntry:
    key: CacheKey
    value: Any
    updated_at: float
    updated_at_ms: int
    tags: tuple[str, ...]
    gc_time: float
    invalidated: bool = False
    from_cache: bool = False


class ClientQueryCache:
    """Per-DIScope L1 SWR query cache with singleflight deduplication and tag invalidation.

    Every ``RenderContext`` / ``DIScope`` owns its own isolated
    :class:`ClientQueryCache` instance (zero module-level globals).

    Cache keys are logical: ``(source_name, contract.name, params_key)``.
    A subtree that shadows a logical source name with a different
    ``DataSource`` instance therefore shares L1 entries, singleflight
    fetches, and L2 persistence keys with the parent/sibling for identical
    contract and params under that name; shadowing changes which transport
    serves new fetches, not the cache namespace. Use a distinct logical
    source name when a subtree needs an independent cache namespace.
    """

    def __init__(self) -> None:
        self._entries: dict[CacheKey, _CacheEntry] = {}
        self._in_flight: dict[CacheKey, tuple[asyncio.Task[Any], int, tuple[str, ...], list[int]]] = {}
        self._key_epochs: dict[CacheKey, int] = {}
        self._tag_index: dict[str, set[CacheKey]] = {}
        self._subscribers: dict[CacheKey, set[Callable[[], None]]] = {}
        self._update_subscribers: dict[CacheKey, set[Callable[[], None]]] = {}
        self._subscriber_tag_index: dict[str, set[CacheKey]] = {}
        self._subscriber_tags: dict[tuple[CacheKey, Callable[[], None]], tuple[str, ...]] = {}

    def make_key(self, contract: QueryContract[P, R], params: P, *, source: str = "default") -> CacheKey:
        """Build a :class:`CacheKey` for ``(source, contract, params)``.

        Args:
            contract: Query contract declaration.
            params: Query parameter dataclass instance.
            source: Logical data source name. Defaults to ``"default"``.

        Returns:
            A deterministic :class:`CacheKey`.

        """
        return CacheKey(source_name=source, contract_name=contract.name, params_key=canonical_params_key(params))

    def _index_entry(self, entry: _CacheEntry) -> None:
        for tag in entry.tags:
            self._tag_index.setdefault(tag, set()).add(entry.key)

    def _remove_entry(self, key: CacheKey) -> None:
        entry = self._entries.pop(key, None)
        if entry is None:
            return
        for tag in entry.tags:
            keys = self._tag_index.get(tag)
            if keys is not None:
                keys.discard(key)
                if not keys:
                    self._tag_index.pop(tag, None)

    def _has_subscribers(self, key: CacheKey) -> bool:
        return bool(self._subscribers.get(key) or self._update_subscribers.get(key))

    def _get_entry(self, key: CacheKey) -> _CacheEntry | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        if not self._has_subscribers(key) and (time.monotonic() - entry.updated_at) > entry.gc_time:
            self._remove_entry(key)
            return None
        return entry

    def _is_fresh(self, entry: _CacheEntry, stale_time: float) -> bool:
        if entry.invalidated:
            return False
        if stale_time <= 0.0:
            return False
        return (time.monotonic() - entry.updated_at) < stale_time

    def subscribe(
        self,
        key: CacheKey,
        listener: Callable[[], None],
        *,
        tags: Iterable[str] = (),
        on_update: Callable[[], None] | None = None,
    ) -> Callable[[], None]:
        """Register an invalidation and optional update listener for ``key``.

        Args:
            key: Target :class:`CacheKey`.
            listener: Zero-argument callback invoked when ``key`` is invalidated.
            tags: Optional invalidation tags associated with the subscribed
                query so tag invalidation notifies active subscribers even
                before a cached entry exists.
            on_update: Optional zero-argument callback invoked when ``key`` is
                updated via :meth:`set_query_data` or fetch completion without
                forcing a refetch.

        Returns:
            An idempotent unsubscribe callback.

        """
        listeners = self._subscribers.setdefault(key, set())
        listeners.add(listener)
        if on_update is not None:
            self._update_subscribers.setdefault(key, set()).add(on_update)
        tag_tuple = tuple(tags)
        listener_key = (key, listener)
        merged_tags = tuple(dict.fromkeys((*self._subscriber_tags.get(listener_key, ()), *tag_tuple)))
        self._subscriber_tags[listener_key] = merged_tags
        for tag in merged_tags:
            self._subscriber_tag_index.setdefault(tag, set()).add(key)

        def _unsubscribe() -> None:
            current = self._subscribers.get(key)
            was_subscribed = current is not None and listener in current
            if current is not None:
                current.discard(listener)
                if not current:
                    self._subscribers.pop(key, None)
            removed_tags = self._subscriber_tags.pop(listener_key, ())
            if was_subscribed and removed_tags:
                remaining_tags = {
                    tag
                    for (tag_key, _tag_listener), tag_set in self._subscriber_tags.items()
                    if tag_key == key
                    for tag in tag_set
                }
                for tag in removed_tags:
                    if tag in remaining_tags:
                        continue
                    sub_keys = self._subscriber_tag_index.get(tag)
                    if sub_keys is not None:
                        sub_keys.discard(key)
                        if not sub_keys:
                            self._subscriber_tag_index.pop(tag, None)
            if on_update is not None:
                upd_current = self._update_subscribers.get(key)
                if upd_current is not None:
                    upd_current.discard(on_update)
                    if not upd_current:
                        self._update_subscribers.pop(key, None)
            if not self._has_subscribers(key):
                entry = self._entries.get(key)
                if entry is not None and (time.monotonic() - entry.updated_at) > entry.gc_time:
                    self._remove_entry(key)

        return _unsubscribe

    def get_query_data(self, contract: QueryContract[P, R], params: P, *, source: str = "default") -> R | None:
        """Return cached data for ``(source, contract, params)`` or ``None`` on miss.

        Args:
            contract: Query contract declaration.
            params: Query parameter dataclass instance.
            source: Logical data source name. Defaults to ``"default"``.

        Returns:
            Cached result value, or ``None`` if absent or expired.

        """
        entry = self._get_entry(self.make_key(contract, params, source=source))
        return entry.value if entry is not None else None

    def _set_entry_internal(
        self,
        contract: QueryContract[P, R],
        params: P,
        value: R,
        *,
        source: str = "default",
        from_cache: bool = False,
        updated_at_ms: int | None = None,
        bump_epoch: bool = True,
        notify: bool = True,
    ) -> _CacheEntry:
        key = self.make_key(contract, params, source=source)
        now_mono = time.monotonic()
        now_wall_ms = int(time.time() * 1000)
        if updated_at_ms is None:
            now_ms = now_wall_ms
            entry_mono = now_mono
        else:
            now_ms = updated_at_ms
            age_s = max(0.0, (now_wall_ms - updated_at_ms) / 1000.0)
            entry_mono = now_mono - age_s
        if bump_epoch:
            self._key_epochs[key] = self._key_epochs.get(key, 0) + 1
        entry = _CacheEntry(
            key=key,
            value=value,
            updated_at=entry_mono,
            updated_at_ms=now_ms,
            tags=contract.tags,
            gc_time=contract.gc_time,
            invalidated=False,
            from_cache=from_cache,
        )
        self._entries[key] = entry
        self._index_entry(entry)
        if notify:
            upd_listeners = tuple(self._update_subscribers.get(key, ()))
            for listener in upd_listeners:
                try:
                    listener()
                except Exception as err:
                    warnings.warn(
                        f"webcompy.data: cache update subscriber raised: {err!r}", RuntimeWarning, stacklevel=2
                    )
        return entry

    def set_query_data(
        self,
        contract: QueryContract[P, R],
        params: P,
        value: R,
        *,
        source: str = "default",
        from_cache: bool = False,
        updated_at_ms: int | None = None,
    ) -> None:
        """Insert or update cached data for ``(source, contract, params)``.

        Advances the key epoch so superseded in-flight fetches do not overwrite
        this value on completion, and notifies active update subscribers.

        Args:
            contract: Query contract declaration.
            params: Query parameter dataclass instance.
            value: Result value to cache.
            source: Logical data source name. Defaults to ``"default"``.
            from_cache: Whether ``value`` was hydrated from L2 persistence.
            updated_at_ms: Optional wall-clock epoch millisecond timestamp.

        """
        self._set_entry_internal(
            contract,
            params,
            value,
            source=source,
            from_cache=from_cache,
            updated_at_ms=updated_at_ms,
            bump_epoch=True,
            notify=True,
        )

    async def fetch_query(
        self,
        contract: QueryContract[P, R],
        params: P,
        *,
        source: str = "default",
        stale_time: float | None = None,
        force: bool = False,
    ) -> R:
        """Fetch a query with singleflight deduplication and L1/L2 caching.

        Args:
            contract: Query contract declaration.
            params: Query parameter dataclass instance.
            source: Logical data source name. Defaults to ``"default"``.
            stale_time: Optional freshness window override in seconds.
            force: When ``True``, bypass freshness checks and force a fetch.

        Returns:
            The fresh or cached query result.

        """
        return await self._fetch_query_internal(
            contract,
            params,
            source=source,
            stale_time=stale_time,
            force=force,
        )

    async def _fetch_query_internal(
        self,
        contract: QueryContract[P, R],
        params: P,
        *,
        source: str = "default",
        stale_time: float | None = None,
        force: bool = False,
        data_source: Any = None,
        persistence: Any = None,
    ) -> R:
        key = self.make_key(contract, params, source=source)
        effective_stale = contract.stale_time if stale_time is None else stale_time
        resolved_persistence = persistence
        l2_checked = False

        while True:
            if not force:
                entry = self._get_entry(key)
                if entry is not None and self._is_fresh(entry, effective_stale):
                    return entry.value

            key_epoch = self._key_epochs.get(key, 0)
            existing = self._in_flight.get(key)
            if existing is not None:
                existing_task, task_epoch, _tags, waiter_count = existing
                if not existing_task.done():
                    if task_epoch >= key_epoch:
                        waiter_count[0] += 1
                        try:
                            return await asyncio.shield(existing_task)
                        finally:
                            waiter_count[0] -= 1
                            if waiter_count[0] <= 0 and not existing_task.done():
                                existing_task.add_done_callback(_retrieve_task_exception)
                                existing_task.cancel()
                    try:
                        await asyncio.shield(existing_task)
                    except asyncio.CancelledError:
                        current = asyncio.current_task()
                        cancelling_fn = getattr(current, "cancelling", None) if current is not None else None
                        is_self_cancelling = bool(cancelling_fn()) if callable(cancelling_fn) else False
                        if is_self_cancelling or not existing_task.cancelled():
                            raise
                    except Exception:
                        pass
                    continue

            if not force and not l2_checked and contract.persist and self._get_entry(key) is None:
                l2_checked = True
                if resolved_persistence is None:
                    from webcompy.data.cache_persistence import get_cache_persistence

                    resolved_persistence = get_cache_persistence()
                if resolved_persistence is not None:
                    pre_l2_epoch = key_epoch
                    try:
                        loaded = await resolved_persistence.load(key, contract.result_type)
                    except Exception as err:
                        warnings.warn(
                            f"L2 cache persistence load failed for {contract.name!r}: {err}",
                            RuntimeWarning,
                            stacklevel=2,
                        )
                        loaded = None
                    if (
                        loaded is not None
                        and self._key_epochs.get(key, 0) == pre_l2_epoch
                        and self._get_entry(key) is None
                    ):
                        cached_val, cached_ms = loaded
                        hydrated = self._set_entry_internal(
                            contract,
                            params,
                            cached_val,
                            source=source,
                            from_cache=True,
                            updated_at_ms=cached_ms,
                            bump_epoch=False,
                            notify=True,
                        )
                        if self._is_fresh(hydrated, effective_stale):
                            return cached_val
                    continue

            break

        resolved_source = data_source if data_source is not None else inject_data_source(source)
        if contract.persist and resolved_persistence is None:
            from webcompy.data.cache_persistence import get_cache_persistence

            resolved_persistence = get_cache_persistence()
        launch_epoch = key_epoch
        waiter_count = [1]

        async def _execute() -> R:
            try:
                result = await resolved_source.call_query(contract, params)
                if self._key_epochs.get(key, 0) == launch_epoch:
                    now_ms = int(time.time() * 1000)
                    self._set_entry_internal(
                        contract,
                        params,
                        result,
                        source=source,
                        from_cache=False,
                        updated_at_ms=now_ms,
                        bump_epoch=False,
                        notify=True,
                    )
                    if contract.persist and resolved_persistence is not None:
                        try:
                            await resolved_persistence.save(key, result, tags=contract.tags, updated_at_ms=now_ms)
                        except Exception as err:
                            warnings.warn(
                                f"L2 cache persistence save failed for {contract.name!r}: {err}",
                                RuntimeWarning,
                                stacklevel=2,
                            )
                return result
            finally:
                current = self._in_flight.get(key)
                if current is not None and current[0] is task:
                    self._in_flight.pop(key, None)

        task: asyncio.Task[R] = asyncio.create_task(_execute())
        self._in_flight[key] = (task, launch_epoch, contract.tags, waiter_count)
        try:
            return await asyncio.shield(task)
        finally:
            waiter_count[0] -= 1
            if waiter_count[0] <= 0 and not task.done():
                task.add_done_callback(_retrieve_task_exception)
                task.cancel()

    def invalidate(
        self,
        *,
        tags: Iterable[str] = (),
        contracts: Iterable[QueryContract[Any, Any]] = (),
        source: str | None = None,
    ) -> int:
        """Mark matching cache entries stale and notify active subscribers.

        Args:
            tags: Invalidation tags matching cached entries.
            contracts: :class:`QueryContract` instances whose cached entries
                should be invalidated.
            source: Optional logical data source name filter.

        Returns:
            Number of cache keys invalidated.

        """
        normalized_tags = _normalize_tags(tags)
        matched: set[CacheKey] = set()
        for tag in normalized_tags:
            matched.update(self._tag_index.get(tag, ()))
            matched.update(self._subscriber_tag_index.get(tag, ()))
        if normalized_tags:
            tag_set = set(normalized_tags)
            for key, (_task, _epoch, flight_tags, _waiters) in self._in_flight.items():
                if any(t in tag_set for t in flight_tags):
                    matched.add(key)

        contract_names = {c.name for c in contracts}
        if contract_names:
            for key in self._entries:
                if key.contract_name in contract_names:
                    matched.add(key)
            for key in self._subscribers:
                if key.contract_name in contract_names:
                    matched.add(key)
            for key in self._in_flight:
                if key.contract_name in contract_names:
                    matched.add(key)

        if source is not None:
            matched = {key for key in matched if key.source_name == source}

        for key in matched:
            self._key_epochs[key] = self._key_epochs.get(key, 0) + 1
            entry = self._entries.get(key)
            if entry is not None:
                entry.invalidated = True
            listeners = tuple(self._subscribers.get(key, ()))
            for listener in listeners:
                try:
                    listener()
                except Exception as err:
                    warnings.warn(f"webcompy.data: cache subscriber raised: {err!r}", RuntimeWarning, stacklevel=2)

        self.gc()
        return len(matched)

    def gc(self) -> int:
        """Evict unsubscribed cache entries older than their ``gc_time``.

        Returns:
            Number of evicted entries.

        """
        now = time.monotonic()
        expired = [
            key
            for key, entry in self._entries.items()
            if not self._has_subscribers(key) and (now - entry.updated_at) > entry.gc_time
        ]
        for key in expired:
            self._remove_entry(key)
        return len(expired)

    def clear(self) -> None:
        """Remove all L1 cache entries without cancelling in-flight tasks or notifying subscribers.

        This method is storage-only: it neither bumps key epochs nor notifies
        mounted subscribers such as ``use_query`` hooks, so active hooks keep
        displaying their last data until their parameters change or
        :meth:`invalidate` is called, and in-flight fetches may repopulate
        entries. Use :meth:`invalidate` when active subscribers should be
        notified and revalidated.
        """
        self._entries.clear()
        self._tag_index.clear()


_QUERY_CACHE_KEY: InjectKey[ClientQueryCache] = InjectKey("webcompy-data-query-cache")


def _current_scope() -> DIScope:
    scope = _active_di_scope.get(None)
    if scope is not None:
        return scope
    app_scope = _get_app_di_scope()
    if app_scope is None:
        raise RuntimeError("No active DIScope is available")
    return app_scope


def get_query_cache() -> ClientQueryCache:
    """Resolve or lazily create the :class:`ClientQueryCache` for the active DI scope.

    Anchors newly created caches on the root ``DIScope`` of the active
    ``RenderContext`` so sibling components share one cache without leaking
    across separate applications or render contexts.

    Returns:
        The per-context :class:`ClientQueryCache` instance.

    """
    scope = _current_scope()
    existing = scope.inject(_QUERY_CACHE_KEY, default=None)
    if isinstance(existing, ClientQueryCache):
        return existing
    cache = ClientQueryCache()
    root = scope
    while root._parent is not None:
        root = root._parent
    root.provide(_QUERY_CACHE_KEY, cache)
    return cache


__all__ = [
    "CacheKey",
    "ClientQueryCache",
    "canonical_params_key",
    "get_query_cache",
]
