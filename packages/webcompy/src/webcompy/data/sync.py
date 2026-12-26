"""Atomic server-to-SQLite table synchronization (replace and watermark upsert)."""

from __future__ import annotations

import asyncio
import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, TypeVar, cast, get_origin

from webcompy.data.cache import ClientQueryCache, get_query_cache
from webcompy.data.contracts import (
    INTERNAL_CONTROL_PREFIX,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
    _normalize_tags,
)
from webcompy.data.datasource import DataSource, WorkerDataSource, inject_data_source
from webcompy.rpc import Procedure, RpcError

P = TypeVar("P")
BatchT = TypeVar("BatchT")
ApplyP = TypeVar("ApplyP")
ApplyR = TypeVar("ApplyR")

SyncMode = Literal["replace", "upsert"]
"""Synchronization strategy for :class:`TableSyncSpec` (``"replace"`` or ``"upsert"``)."""

SYNC_META_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS _webcompy_sync_meta (
    dataset TEXT PRIMARY KEY,
    cursor TEXT NOT NULL,
    synced_at TEXT NOT NULL
);
"""
"""Idempotent DDL creating the ``_webcompy_sync_meta`` watermark cursor table."""


@dataclass(frozen=True)
class _GetSyncCursorParams:
    dataset: str


@dataclass(frozen=True)
class _GetSyncCursorResult:
    cursor: str | None = None


_GET_SYNC_CURSOR_PROC: Procedure[_GetSyncCursorParams, _GetSyncCursorResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}get_sync_cursor",
    _GetSyncCursorParams,
    _GetSyncCursorResult,
)


@dataclass(frozen=True)
class SyncRunResult:
    """Summary returned by :meth:`SyncEngine.sync`.

    Args:
        dataset: Logical dataset name that was synchronized.
        cursor: Final watermark cursor after sync, or ``None``.
        batches_applied: Number of batches applied to the local store.

    Attributes:
        dataset: Logical dataset name.
        cursor: Final watermark cursor or ``None``.
        batches_applied: Count of applied batches.

    """

    dataset: str
    cursor: str | None
    batches_applied: int


class TableSyncSpec[P, BatchT, ApplyP, ApplyR]:
    """Declarative specification for synchronizing a server dataset into local SQLite.

    Note:
        When ``query`` is a :class:`StreamingQueryContract` and ``mode="replace"``,
        :class:`SyncEngine` stages all streamed chunks in memory before calling
        ``apply_worker_mutation`` inside a single atomic transaction. For large
        datasets, prefer ``mode="upsert"`` watermark delta syncs or bulk
        snapshot downloads via :class:`DatasetTicket` and
        ``SqliteWorkerConnection.import_bytes()``.

    Args:
        dataset: Unique logical dataset identifier (key in
            ``_webcompy_sync_meta``).
        query: Server-side :class:`QueryContract` or
            :class:`StreamingQueryContract` supplying snapshot or delta batches.
        apply_worker_mutation: Local :class:`MutationContract` bound on
            ``SqliteWorkerConnection`` applying each batch transactionally.
        mode: Sync strategy, ``"replace"`` (default) or ``"upsert"``.
        params_factory: Callable ``(cursor: str | None) -> P`` constructing
            the server query parameters from the current watermark cursor.
        apply_params_factory: Optional callable ``(batch: BatchT) -> ApplyP``
            adapting a fetched batch into the mutation parameters. Defaults to
            passing ``batch`` directly when ``BatchT`` matches ``ApplyP``.
        cursor_extractor: Optional callable ``(batch: BatchT, result: ApplyR) -> str | None``
            extracting the new watermark cursor. Defaults to checking
            ``result.cursor``, ``batch.cursor``, or ``batch.next_cursor``.
        invalidates_tags: Cache tags invalidated on :class:`ClientQueryCache`
            after ``local_source.flush()`` completes.

    Attributes:
        dataset: Logical dataset identifier.
        query: Server query or streaming query contract.
        apply_worker_mutation: Local worker mutation contract.
        mode: Synchronization mode (``"replace"`` or ``"upsert"``).
        params_factory: Factory building server query parameters from cursor.
        apply_params_factory: Optional adapter from fetched batch to mutation params.
        cursor_extractor: Optional watermark cursor extractor.
        invalidates_tags: Tuple of cache tags invalidated after sync.

    Raises:
        TypeError: If ``query``, ``apply_worker_mutation``, or
            ``params_factory`` has an invalid type.
        ValueError: If ``dataset`` is empty or ``mode`` is invalid.

    """

    def __init__(
        self,
        dataset: str,
        query: QueryContract[P, BatchT] | StreamingQueryContract[P, BatchT],
        apply_worker_mutation: MutationContract[ApplyP, ApplyR],
        *,
        mode: SyncMode = "replace",
        params_factory: Callable[[str | None], P],
        apply_params_factory: Callable[[BatchT], ApplyP] | None = None,
        cursor_extractor: Callable[[BatchT, ApplyR], str | None] | None = None,
        invalidates_tags: Sequence[str] = (),
    ) -> None:
        if not isinstance(dataset, str) or not dataset.strip():
            raise ValueError("TableSyncSpec.dataset must be a non-empty string")
        if not isinstance(query, (QueryContract, StreamingQueryContract)):
            raise TypeError("TableSyncSpec.query must be a QueryContract or StreamingQueryContract")
        if not isinstance(apply_worker_mutation, MutationContract):
            raise TypeError("TableSyncSpec.apply_worker_mutation must be a MutationContract")
        if mode not in ("replace", "upsert"):
            raise ValueError(f"Unsupported TableSyncSpec.mode {mode!r}; expected 'replace' or 'upsert'")
        if not callable(params_factory):
            raise TypeError("TableSyncSpec.params_factory must be callable")

        self.dataset = dataset
        self.query = query
        self.apply_worker_mutation = apply_worker_mutation
        self.mode: SyncMode = mode
        self.params_factory = params_factory
        self.apply_params_factory = apply_params_factory
        self.cursor_extractor = cursor_extractor
        self.invalidates_tags = _normalize_tags(invalidates_tags)


def _extract_cursor(
    spec: TableSyncSpec[Any, Any, Any, Any], batch: Any, result: Any, current: str | None
) -> str | None:
    if spec.cursor_extractor is not None:
        return spec.cursor_extractor(batch, result)
    for obj in (result, batch):
        for attr in ("cursor", "next_cursor"):
            val = getattr(obj, attr, None)
            if isinstance(val, str) and val != "":
                return val
    return current


class SyncEngine:
    """Coordinator pulling datasets from a server :class:`DataSource` into a local worker.

    Args:
        server_source: Optional explicit server :class:`DataSource`. When
            omitted, resolved via ``inject_data_source(server_source_name)``.
        local_source: Optional explicit local :class:`DataSource`. When
            omitted, resolved via ``inject_data_source(local_source_name)``.
        server_source_name: DI name of the server data source. Defaults to
            ``"server"``.
        local_source_name: DI name of the local data source. Defaults to
            ``"local"``.
        cache: Optional :class:`ClientQueryCache` to invalidate after sync.

    """

    def __init__(
        self,
        *,
        server_source: DataSource | None = None,
        local_source: DataSource | None = None,
        server_source_name: str = "server",
        local_source_name: str = "local",
        cache: ClientQueryCache | None = None,
    ) -> None:
        self._server_source = server_source
        self._local_source = local_source
        self._server_source_name = server_source_name
        self._local_source_name = local_source_name
        self._cache = cache
        self._cursors: dict[str, str | None] = {}
        self._dataset_locks: dict[tuple[asyncio.AbstractEventLoop, str], asyncio.Lock] = {}

    async def _read_cursor(self, local_ds: DataSource, dataset: str) -> str | None:
        if isinstance(local_ds, WorkerDataSource):
            try:
                client = local_ds._resolve_client()
                res = await _GET_SYNC_CURSOR_PROC(client, _GetSyncCursorParams(dataset=dataset))
                self._cursors[dataset] = res.cursor
                return res.cursor
            except (RpcError, LookupError, KeyError, NotImplementedError):
                pass
        return self._cursors.get(dataset)

    async def sync(
        self,
        spec: TableSyncSpec[P, BatchT, ApplyP, ApplyR],
        *,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> SyncRunResult:
        """Execute one synchronization pass for ``spec``.

        Pulls snapshot or watermark delta batches from the server source,
        applies them transactionally on the local worker, calls
        ``await local_source.flush()``, and invalidates ``spec.invalidates_tags``
        on :class:`ClientQueryCache`.

        Executions for the same dataset on this engine are serialized: a
        concurrent call waits for the in-flight pass and then reads the
        updated watermark cursor, so batches and cursor updates cannot
        interleave out of order.

        For streaming ``mode="replace"`` specs, all streamed chunks are staged
        in memory before applying so cross-chunk replacement remains atomic in
        one transaction; large datasets should use ``mode="upsert"`` or
        ``DatasetTicket`` + ``import_bytes()``.

        Args:
            spec: :class:`TableSyncSpec` describing the dataset sync.
            is_cancelled: Optional zero-argument predicate checked between
                network/apply/flush phases to abort an unmounted sync.

        Returns:
            A :class:`SyncRunResult` summarizing the final cursor and batch
            count.

        """
        loop = asyncio.get_running_loop()
        for stale_key in [key for key in self._dataset_locks if key[0].is_closed()]:
            del self._dataset_locks[stale_key]
        lock_key = (loop, spec.dataset)
        lock = self._dataset_locks.get(lock_key)
        if lock is None:
            lock = asyncio.Lock()
            self._dataset_locks[lock_key] = lock
        async with lock:
            return await self._sync_locked(spec, is_cancelled=is_cancelled)

    async def _sync_locked(
        self,
        spec: TableSyncSpec[P, BatchT, ApplyP, ApplyR],
        *,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> SyncRunResult:
        server_ds = (
            self._server_source if self._server_source is not None else inject_data_source(self._server_source_name)
        )
        local_ds = self._local_source if self._local_source is not None else inject_data_source(self._local_source_name)

        cursor = await self._read_cursor(local_ds, spec.dataset) if spec.mode == "upsert" else None
        latest_cursor = cursor
        if is_cancelled is not None and is_cancelled():
            return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=0)
        params = spec.params_factory(cursor)

        batches_applied = 0

        if isinstance(spec.query, QueryContract):
            batch = await server_ds.call_query(spec.query, params)
            if is_cancelled is not None and is_cancelled():
                return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=0)
            apply_params: Any = spec.apply_params_factory(batch) if spec.apply_params_factory is not None else batch
            apply_res = await local_ds.call_mutation(spec.apply_worker_mutation, apply_params)
            latest_cursor = _extract_cursor(spec, batch, apply_res, latest_cursor)
            batches_applied = 1
        elif spec.mode == "replace":
            staged: list[Any] = []
            stream = server_ds.stream_query(spec.query, params)
            try:
                async for batch in stream:
                    if is_cancelled is not None and is_cancelled():
                        return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=0)
                    staged.append(batch)
            finally:
                stream.close()
            if is_cancelled is not None and is_cancelled():
                return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=0)
            if staged:
                merged = _merge_replace_batches(staged)
                batches_applied = len(staged)
            else:
                merged = _build_empty_replace_batch(spec)
                batches_applied = 0
            apply_params = spec.apply_params_factory(merged) if spec.apply_params_factory is not None else merged
            apply_res = await local_ds.call_mutation(spec.apply_worker_mutation, apply_params)
            latest_cursor = _extract_cursor(spec, merged, apply_res, latest_cursor)
        else:
            stream = server_ds.stream_query(spec.query, params)
            try:
                async for batch in stream:
                    if is_cancelled is not None and is_cancelled():
                        return SyncRunResult(
                            dataset=spec.dataset, cursor=latest_cursor, batches_applied=batches_applied
                        )
                    apply_params: Any = (
                        spec.apply_params_factory(batch) if spec.apply_params_factory is not None else batch
                    )
                    apply_res = await local_ds.call_mutation(spec.apply_worker_mutation, apply_params)
                    latest_cursor = _extract_cursor(spec, batch, apply_res, latest_cursor)
                    batches_applied += 1
            finally:
                stream.close()

        if is_cancelled is not None and is_cancelled():
            return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=batches_applied)

        await local_ds.flush()
        self._cursors[spec.dataset] = latest_cursor
        if spec.invalidates_tags and not (is_cancelled is not None and is_cancelled()):
            cache = self._cache if self._cache is not None else get_query_cache()
            cache.invalidate(tags=spec.invalidates_tags)
        return SyncRunResult(dataset=spec.dataset, cursor=latest_cursor, batches_applied=batches_applied)


def _merge_replace_batches(batches: list[Any]) -> Any:
    if len(batches) == 1:
        return batches[0]
    first = batches[0]
    if isinstance(first, list):
        merged_list: list[Any] = []
        for b in batches:
            if not isinstance(b, list):
                raise TypeError(f"Mixed batch types in replace stream: expected list, got {type(b).__name__}")
            merged_list.extend(b)
        return merged_list
    if isinstance(first, tuple):
        merged_tuple: list[Any] = []
        for b in batches:
            if not isinstance(b, tuple):
                raise TypeError(f"Mixed batch types in replace stream: expected tuple, got {type(b).__name__}")
            merged_tuple.extend(b)
        return tuple(merged_tuple)
    if dataclasses.is_dataclass(first) and not isinstance(first, type) and hasattr(first, "rows"):
        merged_rows: list[Any] = []
        for b in batches:
            if not hasattr(b, "rows"):
                raise TypeError(f"Mixed batch types in replace stream: missing 'rows' on {type(b).__name__}")
            merged_rows.extend(b.rows)
        last = batches[-1]
        rows_value: Any = tuple(merged_rows) if isinstance(cast("Any", first).rows, tuple) else merged_rows
        return dataclasses.replace(last, rows=rows_value)
    raise TypeError(f"Cannot merge multi-chunk replace batches of type {type(first).__name__}")


def _empty_value_for_field(field_name: str, field_type: Any) -> tuple[bool, Any]:
    from typing import get_args

    origin = get_origin(field_type) or field_type
    if origin is list or (field_name in ("rows", "deleted_ids") and origin is not tuple):
        return True, []
    if origin is tuple:
        return True, ()
    if origin is dict:
        return True, {}
    if origin is set:
        return True, set()
    if type(None) in get_args(field_type):
        return True, None
    if field_type is str:
        return True, ""
    if field_type is bool:
        return True, False
    if field_type is int:
        return True, 0
    if field_type is float:
        return True, 0.0
    return False, None


def _build_empty_for_type(target_type: Any) -> tuple[bool, Any]:
    origin = get_origin(target_type) or target_type
    if origin is list:
        return True, []
    if origin is tuple:
        return True, ()
    if dataclasses.is_dataclass(target_type) and isinstance(target_type, type):
        from typing import get_type_hints

        try:
            hints = get_type_hints(target_type)
        except Exception:
            hints = {}
        kwargs: dict[str, Any] = {}
        can_build = True
        for f in dataclasses.fields(target_type):
            if f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING:
                continue
            ftype = hints.get(f.name, f.type)
            ok, empty_val = _empty_value_for_field(f.name, ftype)
            if not ok:
                can_build = False
                break
            kwargs[f.name] = empty_val
        if can_build:
            try:
                return True, cast("Any", target_type)(**kwargs)
            except TypeError:
                pass
    return False, None


def _build_empty_replace_batch(spec: TableSyncSpec[Any, Any, Any, Any]) -> Any:
    if spec.apply_params_factory is not None:
        if isinstance(spec.query, StreamingQueryContract):
            ok, empty_chunk = _build_empty_for_type(spec.query.chunk_type)
            if ok:
                return empty_chunk
        return []
    ptype = spec.apply_worker_mutation.params_type
    ok, empty_payload = _build_empty_for_type(ptype)
    if ok:
        return empty_payload
    raise TypeError(
        f"Empty streaming replace sync for {spec.dataset!r} cannot construct empty payload for {ptype!r}; "
        "provide apply_params_factory or use a list/tuple/rows-dataclass params type"
    )


__all__ = [
    "SYNC_META_TABLE_SQL",
    "SyncEngine",
    "SyncMode",
    "SyncRunResult",
    "TableSyncSpec",
]
