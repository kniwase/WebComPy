from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import (
    ArrowTableBytes,
    DataSource,
    IndexedDBCachePersistence,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
    canonical_params_key,
    get_query_cache,
    provide_cache_persistence,
    provide_data_source,
    use_mutation,
    use_query,
    use_streaming_query,
)
from webcompy.di import DIScope, provide
from webcompy.elements import raw as html
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY
from webcompy.rpc import RpcStream, RpcStreamState
from webcompy.signal import use_state
from webcompy_testing import FakeIndexedDBPort, TestRenderer


@dataclass(frozen=True)
class OrderFilter:
    status: str


@dataclass(frozen=True)
class OrderSummary:
    status: str
    count: int


@dataclass(frozen=True)
class AddOrderParams:
    status: str


@dataclass(frozen=True)
class ArrowParams:
    dataset: str


@dataclass(frozen=True)
class BinaryParams:
    blob: bytes


@dataclass(frozen=True)
class StreamChunk:
    status: str
    seq: int


LIST_ORDERS = QueryContract("orders.list", OrderFilter, OrderSummary, stale_time=60.0, tags=("orders",))
LIST_ORDERS_PERSIST = QueryContract(
    "orders.list_persist",
    OrderFilter,
    OrderSummary,
    stale_time=0.0,
    tags=("orders",),
    persist=True,
)
ARROW_QUERY = QueryContract("analytics.arrow", ArrowParams, ArrowTableBytes, stale_time=60.0, persist=True)
ADD_ORDER = MutationContract("orders.add", AddOrderParams, OrderSummary, invalidates_tags=("orders",))
STREAM_ORDERS = StreamingQueryContract("orders.stream", OrderFilter, StreamChunk, tags=("orders",))


class _CountingDataSource(DataSource):
    def __init__(self, *, name: str = "default") -> None:
        super().__init__(name=name)
        self.query_calls: list[tuple[str, Any]] = []
        self.mutation_calls: list[tuple[str, Any]] = []
        self.stream_calls: list[tuple[str, Any]] = []
        self.counts: dict[str, int] = {"open": 1, "closed": 5}
        self.arrow_payload = b"ARROW-IPC-RAW-BYTES-0123456789"
        self.active_streams: list[RpcStream[Any]] = []
        self.delay: float = 0.0
        self.keep_streams_open: bool = False

    async def call_query(self, contract: QueryContract[Any, Any], params: Any) -> Any:
        self.query_calls.append((contract.name, params))
        if self.delay > 0:
            await asyncio.sleep(self.delay)
        if contract.name == ARROW_QUERY.name:
            return ArrowTableBytes(data=self.arrow_payload, schema_hint="x:int64", row_count=3)
        return OrderSummary(status=params.status, count=self.counts.get(params.status, 0))

    async def call_mutation(self, contract: MutationContract[Any, Any], params: Any) -> Any:
        self.mutation_calls.append((contract.name, params))
        self.counts[params.status] = self.counts.get(params.status, 0) + 1
        return OrderSummary(status=params.status, count=self.counts[params.status])

    def stream_query(self, contract: StreamingQueryContract[Any, Any], params: Any) -> RpcStream[Any]:
        self.stream_calls.append((contract.name, params))
        stream: RpcStream[Any] = RpcStream()
        self.active_streams.append(stream)
        stream._deliver(StreamChunk(status=params.status, seq=1))
        if not self.keep_streams_open:
            stream._finish()
        return stream


