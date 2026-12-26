"""Reactive data hooks: use_query, use_mutation, and use_streaming_query."""

from __future__ import annotations

import asyncio
import hashlib
import warnings
from collections.abc import Awaitable, Callable, Coroutine, Mapping, Sequence
from typing import TYPE_CHECKING, Any, TypeVar, cast

from webcompy.aio import AsyncState
from webcompy.aio._aio import _aio_run_task
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.rpc import RpcStream, RpcStreamState
from webcompy.signal import Computed, ReactiveList, Signal, SignalBase, effect, use_state
from webcompy.utils._environment import is_live_client
from webcompy.data.cache import CacheKey, get_query_cache
from webcompy.data.cache_persistence import get_cache_persistence
from webcompy.data.contracts import MutationContract, QueryContract, StreamingQueryContract, _normalize_tags
from webcompy.data.datasource import ServerDataSource, inject_data_source

if TYPE_CHECKING:
    from webcompy.data.sync import SyncRunResult, TableSyncSpec

P = TypeVar("P")
R = TypeVar("R")
Chunk = TypeVar("Chunk")

ParamsInput = P | SignalBase[P] | Callable[[], P]
EnabledInput = bool | SignalBase[bool] | Callable[[], bool]


def _resolve_reactive[T](value: T | SignalBase[T] | Callable[[], T]) -> T:
    if isinstance(value, SignalBase):
        return value.value
    if callable(value):
        return cast("T", value())
    return value


def _schedule_coro(coro: Coroutine[Any, Any, Any], *, render: bool = False) -> None:
    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        scheduler.schedule(coro, render=render)
        return
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        warnings.warn(
            "webcompy.data: no AsyncSchedulerPort or running event loop; dropping scheduled coroutine",
            RuntimeWarning,
            stacklevel=2,
        )
        coro.close()
        return
    _aio_run_task(coro)


class QueryResult[R]:
    """Reactive query state handle returned by :func:`use_query`.

    Args:
        data: Reactive signal holding the latest resolved data or ``None``.
        error: Reactive signal holding the latest exception or ``None``.
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        is_fetching: Signal that is ``True`` while a fetch or background
            revalidation is in flight.
        is_stale: Signal that is ``True`` when the displayed value is stale.
        from_cache: Signal that is ``True`` when the displayed value was
            hydrated from L2 IndexedDB persistence.
        refetch_fn: Async callable triggering a forced refetch.

    Attributes:
        data: Reactive signal holding the resolved query result or ``None``.
        error: Reactive signal holding the latest exception or ``None``.
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        is_loading: Computed boolean signal, ``True`` during initial load.
        is_fetching: Signal indicating any active network/worker fetch.
        is_stale: Signal indicating whether the cached data is stale.
        from_cache: Signal indicating whether data came from L2 cache.

    """

    def __init__(
        self,
        *,
        data: Signal[R | None],
        error: Signal[Exception | None],
        state: Signal[AsyncState],
        is_fetching: Signal[bool],
        is_stale: Signal[bool],
        from_cache: Signal[bool],
        refetch_fn: Callable[[], Awaitable[R | None]],
    ) -> None:
        self.data = data
        self.error = error
        self.state = state
        self.is_fetching = is_fetching
        self.is_stale = is_stale
        self.from_cache = from_cache
        self.is_loading: Computed[bool] = Computed(
            lambda: self.state.value == AsyncState.LOADING and self.data.value is None
        )
        self._refetch_fn = refetch_fn

    async def refetch(self) -> R | None:
        """Force a fresh fetch of the current query parameters.

        Returns:
            The newly fetched query result, or ``None`` if disabled or disposed.

        """
        return await self._refetch_fn()


