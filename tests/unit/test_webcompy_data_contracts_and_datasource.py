from __future__ import annotations

import asyncio
import subprocess
import sys
from dataclasses import dataclass
from typing import Any, cast

import pytest

from webcompy.data import (
    ArrowTableBytes,
    DatasetTicket,
    DataSource,
    MutationContract,
    ParquetBytes,
    QueryContract,
    ServerDataSource,
    StreamingQueryContract,
    WorkerDataSource,
    inject_data_source,
    provide_data_source,
)
from webcompy.data.datasource import _FLUSH_PROCEDURE, _ControlAckResult, _ControlEmptyParams
from webcompy.di import DIScope
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.rpc import RpcError, decode_wcpb, encode_wcpb
from webcompy.worker import WebWorker, WorkerPoolExecutor, inject_worker_peer
from webcompy.worker._codec import pack_frame, unpack_frame
from webcompy_testing import InProcessWorkerPort


@dataclass(frozen=True)
class PingParams:
    value: int


@dataclass(frozen=True)
class PingResult:
    doubled: int


@dataclass(frozen=True)
class ChunkResult:
    seq: int


PING_QUERY = QueryContract("demo.ping", PingParams, PingResult, stale_time=10.0, tags=("demo",))
PING_MUTATION = MutationContract(
    "demo.bump",
    PingParams,
    PingResult,
    invalidates_tags=("demo",),
    invalidates_contracts=(PING_QUERY,),
)
PING_STREAM = StreamingQueryContract("demo.stream", PingParams, ChunkResult, tags=("demo",))

_SHARED_PIN_WORKER = WebWorker("test-pinned-db")


@_SHARED_PIN_WORKER.bind(PING_QUERY.procedure)
def _handle_ping(params: PingParams) -> PingResult:
    return PingResult(doubled=params.value * 2)


async def _executor_peer_task(value: int) -> int:
    peer = inject_worker_peer(_SHARED_PIN_WORKER, shared=True)
    res = await PING_QUERY.procedure(peer, PingParams(value=value))
    return res.doubled


async def _executor_slow_peer_task(value: int) -> int:
    peer = inject_worker_peer(_SHARED_PIN_WORKER, shared=True)
    res = await PING_QUERY.procedure(peer, PingParams(value=value))
    await asyncio.sleep(5.0)
    return res.doubled


class TestLazyImportAndContracts:
    def test_import_webcompy_data_does_not_import_sqlite3_or_pyarrow(self) -> None:
        code = (
            "import sys\n"
            "import webcompy.data\n"
            "from dataclasses import dataclass\n"
            "@dataclass(frozen=True)\n"
            "class P:\n"
            "    x: int\n"
            "q = webcompy.data.QueryContract('a.b', P, int)\n"
            "m = webcompy.data.MutationContract('a.c', P, int)\n"
            "s = webcompy.data.StreamingQueryContract('a.d', P, int)\n"
            "a = webcompy.data.ArrowTableBytes(data=b'arrow')\n"
            "p = webcompy.data.ParquetBytes(data=b'parquet')\n"
            "t = webcompy.data.DatasetTicket(url='https://example.test/d.parquet', format='parquet')\n"
            "assert 'sqlite3' not in sys.modules\n"
            "assert 'pyarrow' not in sys.modules\n"
        )
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        assert res.returncode == 0, res.stderr

    def test_reserved_prefixes_are_rejected(self) -> None:
        with pytest.raises(ValueError, match=r"__wcp_data__\."):
            QueryContract("__wcp_data__.flush", PingParams, PingResult)
        with pytest.raises(ValueError, match=r"_webcompy\."):
            MutationContract("_webcompy.exec", PingParams, PingResult)
        with pytest.raises(ValueError, match=r"__wcp_data__\."):
            StreamingQueryContract("__wcp_data__.stream", PingParams, ChunkResult)

    def test_arrow_and_parquet_bytes_roundtrip_zero_base64_in_wcpb_and_worker_codec(self) -> None:
        arrow_payload = b"\x00\x01\x02ARROW1" * 16
        parquet_payload = b"PAR1\x00\xff\xfePAR1" * 16
        arrow = ArrowTableBytes(data=arrow_payload, schema_hint="id:int64", row_count=42)
        parquet = ParquetBytes(data=parquet_payload, row_count=10, compression="zstd")

        frame = encode_wcpb({"arrow": arrow, "parquet": parquet})
        assert arrow_payload in frame
        assert parquet_payload in frame
        decoded = decode_wcpb(frame)
        assert decoded["arrow"]["data"] == arrow_payload
        assert decoded["parquet"]["data"] == parquet_payload

        from webcompy.worker._codec import _FrameBuilder

        builder = _FrameBuilder()
        extracted = builder.extract({"arrow": arrow, "parquet": parquet})
        packed, buffers = pack_frame(extracted, builder)
        assert len(buffers) == 2
        assert buffers[0] == arrow_payload
        assert buffers[1] == parquet_payload
        unpacked = unpack_frame(packed, buffers)
        assert unpacked["arrow"]["data"] == arrow_payload
        assert unpacked["parquet"]["data"] == parquet_payload

    def test_dataset_ticket_validation(self) -> None:
        ticket = DatasetTicket(
            url="https://storage.example.test/extract.parquet",
            format="parquet",
            row_count=1000,
            byte_size=4096,
            headers=(("Authorization", "Bearer tok"),),
        )
        assert ticket.format == "parquet"
        rendered = repr(ticket)
        assert "Authorization" not in rendered
        assert "tok" not in rendered
        assert ticket.headers == (("Authorization", "Bearer tok"),)
        with pytest.raises(ValueError, match=r"Unsupported DatasetTicket\.format"):
            DatasetTicket(url="https://example.test/x", format=cast("Any", "invalid"))

    def test_binary_wrappers_reject_negative_row_count(self) -> None:
        assert ArrowTableBytes(data=b"", row_count=0).row_count == 0
        assert ParquetBytes(data=b"", row_count=0).row_count == 0
        with pytest.raises(ValueError, match=r"ArrowTableBytes\.row_count must be non-negative"):
            ArrowTableBytes(data=b"", row_count=-1)
        with pytest.raises(ValueError, match=r"ParquetBytes\.row_count must be non-negative"):
            ParquetBytes(data=b"", row_count=-5)


