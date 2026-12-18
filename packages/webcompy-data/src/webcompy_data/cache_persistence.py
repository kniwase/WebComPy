"""L2 IndexedDB binary cache persistence using WCPB v1 framing."""

from __future__ import annotations

import hashlib
import time
import warnings
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from webcompy.ajax._serde import from_json
from webcompy.di import InjectKey, inject, provide
from webcompy.hydration._transfer_meta import apply_transfer_meta, encode_with_meta
from webcompy.ports._keys import INDEXED_DB_PORT_KEY
from webcompy.rpc import WcpbDecodeError, decode_wcpb
from webcompy.rpc._binary_codec import _encode_wcpb_with_builder, _FrameBuilder
from webcompy.storage import StorageQuotaError
from webcompy_data.cache import CacheKey

if TYPE_CHECKING:
    from webcompy.app import WebComPyApp
    from webcompy.app._render_context import RenderContext
    from webcompy.ports._indexed_db import IndexedDBPort

R = TypeVar("R")


def _safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class IndexedDBCachePersistence:
    """L2 IndexedDB cache persistence storing ``persist=True`` entries as raw WCPB v1 frames.

    Binary leaves (such as :class:`~webcompy_data.ArrowTableBytes` and
    :class:`~webcompy_data.ParquetBytes`) are stored zero-Base64 in WCPB v1
    sidecar buffers. On :class:`~webcompy.storage.StorageQuotaError`, evicts
    the oldest cached entries under ``prefix`` once and degrades gracefully to
    L1-only caching if storage remains full.

    Args:
        prefix: Key prefix isolating cache entries in ``IndexedDBPort``.
            Defaults to ``"wcp-data-cache:"``.
        max_entries: Maximum number of L2 entries retained under ``prefix``.
            Defaults to ``256``.

    Attributes:
        prefix: Key prefix used in ``IndexedDBPort``.
        max_entries: Maximum retained L2 entry count.

    Raises:
        ValueError: If ``prefix`` is empty or ``max_entries`` is less than 1.

    """

    def __init__(self, *, prefix: str = "wcp-data-cache:", max_entries: int = 256) -> None:
        if not isinstance(prefix, str) or not prefix:
            raise ValueError("IndexedDBCachePersistence prefix must be a non-empty str")
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries < 1:
            raise ValueError(f"max_entries must be a positive int, got {max_entries!r}")
        self._prefix = prefix
        self._max_entries = max_entries
        self._ts_index: dict[str, int] = {}

    @property
    def prefix(self) -> str:
        """Return the storage key prefix."""
        return self._prefix

    @property
    def max_entries(self) -> int:
        """Return the maximum number of retained L2 entries."""
        return self._max_entries

    def storage_key(self, key: CacheKey) -> str:
        """Map a :class:`CacheKey` to a compact prefixed IndexedDB storage key.

        Args:
            key: Composite L1 cache key.

        Returns:
            Prefixed SHA-256 hex storage key string.

        """
        raw = f"{key.source_name}|{key.contract_name}|{key.params_key}".encode()
        return f"{self._prefix}{hashlib.sha256(raw).hexdigest()}"

    def _get_port(self) -> IndexedDBPort | None:
        port = inject(INDEXED_DB_PORT_KEY, default=None)
        if port is None or getattr(port, "noop", False):
            return None
        return port

    async def load(self, key: CacheKey, result_type: type[R]) -> tuple[R, int] | None:
        """Load and reconstruct a typed cached value from L2 IndexedDB.

        Degrades fail-open to ``None`` with a ``RuntimeWarning`` if the
        underlying ``IndexedDBPort`` raises an unexpected error.

        Args:
            key: Composite cache key to look up.
            result_type: Declared ``QueryContract.result_type`` used for
                schema-driven reconstruction.

        Returns:
            ``(decoded_value, updated_at_ms)`` on cache hit, or ``None`` on
            miss, decode failure, or storage error.

        """
        port = self._get_port()
        if port is None:
            return None
        skey = self.storage_key(key)
        try:
            raw = await port.get(skey)
        except Exception as err:
            warnings.warn(
                f"IndexedDBCachePersistence load failed for {key.contract_name!r}: {err}",
                RuntimeWarning,
                stacklevel=2,
            )
            return None
        if raw is None:
            self._ts_index.pop(skey, None)
            return None
        try:
            envelope = decode_wcpb(raw)
        except WcpbDecodeError:
            return None
        if not isinstance(envelope, Mapping) or "data" not in envelope:
            return None
        data = envelope["data"]
        meta = envelope.get("meta")
        if isinstance(meta, Mapping) and meta:
            try:
                data = apply_transfer_meta(data, meta, strict=False)
            except ValueError:
                return None
        try:
            reconstructed = from_json(result_type, data)
        except (TypeError, ValueError):
            return None
        updated_at_ms = _safe_int(envelope.get("updated_at_ms", 0), 0)
        self._ts_index[skey] = updated_at_ms
        return reconstructed, updated_at_ms

    async def _evict_oldest(
        self,
        port: IndexedDBPort,
        count: int,
        *,
        exclude_keys: set[str] | None = None,
    ) -> int:
        keys = await port.keys(self._prefix)
        if not keys or count <= 0:
            return 0
        stamped: list[tuple[int, str]] = []
        for k in keys:
            if exclude_keys is not None and k in exclude_keys:
                continue
            ts = self._ts_index.get(k)
            if ts is None:
                raw = await port.get(k)
                ts = 0
                if raw is not None:
                    try:
                        env = decode_wcpb(raw)
                        if isinstance(env, Mapping):
                            ts = _safe_int(env.get("updated_at_ms", 0), 0)
                    except (WcpbDecodeError, TypeError, ValueError):
                        ts = 0
                self._ts_index[k] = ts
            stamped.append((ts, k))
        stamped.sort(key=lambda pair: pair[0])
        removed = 0
        for _, k in stamped[:count]:
            await port.delete(k)
            self._ts_index.pop(k, None)
            removed += 1
        return removed

    async def save(
        self,
        key: CacheKey,
        value: Any,
        *,
        tags: tuple[str, ...] = (),
        updated_at_ms: int = 0,
    ) -> bool:
        """Persist a query result into L2 IndexedDB as a raw WCPB v1 frame.

        Degrades fail-open to ``False`` with a ``RuntimeWarning`` on
        serialization, quota, or storage errors so L1/network query execution
        is never disrupted.

        Args:
            key: Composite cache key.
            value: Query result value to persist.
            tags: Invalidation tags associated with the entry.
            updated_at_ms: Wall-clock epoch millisecond timestamp. When ``0``
                (default), uses the current wall-clock time.

        Returns:
            ``True`` when persisted, or ``False`` when skipped or degraded due
            to no-op port, persistent ``StorageQuotaError``, or storage error.

        """
        port = self._get_port()
        if port is None:
            return False

        effective_ts = updated_at_ms if updated_at_ms > 0 else int(time.time() * 1000)
        skey = self.storage_key(key)
        try:
            builder = _FrameBuilder()
            extracted = builder.extract(value)
            encoded_data, meta = encode_with_meta(extracted)
            envelope = {
                "updated_at_ms": effective_ts,
                "tags": list(tags),
                "data": encoded_data,
                "meta": meta,
            }
            frame = _encode_wcpb_with_builder(envelope, builder)
        except Exception as err:
            warnings.warn(
                f"IndexedDBCachePersistence encode failed for {key.contract_name!r}: {err}",
                RuntimeWarning,
                stacklevel=2,
            )
            return False

        try:
            await port.put(skey, frame)
        except StorageQuotaError:
            try:
                existing_keys = await port.keys(self._prefix)
                evict_n = max(1, len(existing_keys) // 2)
                evicted = await self._evict_oldest(port, evict_n, exclude_keys={skey})
                if evicted > 0:
                    await port.put(skey, frame)
                else:
                    warnings.warn(
                        f"IndexedDBCachePersistence quota exceeded for {key.contract_name!r}; degrading to L1-only",
                        RuntimeWarning,
                        stacklevel=2,
                    )
                    return False
            except StorageQuotaError:
                warnings.warn(
                    f"IndexedDBCachePersistence quota exceeded for {key.contract_name!r}; degrading to L1-only",
                    RuntimeWarning,
                    stacklevel=2,
                )
                return False
            except Exception as err:
                warnings.warn(
                    f"IndexedDBCachePersistence quota recovery failed for {key.contract_name!r}: {err}",
                    RuntimeWarning,
                    stacklevel=2,
                )
                return False
        except Exception as err:
            warnings.warn(
                f"IndexedDBCachePersistence save failed for {key.contract_name!r}: {err}",
                RuntimeWarning,
                stacklevel=2,
            )
            return False

        self._ts_index[skey] = effective_ts
        try:
            all_keys = await port.keys(self._prefix)
            overflow = len(all_keys) - self._max_entries
            if overflow > 0:
                await self._evict_oldest(port, overflow, exclude_keys={skey})
        except Exception as err:
            warnings.warn(
                f"IndexedDBCachePersistence overflow eviction failed for {key.contract_name!r}: {err}",
                RuntimeWarning,
                stacklevel=2,
            )
        return True

    async def clear(self) -> None:
        """Delete all L2 cache entries stored under ``self.prefix``."""
        self._ts_index.clear()
        port = self._get_port()
        if port is not None:
            await port.clear(self._prefix)


_CACHE_PERSISTENCE_KEY: InjectKey[IndexedDBCachePersistence] = InjectKey("webcompy-data-cache-persistence")


def provide_cache_persistence(
    persistence: IndexedDBCachePersistence,
    *,
    app: WebComPyApp | None = None,
) -> IndexedDBCachePersistence:
    """Register L2 :class:`IndexedDBCachePersistence` in the active DI scope or app.

    Args:
        persistence: :class:`IndexedDBCachePersistence` instance to register.
        app: Optional :class:`~webcompy.app.WebComPyApp` for application-level
            registration.

    Returns:
        The registered ``persistence`` instance.

    Raises:
        TypeError: If ``persistence`` is not an :class:`IndexedDBCachePersistence`.

    """
    if not isinstance(persistence, IndexedDBCachePersistence):
        raise TypeError(f"Expected IndexedDBCachePersistence, got {type(persistence).__name__}")
    if app is not None:

        def _init_on_context(ctx: RenderContext) -> None:
            ctx.di_scope.provide(_CACHE_PERSISTENCE_KEY, persistence)

        app._add_context_init_hook(_init_on_context, key="webcompy_data.cache_persistence")
        return persistence

    provide(_CACHE_PERSISTENCE_KEY, persistence)
    return persistence


def get_cache_persistence() -> IndexedDBCachePersistence | None:
    """Return the active :class:`IndexedDBCachePersistence` or ``None`` if unconfigured.

    Returns:
        The registered :class:`IndexedDBCachePersistence` in the active scope,
        or ``None``.

    """
    found = inject(_CACHE_PERSISTENCE_KEY, default=None)
    return found if isinstance(found, IndexedDBCachePersistence) else None


__all__ = [
    "IndexedDBCachePersistence",
    "get_cache_persistence",
    "provide_cache_persistence",
]