def use_query[P, R](
    contract: QueryContract[P, R],
    params: ParamsInput[P],
    *,
    source: str = "default",
    enabled: EnabledInput = True,
    stale_time: float | None = None,
    keep_previous_data: bool = False,
) -> QueryResult[R]:
    """Subscribe a component to a :class:`QueryContract` with SWR caching and L2 hydration.

    Tracks reactive ``params`` and ``enabled`` inputs (static values,
    :class:`~webcompy.signal.SignalBase`, or zero-arg callables), deduplicates
    concurrent fetches via :class:`~webcompy.data.ClientQueryCache`, hydrates
    L2 :class:`~webcompy.data.IndexedDBCachePersistence` on cold starts when
    ``contract.persist=True``, and detaches all subscriptions on component
    destruction.

    Args:
        contract: Query contract declaration to execute.
        params: Static parameter dataclass, reactive signal, or callable
            returning the parameter dataclass.
        source: Logical :class:`~webcompy.data.DataSource` name. Defaults to
            ``"default"``.
        enabled: Static boolean, reactive signal, or callable controlling
            whether fetching is active. Defaults to ``True``.
        stale_time: Optional freshness window override in seconds.
        keep_previous_data: When ``True``, retain the previous query's ``data``
            while fetching new ``params``. Defaults to ``False``.

    Returns:
        A reactive :class:`QueryResult` handle.

    """
    cache = get_query_cache()
    ds = inject_data_source(source)
    persistence = get_cache_persistence()
    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    effective_stale = contract.stale_time if stale_time is None else stale_time

    data_sig: Signal[R | None] = Signal(None)
    error_sig: Signal[Exception | None] = Signal(None)
    state_sig: Signal[AsyncState] = Signal(AsyncState.PENDING)
    is_fetching_sig: Signal[bool] = Signal(False)
    is_stale_sig: Signal[bool] = Signal(False)
    from_cache_sig: Signal[bool] = Signal(False)

    disposed = False
    generation = 0
    unsubscribe_cache: Callable[[], None] | None = None
    active_params: list[P | None] = [None]
    active_enabled: list[bool] = [False]

    def _schedule_local(coro: Coroutine[Any, Any, Any], *, render: bool = False) -> None:
        if scheduler is not None:
            scheduler.schedule(coro, render=render)
            return
        _schedule_coro(coro, render=render)

    def _try_ssr_transfer_signal(key: CacheKey) -> Signal[Any] | None:
        from webcompy.signal._composable import _get_active_component_context

        if _get_active_component_context() is None:
            return None
        try:
            digest = hashlib.sha256(f"{key.source_name}|{key.contract_name}|{key.params_key}".encode()).hexdigest()[:16]
            return use_state(f"__wcp_data_q__{digest}", lambda: None)
        except Exception:
            return None

    async def _run_fetch(
        current_params: P,
        key: CacheKey,
        gen: int,
        *,
        force: bool = False,
        transfer_sig: Signal[Any] | None = None,
    ) -> R | None:
        if disposed or gen != generation:
            return None

        force_network = force
        entry = cache._get_entry(key)
        if not force and entry is not None:
            data_sig.value = entry.value
            error_sig.value = None
            state_sig.value = AsyncState.SUCCESS
            from_cache_sig.value = entry.from_cache
            if cache._is_fresh(entry, effective_stale):
                is_stale_sig.value = False
                is_fetching_sig.value = False
                return entry.value
            is_stale_sig.value = True
            force_network = True

        error_sig.value = None
        if data_sig._value is None:
            state_sig.value = AsyncState.LOADING
            is_stale_sig.value = False
            from_cache_sig.value = False
        is_fetching_sig.value = True

        try:
            result = await cache._fetch_query_internal(
                contract,
                current_params,
                source=source,
                stale_time=effective_stale,
                force=force_network,
                data_source=ds,
                persistence=persistence,
            )
        except Exception as err:
            if disposed or gen != generation:
                return None
            error_sig.value = err
            if data_sig._value is None:
                state_sig.value = AsyncState.ERROR
            is_fetching_sig.value = False
            return None

        if disposed or gen != generation:
            return None
        entry_after = cache._get_entry(key)
        data_sig.value = result
        error_sig.value = None
        state_sig.value = AsyncState.SUCCESS
        is_stale_sig.value = False
        from_cache_sig.value = entry_after.from_cache if entry_after is not None else False
        is_fetching_sig.value = False
        if transfer_sig is not None and not is_live_client():
            transfer_sig.value = {"__wcp_data_ssr__": True, "value": result}
        return result

    def _trigger(*, force: bool = False) -> None:
        nonlocal generation, unsubscribe_cache
        if disposed:
            return

        is_en = bool(_resolve_reactive(enabled))
        active_enabled[0] = is_en
        if not is_en:
            generation += 1
            if unsubscribe_cache is not None:
                unsubscribe_cache()
                unsubscribe_cache = None
            is_fetching_sig.value = False
            return

        current_params = _resolve_reactive(params)
        active_params[0] = current_params
        key = cache.make_key(contract, current_params, source=source)

        generation += 1
        gen = generation

        if unsubscribe_cache is not None:
            unsubscribe_cache()
            unsubscribe_cache = None

        if not keep_previous_data and cache._get_entry(key) is None:
            data_sig.value = None
            error_sig.value = None
            state_sig.value = AsyncState.PENDING
            is_stale_sig.value = False
            from_cache_sig.value = False

        transfer_sig = _try_ssr_transfer_signal(key)
        if transfer_sig is not None and transfer_sig._value is not None and cache._get_entry(key) is None:
            raw_transfer = transfer_sig._value
            if isinstance(raw_transfer, Mapping) and raw_transfer.get("__wcp_data_ssr__") is True:
                payload = raw_transfer.get("value")
            else:
                payload = raw_transfer

            from webcompy.ajax._serde import from_json

            restore_ok = False
            restored: Any = None
            if payload is None and contract.result_type is type(None):
                restored = None
                restore_ok = True
            else:
                try:
                    restored = from_json(contract.result_type, payload)
                    restore_ok = True
                except (TypeError, ValueError):
                    restore_ok = False
            if restore_ok:
                cache.set_query_data(contract, current_params, restored, source=source, from_cache=False)

        last_seen_epoch = [cache._key_epochs.get(key, 0)]

        def _on_invalidate() -> None:
            nonlocal generation
            if disposed or not active_enabled[0]:
                return
            last_seen_epoch[0] = cache._key_epochs.get(key, 0)
            generation += 1
            next_gen = generation
            is_stale_sig.value = True
            _schedule_local(_run_fetch(current_params, key, next_gen, force=True), render=False)

        def _on_update() -> None:
            nonlocal generation
            if disposed or not active_enabled[0]:
                return
            entry_now = cache._get_entry(key)
            if entry_now is None:
                return
            cur_epoch = cache._key_epochs.get(key, 0)
            data_sig.value = entry_now.value
            error_sig.value = None
            state_sig.value = AsyncState.SUCCESS
            from_cache_sig.value = entry_now.from_cache
            is_stale_sig.value = (
                not cache._is_fresh(entry_now, effective_stale) if entry_now.from_cache else entry_now.invalidated
            )
            if cur_epoch != last_seen_epoch[0]:
                last_seen_epoch[0] = cur_epoch
                generation += 1
                is_fetching_sig.value = False

        unsubscribe_cache = cache.subscribe(key, _on_invalidate, tags=contract.tags, on_update=_on_update)

        entry = cache._get_entry(key)
        if not force and entry is not None:
            data_sig.value = entry.value
            error_sig.value = None
            state_sig.value = AsyncState.SUCCESS
            from_cache_sig.value = entry.from_cache
            if cache._is_fresh(entry, effective_stale):
                is_stale_sig.value = False
                is_fetching_sig.value = False
                return
            is_stale_sig.value = True

        is_ssr_server_render = (not is_live_client()) and isinstance(ds, ServerDataSource)
        _schedule_local(
            _run_fetch(current_params, key, gen, force=force, transfer_sig=transfer_sig),
            render=is_ssr_server_render,
        )

    async def _refetch() -> R | None:
        nonlocal generation
        if disposed or not active_enabled[0] or active_params[0] is None:
            return None
        current_params = active_params[0]
        key = cache.make_key(contract, current_params, source=source)
        generation += 1
        next_gen = generation
        return await _run_fetch(current_params, key, next_gen, force=True)

    handle = effect(lambda: _trigger(force=False))

    def _cleanup() -> None:
        nonlocal disposed, unsubscribe_cache
        disposed = True
        handle.dispose()
        if unsubscribe_cache is not None:
            unsubscribe_cache()
            unsubscribe_cache = None

    _register_before_destroy_chained(_cleanup)

    return QueryResult(
        data=data_sig,
        error=error_sig,
        state=state_sig,
        is_fetching=is_fetching_sig,
        is_stale=is_stale_sig,
        from_cache=from_cache_sig,
        refetch_fn=_refetch,
    )