class TestCacheAndHooks:
    def test_canonical_params_key_hashes_bytes_without_base64_bloat(self) -> None:
        large = b"\xab" * 100_000
        key = canonical_params_key(BinaryParams(blob=large))
        assert len(key) < 200
        assert key == canonical_params_key(BinaryParams(blob=large))
        assert key != canonical_params_key(BinaryParams(blob=b"\xcd" * 100_000))

    @pytest.mark.asyncio
    async def test_singleflight_deduplication_and_mutation_tag_invalidation(self) -> None:
        ds = _CountingDataSource()
        ds.delay = 0.02
        holder: dict[str, Any] = {}

        @define_component()
        def SiblingA(context: ComponentContext[None]):
            q = use_query(LIST_ORDERS, OrderFilter("open"))
            holder["a"] = q
            return html.DIV({}, "a")

        @define_component()
        def SiblingB(context: ComponentContext[None]):
            q = use_query(LIST_ORDERS, OrderFilter("open"))
            m = use_mutation(ADD_ORDER)
            holder["b"] = q
            holder["mut"] = m
            return html.DIV({}, "b")

        @define_component()
        def RootView(context: ComponentContext[None]):
            provide_data_source(ds)
            return html.DIV({}, SiblingA(None), SiblingB(None))

        with TestRenderer.render(RootView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert len(ds.query_calls) == 1
            assert holder["a"].data.value == OrderSummary(status="open", count=1)
            assert holder["b"].data.value == OrderSummary(status="open", count=1)

            with r._scope:
                await holder["mut"].mutate(AddOrderParams(status="open"))
            await scheduler.await_pending()
            assert len(ds.query_calls) == 2
            assert holder["a"].data.value == OrderSummary(status="open", count=2)
            assert holder["b"].data.value == OrderSummary(status="open", count=2)

    @pytest.mark.asyncio
    async def test_l2_indexeddb_persistence_hydrates_typed_and_binary_and_survives_quota_error(self) -> None:
        idb = FakeIndexedDBPort()
        ds1 = _CountingDataSource()
        persistence = IndexedDBCachePersistence(prefix="test-cache:", max_entries=8)

        parent1 = DIScope({INDEXED_DB_PORT_KEY: idb})
        with parent1:
            provide_data_source(ds1)
            provide_cache_persistence(persistence)
            cache1 = get_query_cache()
            arrow_res = await cache1.fetch_query(ARROW_QUERY, ArrowParams("sales"))
            assert isinstance(arrow_res, ArrowTableBytes)
            assert arrow_res.data == ds1.arrow_payload

            order_res = await cache1.fetch_query(LIST_ORDERS_PERSIST, OrderFilter("open"))
            assert order_res == OrderSummary(status="open", count=1)

        stored_values = list(idb.store.values())
        assert any(ds1.arrow_payload in blob for blob in stored_values)

        ds2 = _CountingDataSource()
        ds2.counts["open"] = 99
        holder: dict[str, Any] = {}

        @define_component()
        def ReloadedView(context: ComponentContext[None]):
            provide_data_source(ds2)
            provide_cache_persistence(persistence)
            q_arrow = use_query(ARROW_QUERY, ArrowParams("sales"))
            q_order = use_query(LIST_ORDERS_PERSIST, OrderFilter("open"))
            holder["arrow"] = q_arrow
            holder["order"] = q_order
            return html.DIV({}, "reloaded")

        with TestRenderer.render(ReloadedView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r2:
            scheduler = r2._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert isinstance(holder["arrow"].data.value, ArrowTableBytes)
            assert holder["arrow"].data.value.data == ds1.arrow_payload
            assert holder["arrow"].from_cache.value is True
            assert len([c for c in ds2.query_calls if c[0] == ARROW_QUERY.name]) == 0
            assert holder["order"].data.value == OrderSummary(status="open", count=99)

        tiny_idb = FakeIndexedDBPort(quota_bytes=16)
        scope_quota = DIScope({INDEXED_DB_PORT_KEY: tiny_idb})
        with scope_quota, pytest.warns(RuntimeWarning, match="quota exceeded"):
            provide_data_source(ds1)
            provide_cache_persistence(IndexedDBCachePersistence(prefix="tiny:"))
            res = await get_query_cache().fetch_query(ARROW_QUERY, ArrowParams("sales"))
            assert isinstance(res, ArrowTableBytes)

    @pytest.mark.asyncio
    async def test_reactive_signal_params_stream_cancellation_and_unmount_cleanup(self) -> None:
        ds = _CountingDataSource()
        holder: dict[str, Any] = {}

        @define_component()
        def ReactiveView(context: ComponentContext[None]):
            provide_data_source(ds)
            status_sig = use_state(lambda: OrderFilter("open"))
            q = use_query(LIST_ORDERS, status_sig, keep_previous_data=True)
            s = use_streaming_query(STREAM_ORDERS, status_sig)
            holder["sig"] = status_sig
            holder["q"] = q
            holder["s"] = s
            return html.DIV({}, "reactive")

        with TestRenderer.render(ReactiveView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            assert holder["q"].data.value == OrderSummary(status="open", count=1)
            assert holder["q"].state.value == AsyncState.SUCCESS
            assert len(ds.active_streams) == 1
            assert holder["s"].latest.value == StreamChunk(status="open", seq=1)

            ds.keep_streams_open = True
            holder["sig"].value = OrderFilter("closed")
            assert holder["q"].data.value == OrderSummary(status="open", count=1)
            open_stream_1 = ds.active_streams[1]
            assert open_stream_1.state.value == RpcStreamState.OPEN

            holder["sig"].value = OrderFilter("pending")
            assert open_stream_1.state.value == RpcStreamState.CLOSED
            open_stream_2 = ds.active_streams[2]
            assert open_stream_2.state.value == RpcStreamState.OPEN

            r._instance._remove_element()
            assert open_stream_2.state.value == RpcStreamState.CLOSED
            await scheduler.await_pending()
            with r._scope:
                c = get_query_cache()
                assert all(len(subs) == 0 for subs in c._subscribers.values())
                assert all(len(subs) == 0 for subs in c._update_subscribers.values())

    @pytest.mark.asyncio
    async def test_child_provide_data_source_shadows_without_leaking_to_sibling_and_cache_is_shared(self) -> None:
        root_ds = _CountingDataSource(name="default")
        root_ds.counts["open"] = 10
        child_ds = _CountingDataSource(name="default")
        child_ds.counts["open"] = 77
        seen: dict[str, Any] = {}

        @define_component()
        def ShadowChild(context: ComponentContext[None]):
            provide_data_source(child_ds, name="default")
            q = use_query(LIST_ORDERS, OrderFilter("open"))
            seen["child_q"] = q
            seen["child_cache"] = get_query_cache()
            return html.DIV({}, "child")

        @define_component()
        def PlainSibling(context: ComponentContext[None]):
            q = use_query(LIST_ORDERS, OrderFilter("closed"))
            seen["sibling_q"] = q
            seen["sibling_cache"] = get_query_cache()
            return html.DIV({}, "sibling")

        @define_component()
        def ShadowRoot(context: ComponentContext[None]):
            provide_data_source(root_ds, name="default")
            return html.DIV({}, ShadowChild(None), PlainSibling(None))

        with TestRenderer.render(ShadowRoot) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert seen["child_q"].data.value == OrderSummary(status="open", count=77)
            assert seen["sibling_q"].data.value == OrderSummary(status="closed", count=5)
            assert seen["child_cache"] is seen["sibling_cache"]
            assert len(root_ds.query_calls) == 1
            assert len(child_ds.query_calls) == 1

    @pytest.mark.asyncio
    async def test_stale_l2_entry_with_positive_stale_time_revalidates_in_background(self) -> None:
        import time

        idb = FakeIndexedDBPort()
        persistence = IndexedDBCachePersistence(prefix="stale-l2:")
        stale_contract = QueryContract(
            "orders.stale_l2",
            OrderFilter,
            OrderSummary,
            stale_time=30.0,
            tags=("orders",),
            persist=True,
        )

        seed_scope = DIScope({INDEXED_DB_PORT_KEY: idb})
        with seed_scope:
            k = get_query_cache().make_key(stale_contract, OrderFilter("open"))
            old_ms = int((time.time() - 120.0) * 1000)
            await persistence.save(k, OrderSummary(status="open", count=1), tags=("orders",), updated_at_ms=old_ms)

        fresh_ds = _CountingDataSource()
        fresh_ds.counts["open"] = 42
        holder: dict[str, Any] = {}

        @define_component()
        def StaleL2View(context: ComponentContext[None]):
            provide_data_source(fresh_ds)
            provide_cache_persistence(persistence)
            holder["q"] = use_query(stale_contract, OrderFilter("open"))
            return html.DIV({}, "l2")

        with TestRenderer.render(StaleL2View, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert len(fresh_ds.query_calls) == 1
            assert holder["q"].data.value == OrderSummary(status="open", count=42)
            assert holder["q"].from_cache.value is False

    @pytest.mark.asyncio
    async def test_corrupt_l2_timestamp_and_forced_refetch_after_invalidation(self) -> None:
        from webcompy.rpc._binary_codec import encode_wcpb

        idb = FakeIndexedDBPort()
        persistence = IndexedDBCachePersistence(prefix="corrupt-ts:")
        scope = DIScope({INDEXED_DB_PORT_KEY: idb})

        with scope:
            key = get_query_cache().make_key(LIST_ORDERS, OrderFilter("open"))
            await idb.put(
                persistence.storage_key(key),
                encode_wcpb({"data": {"status": "open", "count": 9}, "updated_at_ms": "not-an-int"}),
            )
            loaded = await persistence.load(key, OrderSummary)
            assert loaded == (OrderSummary(status="open", count=9), 0)

        # Verify concurrent forced refetches after invalidation singleflight properly and do not join old epoch
        gate = asyncio.Event()
        call_counter = [0]

        class _SlowRaceSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                call_counter[0] += 1
                num = call_counter[0]
                if num == 1:
                    await gate.wait()
                return OrderSummary(status=params.status, count=num * 10)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        from webcompy.data import ClientQueryCache

        race_ds = _SlowRaceSource(name="default")
        cache = ClientQueryCache()
        with scope:
            provide_data_source(race_ds)
            t1 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await asyncio.sleep(0)
            cache.invalidate(tags=("orders",))
            t2 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open"), force=True))
            t3 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open"), force=True))
            await asyncio.sleep(0)
            gate.set()
            r1, r2, r3 = await asyncio.gather(t1, t2, t3)
            assert call_counter[0] == 2
            assert r1 == OrderSummary(status="open", count=10)
            assert r2 == OrderSummary(status="open", count=20)
            assert r3 == r2
            assert cache.get_query_data(LIST_ORDERS, OrderFilter("open")) == OrderSummary(status="open", count=20)

    @pytest.mark.asyncio
    async def test_ssr_generic_list_transfer_and_sync_stream_error_handling(self) -> None:
        from webcompy.data import StreamingQueryContract
        from webcompy.data.testing import FakeQueryClient
        from webcompy.rpc import RpcStreamState

        list_contract = QueryContract("orders.list_items", OrderFilter, list, tags=("orders",))
        stream_contract = StreamingQueryContract("orders.stream_err", OrderFilter, OrderSummary)
        fake = FakeQueryClient()
        fake.on_query(list_contract, lambda p: [OrderSummary(status=p.status, count=3)])

        holder: dict[str, Any] = {}

        class _SyncStreamFailSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                return None

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise RuntimeError("sync stream boom")

        @define_component()
        def GenericAndStreamView(context: ComponentContext[None]):
            provide_data_source(fake, name="default")
            provide_data_source(_SyncStreamFailSource(name="worker"), name="worker")
            holder["q"] = use_query(list_contract, OrderFilter("open"))
            holder["s"] = use_streaming_query(stream_contract, OrderFilter("open"), source="worker")
            return html.DIV({}, "view")

        with TestRenderer.render(GenericAndStreamView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert holder["q"].data.value == [OrderSummary(status="open", count=3)]
            assert holder["s"].state.value == RpcStreamState.FAILED
            assert isinstance(holder["s"].error.value, RuntimeError)

    @pytest.mark.asyncio
    async def test_singleflight_cancelling_joiners_does_not_cancel_creator(self) -> None:
        from webcompy.data import ClientQueryCache

        gate = asyncio.Event()
        calls = [0]

        class _SlowSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                calls[0] += 1
                await gate.wait()
                return OrderSummary(status=params.status, count=calls[0] * 100)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        scope = DIScope()
        cache = ClientQueryCache()
        with scope:
            provide_data_source(_SlowSource(name="default"))
            creator = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await asyncio.sleep(0)
            joiner1 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            joiner2 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await asyncio.sleep(0)

            joiner1.cancel()
            joiner2.cancel()
            with pytest.raises(asyncio.CancelledError):
                await joiner1
            with pytest.raises(asyncio.CancelledError):
                await joiner2

            gate.set()
            result = await creator
            assert result == OrderSummary(status="open", count=100)
            assert calls[0] == 1
            assert cache.get_query_data(LIST_ORDERS, OrderFilter("open")) == OrderSummary(status="open", count=100)

        # Creator cancels first, then joiner1 cancels; joiner2 must still receive the result
        gate2 = asyncio.Event()
        calls2 = [0]

        class _SlowSource2(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                calls2[0] += 1
                await gate2.wait()
                return OrderSummary(status=params.status, count=calls2[0] * 50)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        cache2 = ClientQueryCache()
        with DIScope():
            provide_data_source(_SlowSource2(name="default"))
            c_task = asyncio.create_task(cache2.fetch_query(LIST_ORDERS, OrderFilter("closed")))
            await asyncio.sleep(0)
            j1_task = asyncio.create_task(cache2.fetch_query(LIST_ORDERS, OrderFilter("closed")))
            j2_task = asyncio.create_task(cache2.fetch_query(LIST_ORDERS, OrderFilter("closed")))
            await asyncio.sleep(0)

            c_task.cancel()
            j1_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await c_task
            with pytest.raises(asyncio.CancelledError):
                await j1_task

            gate2.set()
            assert (await j2_task) == OrderSummary(status="closed", count=50)
            assert calls2[0] == 1

    @pytest.mark.asyncio
    async def test_l2_persistence_fail_open_on_non_quota_get_and_put_errors(self) -> None:
        from webcompy.aio import AsyncState
        from webcompy.data.testing import FakeQueryClient

        class _BrokenIndexedDBPort(FakeIndexedDBPort):
            async def get(self, key: str) -> bytes | None:
                raise RuntimeError("IndexedDB unavailable on get")

            async def put(self, key: str, data: bytes) -> None:  # ty: ignore[incompatible-method-override]
                raise RuntimeError("IndexedDB unavailable on put")

        broken_idb = _BrokenIndexedDBPort()
        persistence = IndexedDBCachePersistence(prefix="broken:")
        persisted_orders = QueryContract("orders.fail_open", OrderFilter, OrderSummary, persist=True)
        fake = FakeQueryClient()
        fake.on_query(persisted_orders, lambda p: OrderSummary(status=p.status, count=42))

        holder: dict[str, Any] = {}

        @define_component()
        def FailOpenView(context: ComponentContext[None]):
            provide_data_source(fake)
            provide_cache_persistence(persistence)
            holder["q"] = use_query(persisted_orders, OrderFilter("open"))
            return html.DIV({}, "fail-open")

        with (
            pytest.warns(RuntimeWarning, match="IndexedDBCachePersistence") as recorded,
            TestRenderer.render(FailOpenView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: broken_idb})) as r,
        ):
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert holder["q"].state.value == AsyncState.SUCCESS
            assert holder["q"].data.value == OrderSummary(status="open", count=42)
            assert holder["q"].error.value is None
        messages = [str(w.message) for w in recorded]
        assert any("load failed" in m for m in messages)
        assert any("save failed" in m for m in messages)

    @pytest.mark.asyncio
    async def test_l2_persistence_save_never_evicts_just_saved_entry(self) -> None:
        idb = FakeIndexedDBPort()
        persistence = IndexedDBCachePersistence(prefix="evict-self:", max_entries=2)
        scope = DIScope({INDEXED_DB_PORT_KEY: idb})

        with scope:
            cache = get_query_cache()
            k1 = cache.make_key(LIST_ORDERS, OrderFilter("a"))
            k2 = cache.make_key(LIST_ORDERS, OrderFilter("b"))
            k3 = cache.make_key(LIST_ORDERS, OrderFilter("c"))

            assert await persistence.save(k1, OrderSummary(status="a", count=1), updated_at_ms=1000) is True
            assert await persistence.save(k2, OrderSummary(status="b", count=2), updated_at_ms=1000) is True
            # Default updated_at_ms=0 must not be treated as oldest and evicted immediately
            assert await persistence.save(k3, OrderSummary(status="c", count=3)) is True

            loaded_k3 = await persistence.load(k3, OrderSummary)
            assert loaded_k3 is not None
            assert loaded_k3[0] == OrderSummary(status="c", count=3)
            assert loaded_k3[1] > 0
            assert len(await idb.keys("evict-self:")) == 2

            # Equal timestamp tie must also retain the just-saved entry
            k4 = cache.make_key(LIST_ORDERS, OrderFilter("d"))
            assert await persistence.save(k4, OrderSummary(status="d", count=4), updated_at_ms=1000) is True
            loaded_k4 = await persistence.load(k4, OrderSummary)
            assert loaded_k4 == (OrderSummary(status="d", count=4), 1000)
            assert len(await idb.keys("evict-self:")) == 2

    @pytest.mark.asyncio
    async def test_superseded_waiter_cancellation_propagates_without_extra_fetch(self) -> None:
        from webcompy.data import ClientQueryCache

        gate = asyncio.Event()
        calls = [0]

        class _GatedSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                calls[0] += 1
                await gate.wait()
                return OrderSummary(status=params.status, count=calls[0] * 10)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        cache = ClientQueryCache()
        with DIScope():
            provide_data_source(_GatedSource(name="default"))
            t1 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await asyncio.sleep(0)
            cache.invalidate(tags=("orders",))
            t2 = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open"), force=True))
            await asyncio.sleep(0)

            t2.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t2

            gate.set()
            r1 = await t1
            assert r1 == OrderSummary(status="open", count=10)
            assert calls[0] == 1

    @pytest.mark.asyncio
    async def test_set_query_data_notifies_mounted_hooks_and_blocks_stale_inflight_overwrite(self) -> None:
        ds = _CountingDataSource()
        seen: dict[str, Any] = {}

        @define_component()
        def SiblingA(context: ComponentContext[None]):
            seen["a"] = use_query(LIST_ORDERS, OrderFilter("open"))
            return html.DIV({}, "a")

        @define_component()
        def SiblingB(context: ComponentContext[None]):
            seen["b"] = use_query(LIST_ORDERS, OrderFilter("open"))
            return html.DIV({}, "b")

        @define_component()
        def PairRoot(context: ComponentContext[None]):
            provide_data_source(ds)
            return html.DIV({}, SiblingA(None), SiblingB(None))

        with TestRenderer.render(PairRoot) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert seen["a"].data.value == OrderSummary(status="open", count=1)
            assert seen["b"].data.value == OrderSummary(status="open", count=1)
            assert len(ds.query_calls) == 1

            with r._scope:
                get_query_cache().set_query_data(
                    LIST_ORDERS,
                    OrderFilter("open"),
                    OrderSummary(status="open", count=999),
                )
            assert seen["a"].data.value == OrderSummary(status="open", count=999)
            assert seen["b"].data.value == OrderSummary(status="open", count=999)
            assert seen["a"].state.value == AsyncState.SUCCESS
            assert seen["a"].is_stale.value is False
            assert len(ds.query_calls) == 1

        started = asyncio.Event()
        gate = asyncio.Event()
        slow_calls = [0]

        class _SlowOverwriteSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                slow_calls[0] += 1
                started.set()
                await gate.wait()
                return OrderSummary(status=params.status, count=111)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        holder: dict[str, Any] = {}

        @define_component()
        def InFlightView(context: ComponentContext[None]):
            provide_data_source(_SlowOverwriteSource())
            enabled_sig = use_state(lambda: False)
            holder["enabled"] = enabled_sig
            holder["q"] = use_query(LIST_ORDERS, OrderFilter("open"), enabled=enabled_sig)
            return html.DIV({}, "inflight")

        with TestRenderer.render(InFlightView) as r2:
            scheduler2 = r2._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            holder["enabled"].value = True
            drain_task = asyncio.create_task(scheduler2.await_pending())
            await started.wait()
            assert holder["q"].is_fetching.value is True

            with r2._scope:
                cache2 = get_query_cache()
                cache2.set_query_data(
                    LIST_ORDERS,
                    OrderFilter("open"),
                    OrderSummary(status="open", count=777),
                )
            assert holder["q"].data.value == OrderSummary(status="open", count=777)
            assert holder["q"].is_fetching.value is False

            gate.set()
            await drain_task
            assert slow_calls[0] == 1
            assert holder["q"].data.value == OrderSummary(status="open", count=777)
            assert cache2.get_query_data(LIST_ORDERS, OrderFilter("open")) == OrderSummary(status="open", count=777)

    @pytest.mark.asyncio
    async def test_direct_fetch_query_hydrates_from_l2_and_revalidates_stale(self) -> None:
        import time

        idb = FakeIndexedDBPort()
        persistence = IndexedDBCachePersistence(prefix="direct-l2:")
        fresh_contract = QueryContract(
            "orders.direct_fresh",
            OrderFilter,
            OrderSummary,
            stale_time=60.0,
            persist=True,
        )
        stale_contract = QueryContract(
            "orders.direct_stale",
            OrderFilter,
            OrderSummary,
            stale_time=30.0,
            persist=True,
        )

        with DIScope({INDEXED_DB_PORT_KEY: idb}):
            c = get_query_cache()
            now_ms = int(time.time() * 1000)
            old_ms = int((time.time() - 120.0) * 1000)
            await persistence.save(
                c.make_key(fresh_contract, OrderFilter("open")),
                OrderSummary(status="open", count=55),
                updated_at_ms=now_ms,
            )
            await persistence.save(
                c.make_key(stale_contract, OrderFilter("open")),
                OrderSummary(status="open", count=5),
                updated_at_ms=old_ms,
            )

        ds = _CountingDataSource()
        ds.counts["open"] = 88
        with DIScope({INDEXED_DB_PORT_KEY: idb}):
            provide_data_source(ds)
            provide_cache_persistence(persistence)
            fresh_cache = get_query_cache()

            res_fresh = await fresh_cache.fetch_query(fresh_contract, OrderFilter("open"))
            assert res_fresh == OrderSummary(status="open", count=55)
            assert len(ds.query_calls) == 0

            res_stale = await fresh_cache.fetch_query(stale_contract, OrderFilter("open"))
            assert res_stale == OrderSummary(status="open", count=88)
            assert len(ds.query_calls) == 1
            assert fresh_cache.get_query_data(stale_contract, OrderFilter("open")) == OrderSummary(
                status="open", count=88
            )

    def test_subscribe_tag_cleanup_is_per_listener_and_clear_is_storage_only(self) -> None:
        from webcompy.data import ClientQueryCache

        cache = ClientQueryCache()
        key = cache.make_key(LIST_ORDERS, OrderFilter("open"))
        a_calls: list[int] = []
        b_calls: list[int] = []
        unsub_a = cache.subscribe(key, lambda: a_calls.append(1), tags=("orders", "alpha"))
        unsub_b = cache.subscribe(key, lambda: b_calls.append(1), tags=("beta",))
        assert "alpha" in cache._subscriber_tag_index
        assert "orders" in cache._subscriber_tag_index
        assert "beta" in cache._subscriber_tag_index

        unsub_a()
        assert "alpha" not in cache._subscriber_tag_index
        assert "orders" not in cache._subscriber_tag_index
        assert "beta" in cache._subscriber_tag_index
        assert cache.invalidate(tags=("alpha",)) == 0
        assert cache.invalidate(tags=("beta",)) == 1
        assert b_calls == [1]

        cache.set_query_data(LIST_ORDERS, OrderFilter("open"), OrderSummary(status="open", count=9))
        a_calls.clear()
        b_calls.clear()
        cache.clear()
        assert cache.get_query_data(LIST_ORDERS, OrderFilter("open")) is None
        assert a_calls == []
        assert b_calls == []
        assert cache.invalidate(tags=("beta",)) == 1
        assert b_calls == [1]
        unsub_b()

    @pytest.mark.asyncio
    async def test_streaming_query_close_invalidates_buffered_consume_loop(self) -> None:
        class _ManualScheduler:
            def __init__(self) -> None:
                self.coros: list[Any] = []

            def schedule(self, coro: Any, *, render: bool = False) -> Any:
                self.coros.append(coro)
                return None

        class _BufferedNoopCloseStream:
            def __init__(self) -> None:
                self.items = [StreamChunk(status="open", seq=1)]
                self.closed = False

            def __aiter__(self) -> Any:
                return self

            async def __anext__(self) -> StreamChunk:
                if self.items:
                    return self.items.pop(0)
                raise StopAsyncIteration

            def close(self) -> None:
                self.closed = True

        class _BufferedStreamSource(DataSource):
            def __init__(self) -> None:
                super().__init__()
                self.stream = _BufferedNoopCloseStream()

            async def call_query(self, contract: Any, params: Any) -> Any:
                return None

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                return self.stream

        scheduler = _ManualScheduler()
        source = _BufferedStreamSource()
        holder: dict[str, Any] = {}

        @define_component()
        def CloseView(_ctx: Any):
            provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
            provide_data_source(source)
            holder["result"] = use_streaming_query(STREAM_ORDERS, OrderFilter("open"))
            return html.DIV({}, "close")

        with TestRenderer.render(CloseView):
            result = holder["result"]
            assert len(scheduler.coros) == 1
            result.close()
            assert source.stream.closed is True
            await asyncio.gather(*scheduler.coros)
            assert list(result.chunks) == []
            assert result.state.value == RpcStreamState.CLOSED

    @pytest.mark.asyncio
    async def test_same_name_shadowing_shares_logical_cache_entry(self) -> None:
        root_ds = _CountingDataSource(name="default")
        root_ds.counts["open"] = 10
        child_ds = _CountingDataSource(name="default")
        child_ds.counts["open"] = 77
        seen: dict[str, Any] = {}

        @define_component()
        def ShadowShareChild(context: ComponentContext[None]):
            provide_data_source(child_ds, name="default")
            seen["child_q"] = use_query(LIST_ORDERS, OrderFilter("open"))
            return html.DIV({}, "child")

        @define_component()
        def PlainShareSibling(context: ComponentContext[None]):
            seen["sibling_q"] = use_query(LIST_ORDERS, OrderFilter("open"))
            return html.DIV({}, "sibling")

        @define_component()
        def ShareRootView(context: ComponentContext[None]):
            provide_data_source(root_ds, name="default")
            return html.DIV({}, ShadowShareChild(None), PlainShareSibling(None))

        with TestRenderer.render(ShareRootView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert len(root_ds.query_calls) + len(child_ds.query_calls) == 1
            assert seen["child_q"].data.value == seen["sibling_q"].data.value
            with r._scope:
                assert get_query_cache().get_query_data(LIST_ORDERS, OrderFilter("open")) == (
                    seen["child_q"].data.value
                )

    @pytest.mark.asyncio
    async def test_use_query_clears_error_and_stale_when_params_change_to_gated_query(self) -> None:
        gate = asyncio.Event()
        state = {"fail_open": False}

        class _FlakyGatedSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                if params.status == "slow":
                    await gate.wait()
                    return OrderSummary(status="slow", count=42)
                if params.status == "open" and state["fail_open"]:
                    raise RuntimeError("boom")
                return OrderSummary(status=params.status, count=1)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        ds = _FlakyGatedSource()
        holder: dict[str, Any] = {}

        @define_component()
        def FlakyView(context: ComponentContext[None]):
            provide_data_source(ds)
            status_sig = use_state(lambda: OrderFilter("open"))
            holder["sig"] = status_sig
            holder["q"] = use_query(LIST_ORDERS, status_sig)
            return html.DIV({}, "flaky")

        with TestRenderer.render(FlakyView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            q = holder["q"]
            assert q.data.value == OrderSummary(status="open", count=1)
            assert q.state.value == AsyncState.SUCCESS

            state["fail_open"] = True
            with r._scope:
                get_query_cache().invalidate(tags=("orders",))
            await scheduler.await_pending()
            assert isinstance(q.error.value, RuntimeError)
            assert q.data.value == OrderSummary(status="open", count=1)
            assert q.is_stale.value is True

            holder["sig"].value = OrderFilter("slow")
            assert q.data.value is None
            assert q.error.value is None
            assert q.is_stale.value is False
            assert q.from_cache.value is False

            gate.set()
            await scheduler.await_pending()
            assert q.data.value == OrderSummary(status="slow", count=42)
            assert q.error.value is None
            assert q.state.value == AsyncState.SUCCESS

    @pytest.mark.asyncio
    async def test_mutation_callback_exceptions_are_isolated(self) -> None:
        class _CallbackSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                return None

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                if params.status == "bad":
                    raise RuntimeError("mutation boom")
                return OrderSummary(status=params.status, count=3)

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        def _bad_success(_result: Any) -> None:
            raise ValueError("success callback boom")

        def _bad_error(_err: Exception) -> None:
            raise KeyError("error callback boom")

        holder: dict[str, Any] = {}

        @define_component()
        def CallbackView(context: ComponentContext[None]):
            provide_data_source(_CallbackSource())
            holder["ok"] = use_mutation(ADD_ORDER, on_success=_bad_success)
            holder["err"] = use_mutation(ADD_ORDER, on_error=_bad_error)
            return html.DIV({}, "callbacks")

        with TestRenderer.render(CallbackView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            with r._scope, pytest.warns(RuntimeWarning, match="on_success callback"):
                result = await holder["ok"].mutate(AddOrderParams(status="open"))
            assert result == OrderSummary(status="open", count=3)
            assert holder["ok"].state.value == AsyncState.SUCCESS
            assert holder["ok"].data.value == result
            assert holder["ok"].error.value is None

            with (
                r._scope,
                pytest.warns(RuntimeWarning, match="on_error callback"),
                pytest.raises(RuntimeError, match="mutation boom"),
            ):
                await holder["err"].mutate(AddOrderParams(status="bad"))
            assert holder["err"].state.value == AsyncState.ERROR
            assert isinstance(holder["err"].error.value, RuntimeError)
            assert "mutation boom" in str(holder["err"].error.value)

    @pytest.mark.asyncio
    async def test_use_query_ssr_transfer_restores_without_second_transport_call(self) -> None:
        from webcompy.di._keys import HYDRATION_SIGNAL_DATA_KEY
        from webcompy.hydration._collect import collect_transfer_data
        from webcompy.hydration._payload import deserialize_payload, serialize_payload

        scenarios: list[tuple[Any, Any, Any]] = [
            (LIST_ORDERS, OrderFilter("open"), OrderSummary(status="open", count=1)),
            (
                ARROW_QUERY,
                ArrowParams("sales"),
                ArrowTableBytes(data=b"ARROW-IPC-RAW-BYTES-0123456789", schema_hint="x:int64", row_count=3),
            ),
        ]
        for contract, params, expected in scenarios:
            ssr_ds = _CountingDataSource()
            ssr_holder: dict[str, Any] = {}

            def _make_ssr_view(ds: Any, holder: dict[str, Any], contract: Any = contract, params: Any = params):
                @define_component()
                def SsrQueryView(context: ComponentContext[None]):
                    provide_data_source(ds)
                    holder["q"] = use_query(contract, params)
                    return html.DIV({}, "ssr")

                return SsrQueryView

            ssr_view = _make_ssr_view(ssr_ds, ssr_holder)
            with TestRenderer.render(ssr_view) as r:
                scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
                await scheduler.await_pending()
                assert ssr_holder["q"].data.value == expected
                assert len(ssr_ds.query_calls) == 1
                with r._scope:
                    payload = collect_transfer_data(cast("Any", r._instance))
            restored = deserialize_payload(serialize_payload(payload))
            assert restored is not None
            assert any(
                any(key.startswith("__wcp_data_q__") for key in signals) for signals in restored.signals.values()
            )

            client_ds = _CountingDataSource()
            client_holder: dict[str, Any] = {}
            client_view = _make_ssr_view(client_ds, client_holder)
            with TestRenderer.render(
                client_view,
                parent_scope=DIScope({HYDRATION_SIGNAL_DATA_KEY: restored.signals}),
            ) as r2:
                scheduler2 = r2._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
                await scheduler2.await_pending()
                assert client_ds.query_calls == []
                assert client_holder["q"].data.value == expected
                assert client_holder["q"].state.value == AsyncState.SUCCESS

    def test_cache_subscriber_exceptions_are_isolated(self) -> None:
        import warnings as warnings_mod

        from webcompy.data import ClientQueryCache

        cache = ClientQueryCache()
        key = cache.make_key(LIST_ORDERS, OrderFilter("open"))
        calls: list[str] = []

        def _bad() -> None:
            raise ValueError("listener boom")

        def _good() -> None:
            calls.append("good")

        def _bad_update() -> None:
            raise KeyError("update boom")

        def _good_update() -> None:
            calls.append("good-update")

        cache.subscribe(key, _bad)
        cache.subscribe(key, _good)
        cache.subscribe(key, lambda: None, on_update=_bad_update)
        cache.subscribe(key, lambda: None, on_update=_good_update)

        with warnings_mod.catch_warnings(record=True) as caught:
            warnings_mod.simplefilter("always")
            cache.set_query_data(LIST_ORDERS, OrderFilter("open"), OrderSummary(status="open", count=5))
        assert "good-update" in calls
        assert any("cache update subscriber raised" in str(w.message) for w in caught)

        calls.clear()
        with warnings_mod.catch_warnings(record=True) as caught:
            warnings_mod.simplefilter("always")
            invalidated = cache.invalidate(tags=("orders",))
        assert invalidated == 1
        assert "good" in calls
        assert any("cache subscriber raised" in str(w.message) for w in caught)
        assert cache.get_query_data(LIST_ORDERS, OrderFilter("open")) == OrderSummary(status="open", count=5)

    @pytest.mark.asyncio
    async def test_cache_joiner_cancellation_retrieves_shared_task_exception(self) -> None:
        import gc

        from webcompy.data import ClientQueryCache

        loop_handler_contexts: list[dict[str, Any]] = []
        asyncio.get_running_loop().set_exception_handler(lambda _loop, ctx: loop_handler_contexts.append(ctx))
        gate = asyncio.Event()
        started = asyncio.Event()

        class _CancelConvertingSource(DataSource):
            async def call_query(self, contract: Any, params: Any) -> Any:
                started.set()
                try:
                    await gate.wait()
                except asyncio.CancelledError:
                    raise RuntimeError("late boom") from None
                return OrderSummary(status=params.status, count=1)

            async def call_mutation(self, contract: Any, params: Any) -> Any:
                return None

            def stream_query(self, contract: Any, params: Any) -> Any:
                raise NotImplementedError

        cache = ClientQueryCache()
        with DIScope():
            provide_data_source(_CancelConvertingSource())
            owner = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await started.wait()
            joiner = asyncio.create_task(cache.fetch_query(LIST_ORDERS, OrderFilter("open")))
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            owner.cancel()
            joiner.cancel()
            with pytest.raises(asyncio.CancelledError):
                await owner
            with pytest.raises(asyncio.CancelledError):
                await joiner
            gc.collect()
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            assert not [ctx for ctx in loop_handler_contexts if "never retrieved" in str(ctx.get("message", ""))]