class TestDataSourceDIAndPinning:
    def test_default_inject_creates_server_datasource_and_child_scope_shadows(self) -> None:
        root = DIScope()
        with root:
            default_src = inject_data_source()
            assert isinstance(default_src, ServerDataSource)
            assert default_src.name == "default"
            assert inject_data_source("default") is default_src

            server_src = ServerDataSource(name="server", transport="http")
            provide_data_source(server_src)
            assert inject_data_source("server") is server_src

            child = root.create_child()
            with child:
                override = ServerDataSource(name="server", transport="http")
                provide_data_source(override)
                assert inject_data_source("server") is override
                assert inject_data_source("default") is default_src

            assert inject_data_source("server") is server_src

        with root, pytest.raises(LookupError):
            inject_data_source("missing")

    def test_worker_datasource_rejects_non_webworker(self) -> None:
        with pytest.raises(TypeError, match="WebWorker"):
            WorkerDataSource(cast("Any", "not-a-worker"))

    @pytest.mark.asyncio
    async def test_root_worker_datasource_pinning_survives_executor_idle_shutdown_and_force_cancel(self) -> None:
        from webcompy.ports._keys import WORKER_PORT_KEY
        from webcompy.worker._composable import _WorkerClientPool

        scope = DIScope()
        port = InProcessWorkerPort(parent_scope=scope)
        port.register(_SHARED_PIN_WORKER)
        pool = _WorkerClientPool(di_scope=scope)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        with scope:
            source = WorkerDataSource(_SHARED_PIN_WORKER, name="local", pin=True)
            provide_data_source(source)
            assert isinstance(inject_data_source("local"), DataSource)

            res = await source.call_query(PING_QUERY, PingParams(value=21))
            assert res == PingResult(doubled=42)

            entry_before = pool._shared[_SHARED_PIN_WORKER.name]
            assert entry_before[2] >= 1

            async with WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=0.05) as executor:
                fut1 = executor.submit(_executor_peer_task, 7)
                assert await fut1 == 14

                slow_fut = executor.submit(_executor_slow_peer_task, 9)
                await asyncio.sleep(0.05)
                assert slow_fut.cancel(force=True) is True
                await asyncio.sleep(0.1)

            assert _SHARED_PIN_WORKER.name in pool._shared
            assert pool._shared[_SHARED_PIN_WORKER.name][2] >= 1

            res_after = await source.call_query(PING_QUERY, PingParams(value=50))
            assert res_after == PingResult(doubled=100)

            await source.close()
            assert _SHARED_PIN_WORKER.name not in pool._shared

        pool.dispose()
        scope.dispose()

    def test_string_tags_and_invalid_dataset_ticket_are_rejected(self) -> None:
        with pytest.raises(TypeError, match="sequence of strings"):
            QueryContract("bad.tags", PingParams, PingResult, tags="orders")  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="sequence of strings"):
            MutationContract("bad.mut_tags", PingParams, PingResult, invalidates_tags="orders")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="non-negative"):
            DatasetTicket(url="https://example.com/a.parquet", format="parquet", row_count=-1)
        with pytest.raises(ValueError, match="non-negative"):
            DatasetTicket(url="https://example.com/a.parquet", format="parquet", byte_size=-5)
        with pytest.raises(TypeError, match="headers"):
            DatasetTicket(
                url="https://example.com/a.parquet", format="parquet", headers=cast("Any", "Authorization: x")
            )

        ticket = DatasetTicket(
            url="https://example.com/a.parquet",
            format="parquet",
            headers=(("Authorization", "Bearer tok"),),
        )
        assert ticket.headers == (("Authorization", "Bearer tok"),)

    @pytest.mark.asyncio
    async def test_root_pinned_lease_stays_at_one_across_siblings_and_closes_from_child_scope(self) -> None:
        from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
        from webcompy.ports._keys import WORKER_PORT_KEY
        from webcompy.worker._composable import _WorkerClientPool

        scope = DIScope()
        port = InProcessWorkerPort(parent_scope=scope)
        port.register(_SHARED_PIN_WORKER)
        pool = _WorkerClientPool(di_scope=scope)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        parent_ds = WorkerDataSource(_SHARED_PIN_WORKER, name="local", pin=True)
        sibling_a_ds = WorkerDataSource(_SHARED_PIN_WORKER, name="local", pin=True)
        sibling_b_ds = WorkerDataSource(_SHARED_PIN_WORKER, name="local", pin=True)

        with scope:
            provide_data_source(parent_ds, name="local")
            assert pool._shared[_SHARED_PIN_WORKER.name][2] == 1

            child_a = scope.create_child()
            with child_a:
                provide_data_source(sibling_a_ds, name="local")
                assert pool._shared[_SHARED_PIN_WORKER.name][2] == 1
            child_a.dispose()
            assert pool._shared[_SHARED_PIN_WORKER.name][2] == 1

            child_b = scope.create_child()
            with child_b:
                provide_data_source(sibling_b_ds, name="local")
                assert pool._shared[_SHARED_PIN_WORKER.name][2] == 1
                res = await sibling_b_ds.call_query(PING_QUERY, PingParams(value=7))
                assert res == PingResult(doubled=14)
                await sibling_b_ds.close()
                assert _SHARED_PIN_WORKER.name in pool._shared
            child_b.dispose()

            await sibling_a_ds.close()
            assert _SHARED_PIN_WORKER.name in pool._shared
            await parent_ds.close()
            assert _SHARED_PIN_WORKER.name not in pool._shared

        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_pin_false_skips_eager_lease_and_close_is_scope_tolerant_and_idempotent(self) -> None:
        from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
        from webcompy.ports._keys import WORKER_PORT_KEY
        from webcompy.worker._composable import _WorkerClientPool

        scope = DIScope()
        port = InProcessWorkerPort(parent_scope=scope)
        port.register(_SHARED_PIN_WORKER)
        pool = _WorkerClientPool(di_scope=scope)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        lazy_ds = WorkerDataSource(_SHARED_PIN_WORKER, name="lazy", pin=False)
        with scope:
            provide_data_source(lazy_ds, name="lazy")
            assert _SHARED_PIN_WORKER.name not in pool._shared
            res = await lazy_ds.call_query(PING_QUERY, PingParams(value=9))
            assert res == PingResult(doubled=18)
            assert _SHARED_PIN_WORKER.name in pool._shared

        # Calling close() outside the exited DI scope must not raise and must release the lease
        await lazy_ds.close()
        assert _SHARED_PIN_WORKER.name not in pool._shared
        # Calling close() a second time is idempotent
        await lazy_ds.close()

        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_worker_flush_is_noop_without_flush_procedure_and_propagates_real_errors(self) -> None:
        from webcompy.ports._keys import WORKER_PORT_KEY
        from webcompy.rpc._errors import SERVER_ERROR
        from webcompy.worker._composable import _WorkerClientPool

        failing_worker = WebWorker("test-flush-failing")

        @failing_worker.bind(_FLUSH_PROCEDURE)
        def _fail_flush(_params: _ControlEmptyParams) -> _ControlAckResult:
            raise RpcError(SERVER_ERROR, "flush boom")

        scope = DIScope()
        port = InProcessWorkerPort(parent_scope=scope)
        port.register(_SHARED_PIN_WORKER)
        port.register(failing_worker)
        pool = _WorkerClientPool(di_scope=scope)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        with scope:
            plain_source = WorkerDataSource(_SHARED_PIN_WORKER, name="local", pin=True)
            provide_data_source(plain_source, name="plain")
            await plain_source.flush()

            failing_source = WorkerDataSource(failing_worker, name="failing", pin=True)
            provide_data_source(failing_source, name="failing")
            with pytest.raises(RpcError, match="flush boom"):
                await failing_source.flush()

        pool.dispose()
        scope.dispose()

    def test_pinned_registries_are_weakly_held(self) -> None:
        import gc

        from webcompy.data.datasource import _DataSourceRegistry

        source = WorkerDataSource(_SHARED_PIN_WORKER, name="local")
        registry = _DataSourceRegistry()
        source._pinned_registries.add(registry)
        assert registry in source._pinned_registries
        del registry
        gc.collect()
        assert len(source._pinned_registries) == 0

    def test_app_level_provide_data_source_and_persistence_across_contexts(self) -> None:

        from webcompy.app import WebComPyApp
        from webcompy.components import define_component
        from webcompy.data import IndexedDBCachePersistence, provide_cache_persistence
        from webcompy.data.cache_persistence import get_cache_persistence
        from webcompy.elements import raw as html
        from webcompy_server._context import ServerRenderContext

        @define_component("test-app-root")
        def _Root(_ctx: Any):
            return html.DIV({}, "ok")

        app = WebComPyApp(root_component=_Root, _render_context_class=ServerRenderContext)
        ds = ServerDataSource(name="api")
        persistence = IndexedDBCachePersistence(prefix="app-test:")

        provide_data_source(ds, name="api", app=app)
        provide_cache_persistence(persistence, app=app)
        assert len(app._context_init_hooks) == 2

        ctx1 = app.create_render_context("/")
        with ctx1.di_scope:
            assert inject_data_source("api") is ds
            assert get_cache_persistence() is persistence
        ctx1.dispose()

        # Re-registering between disposed contexts must dedupe instead of accumulating hooks
        provide_data_source(ds, name="api", app=app)
        provide_cache_persistence(persistence, app=app)
        assert len(app._context_init_hooks) == 2

        # Replacing with new instances under the same logical key updates the hook in place
        ds2 = ServerDataSource(name="api")
        persistence2 = IndexedDBCachePersistence(prefix="app-test-2:")
        provide_data_source(ds2, name="api", app=app)
        provide_cache_persistence(persistence2, app=app)
        assert len(app._context_init_hooks) == 2

        ctx2 = app.create_render_context("/next")
        with ctx2.di_scope:
            assert inject_data_source("api") is ds2
            assert get_cache_persistence() is persistence2
        ctx2.dispose()

    @pytest.mark.asyncio
    async def test_async_component_child_uses_root_provided_data_source(self) -> None:
        from webcompy.components import define_component
        from webcompy.data import use_query
        from webcompy.data.testing import FakeQueryClient
        from webcompy.elements import raw as html
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
        from webcompy_testing import TestRenderer

        root_fake = FakeQueryClient(name="default")
        root_fake.on_query(PING_QUERY, PingResult(doubled=111))
        seen: dict[str, object] = {}

        @define_component()
        async def AsyncDataChild(context):
            await asyncio.sleep(0)
            seen["q"] = use_query(PING_QUERY, PingParams(value=1))
            return html.DIV({}, "child")

        @define_component()
        def AsyncRootView(context):
            provide_data_source(root_fake)
            return html.DIV({}, AsyncDataChild(None))

        with TestRenderer.render(AsyncRootView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert cast("Any", seen["q"]).data.value == PingResult(doubled=111)  # type: ignore[attr-defined]
            assert len(root_fake.calls) == 1

    @pytest.mark.asyncio
    async def test_async_component_shadowing_does_not_leak_to_async_sibling(self) -> None:
        from webcompy.components import define_component
        from webcompy.data import use_query
        from webcompy.data.testing import FakeQueryClient
        from webcompy.elements import raw as html
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
        from webcompy_testing import TestRenderer

        root_fake = FakeQueryClient(name="default")
        root_fake.on_query(PING_QUERY, PingResult(doubled=111))
        child_fake = FakeQueryClient(name="default")
        child_fake.on_query(PING_QUERY, PingResult(doubled=222))
        seen: dict[str, object] = {}

        @define_component()
        async def AsyncShadowChild(context):
            await asyncio.sleep(0)
            provide_data_source(child_fake, name="default")
            seen["child_q"] = use_query(PING_QUERY, PingParams(value=1))
            return html.DIV({}, "child")

        @define_component()
        async def AsyncPlainSibling(context):
            await asyncio.sleep(0)
            seen["sibling_q"] = use_query(PING_QUERY, PingParams(value=2))
            return html.DIV({}, "sibling")

        @define_component()
        def AsyncShadowRootView(context):
            provide_data_source(root_fake)
            return html.DIV({}, AsyncShadowChild(None), AsyncPlainSibling(None))

        with TestRenderer.render(AsyncShadowRootView) as r:
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert cast("Any", seen["child_q"]).data.value == PingResult(doubled=222)  # type: ignore[attr-defined]
            assert cast("Any", seen["sibling_q"]).data.value == PingResult(doubled=111)  # type: ignore[attr-defined]
            assert len(child_fake.calls) == 1
            assert len(root_fake.calls) == 1