class MutationResult[P, R]:
    """Reactive mutation handle returned by :func:`use_mutation`.

    Args:
        data: Reactive signal holding the latest mutation response or ``None``.
        error: Reactive signal holding the latest exception or ``None``.
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        mutate_fn: Async callable executing the mutation.

    Attributes:
        data: Reactive signal holding the latest mutation response or ``None``.
        error: Reactive signal holding the latest exception or ``None``.
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        is_pending: Computed boolean signal, ``True`` while executing.

    """

    def __init__(
        self,
        *,
        data: Signal[R | None],
        error: Signal[Exception | None],
        state: Signal[AsyncState],
        mutate_fn: Callable[[P], Awaitable[R]],
    ) -> None:
        self.data = data
        self.error = error
        self.state = state
        self.is_pending: Computed[bool] = Computed(lambda: self.state.value == AsyncState.LOADING)
        self._mutate_fn = mutate_fn

    async def mutate(self, params: P) -> R:
        """Execute the mutation with ``params`` and invalidate declared cache targets.

        Args:
            params: Dataclass parameter instance matching ``contract.params_type``.

        Returns:
            The decoded mutation result.

        """
        return await self._mutate_fn(params)

    def reset(self) -> None:
        """Reset mutation ``data``, ``error``, and ``state`` back to ``PENDING``."""
        self.data.value = None
        self.error.value = None
        self.state.value = AsyncState.PENDING


def use_mutation[P, R](
    contract: MutationContract[P, R],
    *,
    source: str = "default",
    invalidates_tags: Sequence[str] = (),
    on_success: Callable[[R], None] | None = None,
    on_error: Callable[[Exception], None] | None = None,
) -> MutationResult[P, R]:
    """Create a reactive mutation handle with automatic post-success cache invalidation.

    Args:
        contract: Mutation contract declaration.
        source: Logical :class:`~webcompy.data.DataSource` name. Defaults to
            ``"default"``.
        invalidates_tags: Additional cache tags to invalidate on success beyond
            ``contract.invalidates_tags``.
        on_success: Optional callback invoked with the resolved result.
            Exceptions raised by the callback are isolated: a
            ``RuntimeWarning`` is emitted and the successful result is still
            returned without changing the ``SUCCESS`` state.
        on_error: Optional callback invoked when the mutation raises.
            Exceptions raised by the callback are isolated: a
            ``RuntimeWarning`` is emitted and the original mutation
            exception is re-raised to the caller.

    Returns:
        A reactive :class:`MutationResult` handle.

    """
    cache = get_query_cache()
    ds = inject_data_source(source)
    data_sig: Signal[R | None] = Signal(None)
    error_sig: Signal[Exception | None] = Signal(None)
    state_sig: Signal[AsyncState] = Signal(AsyncState.PENDING)
    extra_tags = _normalize_tags(invalidates_tags)

    async def _mutate(params: P) -> R:
        state_sig.value = AsyncState.LOADING
        error_sig.value = None
        try:
            result = await ds.call_mutation(contract, params)
        except Exception as err:
            error_sig.value = err
            state_sig.value = AsyncState.ERROR
            if on_error is not None:
                try:
                    on_error(err)
                except Exception as callback_err:
                    warnings.warn(
                        f"use_mutation on_error callback raised: {callback_err!r}",
                        RuntimeWarning,
                        stacklevel=2,
                    )
            raise

        data_sig.value = result
        state_sig.value = AsyncState.SUCCESS
        all_tags = (*contract.invalidates_tags, *extra_tags)
        if all_tags or contract.invalidates_contracts:
            cache.invalidate(tags=all_tags, contracts=contract.invalidates_contracts)
        if on_success is not None:
            try:
                on_success(result)
            except Exception as callback_err:
                warnings.warn(
                    f"use_mutation on_success callback raised: {callback_err!r}",
                    RuntimeWarning,
                    stacklevel=2,
                )
        return result

    return MutationResult(
        data=data_sig,
        error=error_sig,
        state=state_sig,
        mutate_fn=_mutate,
    )


class StreamingQueryResult[Chunk]:
    """Reactive streaming query handle returned by :func:`use_streaming_query`.

    Args:
        chunks: :class:`~webcompy.signal.ReactiveList` accumulating received chunks.
        latest: Reactive signal holding the most recently received chunk.
        error: Reactive signal holding any stream error.
        state: Reactive :class:`~webcompy.rpc.RpcStreamState` signal.
        close_fn: Callback closing the active stream.
        restart_fn: Callback restarting the stream with current parameters.

    Attributes:
        chunks: Reactive list of received stream chunks.
        latest: Reactive signal holding the latest chunk or ``None``.
        error: Reactive signal holding the latest stream exception or ``None``.
        state: Reactive :class:`~webcompy.rpc.RpcStreamState` signal.
        is_streaming: Computed boolean signal, ``True`` while stream is ``OPEN``.

    """

    def __init__(
        self,
        *,
        chunks: ReactiveList[Chunk],
        latest: Signal[Chunk | None],
        error: Signal[Exception | None],
        state: Signal[RpcStreamState],
        close_fn: Callable[[], None],
        restart_fn: Callable[[], None],
    ) -> None:
        self.chunks = chunks
        self.latest = latest
        self.error = error
        self.state = state
        self.is_streaming: Computed[bool] = Computed(lambda: self.state.value == RpcStreamState.OPEN)
        self._close_fn = close_fn
        self._restart_fn = restart_fn

    def close(self) -> None:
        """Close the active stream immediately."""
        self._close_fn()

    def restart(self) -> None:
        """Cancel any active stream and start a fresh stream for the current parameters."""
        self._restart_fn()


def use_streaming_query[P, Chunk](
    contract: StreamingQueryContract[P, Chunk],
    params: ParamsInput[P],
    *,
    source: str = "default",
    enabled: EnabledInput = True,
) -> StreamingQueryResult[Chunk]:
    """Bind a :class:`StreamingQueryContract` to reactive signals with lifecycle cleanup.

    Cancels any active stream when ``params`` or ``enabled`` changes or when
    the owning component unmounts.

    Args:
        contract: Streaming query contract declaration.
        params: Static parameter dataclass, reactive signal, or callable
            returning the parameter dataclass.
        source: Logical :class:`~webcompy.data.DataSource` name. Defaults to
            ``"default"``.
        enabled: Static boolean, reactive signal, or callable controlling
            whether the stream is active. Defaults to ``True``.

    Returns:
        A reactive :class:`StreamingQueryResult` handle.

    """
    ds = inject_data_source(source)
    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    chunks_list: ReactiveList[Chunk] = ReactiveList([])
    latest_sig: Signal[Chunk | None] = Signal(None)
    error_sig: Signal[Exception | None] = Signal(None)
    state_sig: Signal[RpcStreamState] = Signal(RpcStreamState.CLOSED)

    disposed = False
    generation = 0
    active_stream: RpcStream[Chunk] | None = None

    def _schedule_local(coro: Coroutine[Any, Any, Any]) -> None:
        if scheduler is not None:
            scheduler.schedule(coro, render=False)
            return
        _schedule_coro(coro, render=False)

    def _close_active() -> None:
        nonlocal active_stream, generation
        generation += 1
        stream, active_stream = active_stream, None
        if stream is not None:
            stream.close()
        if state_sig._value == RpcStreamState.OPEN:
            state_sig.value = RpcStreamState.CLOSED

    def _start() -> None:
        nonlocal generation, active_stream
        if disposed:
            return
        is_en = bool(_resolve_reactive(enabled))
        current_params = _resolve_reactive(params) if is_en else None
        _close_active()
        generation += 1
        gen = generation
        if not is_en or current_params is None:
            return

        chunks_list.clear()
        latest_sig.value = None
        error_sig.value = None
        state_sig.value = RpcStreamState.OPEN

        try:
            stream = ds.stream_query(contract, current_params)
        except Exception as err:
            error_sig.value = err
            state_sig.value = RpcStreamState.FAILED
            return
        active_stream = stream

        async def _consume() -> None:
            try:
                async for item in stream:
                    if disposed or gen != generation:
                        break
                    chunks_list.append(item)
                    latest_sig.value = item
                if not disposed and gen == generation and state_sig._value == RpcStreamState.OPEN:
                    state_sig.value = RpcStreamState.CLOSED
            except Exception as err:
                if not disposed and gen == generation:
                    error_sig.value = err
                    state_sig.value = RpcStreamState.FAILED
            finally:
                stream.close()

        _schedule_local(_consume())

    handle = effect(_start)

    def _cleanup() -> None:
        nonlocal disposed
        disposed = True
        handle.dispose()
        _close_active()

    _register_before_destroy_chained(_cleanup)

    return StreamingQueryResult(
        chunks=chunks_list,
        latest=latest_sig,
        error=error_sig,
        state=state_sig,
        close_fn=_close_active,
        restart_fn=_start,
    )


class TableSyncResult:
    """Reactive table synchronization handle returned by :func:`use_table_sync`.

    Args:
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        cursor: Reactive signal holding the latest watermark cursor or ``None``.
        error: Reactive signal holding the latest sync exception or ``None``.
        last_batches: Reactive signal holding the last applied batch count.
        sync_fn: Async callable triggering a synchronization pass.

    Attributes:
        state: Reactive :class:`~webcompy.aio.AsyncState` signal.
        cursor: Reactive signal holding the latest watermark cursor or ``None``.
        error: Reactive signal holding the latest sync exception or ``None``.
        last_batches: Reactive signal holding the last applied batch count.
        is_syncing: Computed boolean signal, ``True`` while a sync is running.

    """

    def __init__(
        self,
        *,
        state: Signal[AsyncState],
        cursor: Signal[str | None],
        error: Signal[Exception | None],
        last_batches: Signal[int],
        sync_fn: Callable[[], Awaitable[SyncRunResult | None]],
    ) -> None:
        self.state = state
        self.cursor = cursor
        self.error = error
        self.last_batches = last_batches
        self.is_syncing: Computed[bool] = Computed(lambda: self.state.value == AsyncState.LOADING)
        self._sync_fn = sync_fn

    async def sync(self) -> SyncRunResult | None:
        """Execute a synchronization pass and update reactive status signals.

        Returns:
            The :class:`~webcompy.data.SyncRunResult` produced by ``SyncEngine``,
            or ``None`` if the owning component has been destroyed.

        """
        return await self._sync_fn()


def use_table_sync(
    spec: TableSyncSpec[Any, Any, Any, Any],
    *,
    server_source: str = "server",
    local_source: str = "local",
    immediate: bool = True,
) -> TableSyncResult:
    """Bind a :class:`~webcompy.data.TableSyncSpec` to reactive component signals.

    Pulls datasets from ``server_source`` into ``local_source`` via
    :class:`~webcompy.data.SyncEngine`, flushes local durability, and
    invalidates declared cache tags. Cancels pending updates cleanly on
    component destruction. Create at most one ``use_table_sync`` handle per
    dataset per screen: serialization is per engine, so handles for the same
    dataset from separate calls are not coordinated with each other.

    Args:
        spec: :class:`~webcompy.data.TableSyncSpec` describing the dataset sync.
        server_source: Logical DI name of the server :class:`DataSource`.
            Defaults to ``"server"``.
        local_source: Logical DI name of the local :class:`DataSource`.
            Defaults to ``"local"``.
        immediate: Whether to schedule an initial sync pass during setup.
            Defaults to ``True``.

    Returns:
        A reactive :class:`TableSyncResult` handle.

    """
    from webcompy.data.sync import SyncEngine

    cache = get_query_cache()
    server_ds = inject_data_source(server_source)
    local_ds = inject_data_source(local_source)
    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    engine = SyncEngine(server_source=server_ds, local_source=local_ds, cache=cache)

    state_sig: Signal[AsyncState] = Signal(AsyncState.PENDING)
    cursor_sig: Signal[str | None] = Signal(None)
    error_sig: Signal[Exception | None] = Signal(None)
    last_batches_sig: Signal[int] = Signal(0)
    disposed = False

    active_runs = 0
    last_settled_state = AsyncState.PENDING
    last_settled_error: Exception | None = None

    async def _run_sync() -> SyncRunResult | None:
        nonlocal active_runs, last_settled_state, last_settled_error
        if disposed:
            return None
        active_runs += 1
        state_sig.value = AsyncState.LOADING
        error_sig.value = None
        try:
            res = await engine.sync(spec, is_cancelled=lambda: disposed)
        except asyncio.CancelledError:
            active_runs -= 1
            if not disposed and active_runs == 0:
                state_sig.value = last_settled_state
                error_sig.value = last_settled_error
            raise
        except Exception as err:
            active_runs -= 1
            if not disposed:
                last_settled_state = AsyncState.ERROR
                last_settled_error = err
                if active_runs == 0:
                    error_sig.value = err
                    state_sig.value = AsyncState.ERROR
            raise
        active_runs -= 1
        if disposed:
            return None
        cursor_sig.value = res.cursor
        last_batches_sig.value = res.batches_applied
        last_settled_state = AsyncState.SUCCESS
        last_settled_error = None
        if active_runs == 0:
            error_sig.value = None
            state_sig.value = AsyncState.SUCCESS
        return res

    async def _run_immediate() -> None:
        try:
            await _run_sync()
        except Exception:
            return

    def _cleanup() -> None:
        nonlocal disposed
        disposed = True

    _register_before_destroy_chained(_cleanup)

    if immediate:
        if scheduler is not None:
            scheduler.schedule(_run_immediate(), render=False)
        else:
            _schedule_coro(_run_immediate(), render=False)

    return TableSyncResult(
        state=state_sig,
        cursor=cursor_sig,
        error=error_sig,
        last_batches=last_batches_sig,
        sync_fn=_run_sync,
    )


__all__ = [
    "MutationResult",
    "QueryResult",
    "StreamingQueryResult",
    "TableSyncResult",
    "use_mutation",
    "use_query",
    "use_streaming_query",
    "use_table_sync",
]
