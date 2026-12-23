# browser-dualrun: skip
from __future__ import annotations

import asyncio
import builtins
import contextlib
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pyarrow as pa
import pytest

from webcompy.rpc import ProcedureRegistry, RpcRequestContext
from webcompy.rpc._binary_codec import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    WcpbStreamDecoder,
    decode_wcpb,
    encode_wcpb,
)
from webcompy_data import ArrowTableBytes, MutationContract, QueryContract, StreamingQueryContract
from webcompy_data_server import (
    AsyncClientConnection,
    DBAPIConnection,
    DBAPIConnectionProto,
    DBAPICursorProto,
    SQLiteConnection,
)
from webcompy_data_server.secrets import ConnectionConfigError
from webcompy_data_server.testing import create_test_data_plugin
from webcompy_server._plugin import ServerPluginRunner
from webcompy_server.rpc._dispatcher import create_dispatcher_app
from webcompy_testing import test_rpc_context


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class FilterParams:
    min_id: int


@dataclass(frozen=True)
class ItemRow:
    id: int
    label: str


@dataclass(frozen=True)
class ItemList:
    rows: list[ItemRow]


@dataclass(frozen=True)
class InsertParams:
    id: int
    label: str


class _MockArrowCursor:
    def __init__(self, conn: _MockArrowConn) -> None:
        self._conn = conn
        self.description = [("id",), ("score",)]
        self.rowcount = 0
        self.closed = False

    def execute(self, operation: str, parameters: Any = None) -> None:
        self._conn.executed.append((operation, parameters))

    def fetchone(self) -> tuple[Any, ...] | None:
        return (1,)

    def fetchall(self) -> list[tuple[Any, ...]]:
        self._conn.fetchall_calls += 1
        return [(1, 10), (2, 20)]

    def fetchmany(self, size: int = 1) -> list[tuple[Any, ...]]:
        self._conn.fetchmany_calls += 1
        return []

    def fetch_arrow_table(self) -> pa.Table:
        return pa.table({"id": [1, 2, 3], "score": [10, 20, 30]})

    def fetch_arrow_batches(self) -> list[pa.Table]:
        return [
            pa.table({"id": [1, 2], "score": [10, 20]}),
            pa.table({"id": [3], "score": [30]}),
        ]

    def close(self) -> None:
        self.closed = True


class _MockArrowConn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.fetchall_calls = 0
        self.fetchmany_calls = 0
        self.committed = 0
        self.rolled_back = 0
        self.closed = False

    def cursor(self) -> _MockArrowCursor:
        return _MockArrowCursor(self)

    def commit(self) -> None:
        self.committed += 1

    def rollback(self) -> None:
        self.rolled_back += 1

    def close(self) -> None:
        self.closed = True


class TestDBAPIConnectionAndSQLiteConnection:
    @pytest.mark.asyncio
    async def test_factory_commit_rollback_streaming_and_off_loop_responsiveness(self) -> None:
        def _slow_factory() -> Any:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, label TEXT NOT NULL)")
            conn.execute("INSERT INTO items (id, label) VALUES (1, 'one'), (2, 'two'), (3, 'three')")
            conn.commit()
            return conn

        db = DBAPIConnection(name="items_db", factory=_slow_factory, max_workers=2, chunk_size=2)
        await db.open()
        try:
            assert await db.healthcheck() is True
            reg = ProcedureRegistry()
            q_items = QueryContract("items.list", FilterParams, ItemList)
            m_insert = MutationContract("items.insert", InsertParams, int)
            s_items = StreamingQueryContract("items.stream", FilterParams, ItemList)

            db.bind_query(reg, q_items, "SELECT id, label FROM items WHERE id >= :min_id ORDER BY id")
            db.bind_mutation(reg, m_insert, "INSERT INTO items (id, label) VALUES (:id, :label)")
            db.bind_streaming_query(
                reg, s_items, "SELECT id, label FROM items WHERE id >= :min_id ORDER BY id", chunk_size=2
            )

            ticks = 0

            async def _tick() -> None:
                nonlocal ticks
                for _ in range(5):
                    await asyncio.sleep(0)
                    ticks += 1

            res, _ = await asyncio.gather(
                reg.get("items.list").func(FilterParams(2)),  # type: ignore[union-attr]
                _tick(),
            )
            assert ticks == 5
            assert [(r.id, r.label) for r in res.rows] == [(2, "two"), (3, "three")]

            inserted = await reg.get("items.insert").func(InsertParams(4, "four"))  # type: ignore[union-attr]
            assert inserted == 1

            with pytest.raises(sqlite3.IntegrityError):
                await reg.get("items.insert").func(InsertParams(4, "duplicate"))  # type: ignore[union-attr]

            chunks: list[ItemList] = []
            async for chunk in reg.get("items.stream").func(FilterParams(1)):  # type: ignore[union-attr]
                chunks.append(chunk)
            assert len(chunks) == 2
            assert [r.id for c in chunks for r in c.rows] == [1, 2, 3, 4]
        finally:
            await db.close()

    @pytest.mark.asyncio
    async def test_borrow_pool_and_request_scoped_factory_with_context(self) -> None:
        borrowed_count = 0
        returned_count = 0
        base_conn = sqlite3.connect(":memory:", check_same_thread=False)
        base_conn.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
        base_conn.execute("INSERT INTO kv VALUES ('a', 'alpha')")
        base_conn.commit()

        @contextlib.contextmanager
        def _borrow_pool() -> Iterator[Any]:
            nonlocal borrowed_count, returned_count
            borrowed_count += 1
            try:
                yield base_conn
            finally:
                returned_count += 1

        pool_db = DBAPIConnection(name="pooled", borrow=_borrow_pool)
        try:
            reg = ProcedureRegistry()
            q_val = QueryContract("kv.get", EmptyParams, str)
            pool_db.bind_query(reg, q_val, "SELECT v FROM kv WHERE k = 'a'")
            assert await reg.get("kv.get").func(EmptyParams()) == "alpha"  # type: ignore[union-attr]
            assert borrowed_count == 1
            assert returned_count == 1
        finally:
            await pool_db.close()
            base_conn.close()

        created_for: list[str] = []
        closed_conns: list[bool] = []

        class _TrackingConn(_MockArrowConn):
            def close(self) -> None:
                super().close()
                closed_conns.append(True)

        def _ctx_factory(ctx: RpcRequestContext) -> DBAPIConnectionProto:
            created_for.append(ctx.headers.get("x-caller", "unknown"))
            return _TrackingConn()

        req_db = DBAPIConnection(name="req_db", factory=_ctx_factory, scope="request", cache_scope="user")
        try:
            reg2 = ProcedureRegistry()
            q_one = QueryContract("req.one", EmptyParams, int)
            req_db.bind_query(reg2, q_one, "SELECT 1")
            async with test_rpc_context(headers={"x-caller": "alice"}):
                await reg2.get("req.one").func(EmptyParams())  # type: ignore[union-attr]
                assert closed_conns == []
            assert created_for == ["alice"]
            assert closed_conns == [True]
        finally:
            await req_db.close()

    @pytest.mark.asyncio
    async def test_borrow_singleton_singleflight_cancellation_preserves_borrowed_conn(self) -> None:
        borrowed = 0
        returned = 0
        entered = asyncio.Event()
        proceed = asyncio.Event()
        mock_conn = _MockArrowConn()

        @contextlib.contextmanager
        def _borrow_pool() -> Iterator[Any]:
            nonlocal borrowed, returned
            borrowed += 1
            try:
                yield mock_conn
            finally:
                returned += 1

        pool_db = DBAPIConnection(
            name="borrow_sf",
            borrow=_borrow_pool,
            scope="singleton",
            default_ttl=60.0,
            cache_scope="user",
        )
        assert pool_db.uses_request_exit_stack is True

        plugin = create_test_data_plugin(
            connections={"borrow_sf": pool_db},
            principal_resolver=lambda ctx: ctx.headers.get("x-user"),
        )
        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            contract = QueryContract("borrow.slow", EmptyParams, str)

            async def _fetch() -> str:
                conn = await pool_db.acquire_client()
                assert conn is mock_conn
                entered.set()
                await proceed.wait()
                assert returned == 0
                return "ok"

            async def _req1() -> str:
                async with test_rpc_context(headers={"x-user": "u1"}, parent_scope=runner.server_scope):
                    return await plugin.cache_store.get_or_execute(pool_db, contract, EmptyParams(), _fetch)

            async def _req2() -> str:
                async with test_rpc_context(headers={"x-user": "u1"}, parent_scope=runner.server_scope):
                    return await plugin.cache_store.get_or_execute(pool_db, contract, EmptyParams(), _fetch)

            t1 = asyncio.create_task(_req1())
            await entered.wait()
            t2 = asyncio.create_task(_req2())
            await asyncio.sleep(0)
            t1.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t1
            assert returned == 0
            proceed.set()
            assert await t2 == "ok"
            assert borrowed == 1
            assert returned == 1
        finally:
            await runner.shutdown()

    @pytest.mark.asyncio
    async def test_duck_typed_arrow_ipc_over_wcpb_and_transparent_passthrough(self) -> None:
        mock_conn = _MockArrowConn()
        assert isinstance(mock_conn, DBAPIConnectionProto)
        assert isinstance(mock_conn.cursor(), DBAPICursorProto)

        db = DBAPIConnection(name="arrow_db", factory=lambda: mock_conn)
        reg = ProcedureRegistry()
        q_arrow = QueryContract("analytics.arrow", FilterParams, ArrowTableBytes)
        s_arrow = StreamingQueryContract("analytics.stream", FilterParams, ArrowTableBytes)

        plugin = create_test_data_plugin(connections={"arrow_db": db})
        native_sql = "SELECT id, score FROM metrics WHERE id >= %(min_id)s"
        plugin.bind_query(reg, q_arrow, native_sql, connection="arrow_db")
        plugin.bind_streaming_query(reg, s_arrow, native_sql, connection="arrow_db")

        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            asgi_rpc = create_dispatcher_app(reg, plugin_runner=runner)
            transport = httpx.ASGITransport(app=asgi_rpc)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r_unary = await client.post(
                    "/_webcompy-rpc",
                    content=encode_wcpb(
                        {"jsonrpc": "2.0", "method": "analytics.arrow", "params": {"min_id": 1}, "id": 1}
                    ),
                    headers={
                        "Content-Type": WCPB_FRAME_MEDIA_TYPE,
                        "Accept": WCPB_FRAME_MEDIA_TYPE,
                    },
                )
                assert r_unary.headers["content-type"].startswith(WCPB_FRAME_MEDIA_TYPE)
                decoded = decode_wcpb(r_unary.content)
                assert decoded["result"]["row_count"] == 3
                tbl = ArrowTableBytes(data=decoded["result"]["data"]).to_pyarrow()
                assert tbl.column("score").to_pylist() == [10, 20, 30]

                r_stream = await client.post(
                    "/_webcompy-rpc",
                    json={
                        "jsonrpc": "2.0",
                        "method": "analytics.stream",
                        "params": {"min_id": 1},
                        "id": 2,
                        "stream": True,
                    },
                    headers={"Accept": WCPB_STREAM_MEDIA_TYPE},
                )
                assert r_stream.headers["content-type"].startswith(WCPB_STREAM_MEDIA_TYPE)
                frames = WcpbStreamDecoder().feed(r_stream.content)
                item_frames = [f for f in frames if f.get("type") == "item"]
                assert len(item_frames) == 2
                scores: list[int] = []
                for frame in item_frames:
                    scores.extend(ArrowTableBytes(data=frame["data"]["data"]).to_pyarrow().column("score").to_pylist())
                assert scores == [10, 20, 30]

            assert mock_conn.fetchall_calls == 0
            assert mock_conn.fetchmany_calls == 0
            assert mock_conn.executed[0] == (native_sql, {"min_id": 1})
        finally:
            await runner.shutdown()
            assert mock_conn.closed is True

    @pytest.mark.asyncio
    async def test_missing_pyarrow_raises_actionable_import_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mock_conn = _MockArrowConn()
        db = DBAPIConnection(name="arrow_missing", factory=lambda: mock_conn)
        real_import = builtins.__import__

        def _fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name == "pyarrow" or name.startswith("pyarrow."):
                raise ImportError("No module named 'pyarrow'")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", _fake_import)
        try:
            with pytest.raises(ImportError, match="webcompy-data-server\\[arrow\\]"):
                await db.execute_query_sql("SELECT 1", {}, ArrowTableBytes)
        finally:
            await db.close()

    @pytest.mark.asyncio
    async def test_sqlite_connection_file_readonly_and_pragmas(self, tmp_path: Path) -> None:
        db_file = tmp_path / "app.db"
        rw = SQLiteConnection(
            name="rw",
            path=str(db_file),
            pragmas={"journal_mode": "WAL", "foreign_keys": True},
            schema_sql="CREATE TABLE notes (id INTEGER PRIMARY KEY, label TEXT); INSERT INTO notes VALUES (1, 'hi');",
        )
        await rw.open()
        try:
            res = await rw.execute_query_sql("SELECT id, label FROM notes", {}, ItemList)
            assert [(r.id, r.label) for r in res.rows] == [(1, "hi")]
        finally:
            await rw.close()

        ro = SQLiteConnection(name="ro", path=str(db_file), read_only=True)
        await ro.open()
        try:
            res = await ro.execute_query_sql("SELECT id, label FROM notes", {}, ItemList)
            assert [(r.id, r.label) for r in res.rows] == [(1, "hi")]
            with pytest.raises(sqlite3.OperationalError):
                await ro.execute_mutation_sql("INSERT INTO notes VALUES (2, 'no')", {}, int)
        finally:
            await ro.close()

        with pytest.raises(ConnectionConfigError, match="pragma"):
            SQLiteConnection(name="bad_pragma", pragmas={"journal_mode; DROP TABLE x": "WAL"})

        uri_conn = SQLiteConnection(
            name="uri_mem",
            path="file:wcp_shared_uri_test?mode=memory&cache=shared",
            read_only=False,
        )
        await uri_conn.open()
        try:
            assert await uri_conn.healthcheck() is True
            assert not (Path.cwd() / "file:wcp_shared_uri_test?mode=memory&cache=shared").exists()
        finally:
            await uri_conn.close()

        req_sqlite = SQLiteConnection(name="req_sqlite", path=":memory:", scope="request", cache_scope="user")
        req_plugin = create_test_data_plugin(connections={"req_sqlite": req_sqlite}, verify_on_startup=True)
        req_runner = ServerPluginRunner([req_plugin])
        await req_runner.startup()
        await req_runner.shutdown()

    def test_dbapi_constructor_validation_and_zero_optional_imports(self) -> None:
        with pytest.raises(ConnectionConfigError, match="exactly one"):
            DBAPIConnection(name="neither")
        with pytest.raises(ConnectionConfigError, match="exactly one"):
            DBAPIConnection(
                name="both", factory=lambda: _MockArrowConn(), borrow=lambda: contextlib.nullcontext(_MockArrowConn())
            )

        code = (
            "import sys, webcompy_data_server\n"
            "for mod in ('pyarrow', 'sqlite3', 'sqlalchemy', 'duckdb', 'snowflake'):\n"
            "    assert mod not in sys.modules, f'unexpected eager import: {mod}'\n"
        )
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        assert res.returncode == 0, res.stderr or res.stdout


class TestAsyncClientConnection:
    @pytest.mark.asyncio
    async def test_lifecycle_request_scope_cache_and_error_sanitization(self) -> None:
        events: list[str] = []

        class _FakeAsyncPool:
            def __init__(self) -> None:
                self.query_count = 0

            async def fetch_value(self, tenant: str, min_id: int) -> str:
                self.query_count += 1
                return f"{tenant}:{min_id}:{self.query_count}"

            async def close(self) -> None:
                events.append("pool_closed")

        async def _open_pool() -> _FakeAsyncPool:
            events.append("pool_opened")
            return _FakeAsyncPool()

        async def _request_scope(
            pool: _FakeAsyncPool,
            ctx: RpcRequestContext,
            stack: contextlib.AsyncExitStack,
        ) -> tuple[_FakeAsyncPool, str]:
            tenant = ctx.headers.get("x-tenant", "none")
            events.append(f"enter:{tenant}")

            async def _cleanup() -> None:
                events.append(f"exit:{tenant}")

            stack.push_async_callback(_cleanup)
            return (pool, tenant)

        conn: AsyncClientConnection[Any] = AsyncClientConnection(
            open_fn=_open_pool,
            close_fn=lambda p: p.close(),
            healthcheck_fn=lambda _p: True,
            request_scope_fn=_request_scope,
            scope="request",
            default_ttl=60.0,
            cache_scope="user",
        )

        reg = ProcedureRegistry()
        q_val = QueryContract("async.fetch", FilterParams, str, tags=("items",))
        m_bump = MutationContract("async.bump", EmptyParams, int, invalidates_tags=("items",))
        q_err = QueryContract("async.err", EmptyParams, str)

        plugin = create_test_data_plugin(
            connections={"async_db": conn},
            principal_resolver=lambda ctx: ctx.headers.get("x-tenant"),
            verify_on_startup=True,
        )

        @plugin.bind_query(reg, q_val, connection="async_db")
        async def _fetch(scoped: tuple[_FakeAsyncPool, str], params: FilterParams) -> str:
            pool, tenant = scoped
            return await pool.fetch_value(tenant, params.min_id)

        @plugin.bind_mutation(reg, m_bump, connection="async_db")
        async def _bump(_scoped: tuple[_FakeAsyncPool, str], _params: EmptyParams) -> int:
            return 1

        @plugin.bind_query(reg, q_err, connection="async_db")
        async def _boom(_scoped: tuple[_FakeAsyncPool, str], _params: EmptyParams) -> str:
            raise RuntimeError("asyncpg error on postgresql://svc:s3cr3t@10.0.0.9/db SELECT * FROM secrets")

        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            assert events == ["pool_opened"]
            asgi_rpc = create_dispatcher_app(reg, plugin_runner=runner)
            transport = httpx.ASGITransport(app=asgi_rpc)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r1 = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "async.fetch", "params": {"min_id": 5}, "id": 1},
                    headers={"x-tenant": "acme"},
                )
                r2 = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "async.fetch", "params": {"min_id": 5}, "id": 2},
                    headers={"x-tenant": "acme"},
                )
                assert r1.json()["result"] == "acme:5:1"
                assert r2.json()["result"] == "acme:5:1"

                await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "async.bump", "params": {}, "id": 3},
                    headers={"x-tenant": "acme"},
                )
                r3 = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "async.fetch", "params": {"min_id": 5}, "id": 4},
                    headers={"x-tenant": "acme"},
                )
                assert r3.json()["result"] == "acme:5:2"

                r_err = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "async.err", "params": {}, "id": 5},
                    headers={"x-tenant": "acme"},
                )
                err = r_err.json()["error"]
                assert err["code"] == -32603
                assert err["message"] == "Database operation failed"
                assert "s3cr3t" not in err["message"]
                assert "10.0.0.9" not in err["message"]
                assert "secrets" not in err["message"]
        finally:
            await runner.shutdown()

        assert events[0] == "pool_opened"
        assert events[-1] == "pool_closed"
        assert events.count("enter:acme") == events.count("exit:acme")
        assert events.count("enter:acme") >= 3

    @pytest.mark.asyncio
    async def test_request_scoped_async_client_opens_without_verify_and_singleflight_isolates_stack(self) -> None:
        opened = 0
        exited = 0
        entered_event = asyncio.Event()
        proceed_event = asyncio.Event()

        async def _open() -> str:
            nonlocal opened
            opened += 1
            return "base-pool"

        async def _scope(
            base: str,
            _ctx: RpcRequestContext,
            stack: contextlib.AsyncExitStack,
        ) -> str:
            async def _cleanup() -> None:
                nonlocal exited
                exited += 1

            stack.push_async_callback(_cleanup)
            return f"{base}:scoped"

        conn = AsyncClientConnection(
            open_fn=_open,
            request_scope_fn=_scope,
            scope="singleton",
            default_ttl=60.0,
            cache_scope="user",
        )
        req_conn = AsyncClientConnection(
            open_fn=_open,
            request_scope_fn=_scope,
            scope="request",
            cache_scope="user",
        )
        assert conn.uses_request_exit_stack is True
        plugin = create_test_data_plugin(
            connections={"singleton_scoped": conn, "req_scoped": req_conn},
            principal_resolver=lambda ctx: ctx.headers.get("x-user"),
            verify_on_startup=False,
        )
        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            assert opened == 2
            contract = QueryContract("scoped.q", EmptyParams, str)

            async def _fetch() -> str:
                client = await conn.acquire_client()
                entered_event.set()
                await proceed_event.wait()
                return client

            async def _c1() -> str:
                async with test_rpc_context(headers={"x-user": "u1"}, parent_scope=runner.server_scope):
                    return await plugin.cache_store.get_or_execute(conn, contract, EmptyParams(), _fetch)

            async def _c2() -> str:
                async with test_rpc_context(headers={"x-user": "u1"}, parent_scope=runner.server_scope):
                    return await plugin.cache_store.get_or_execute(conn, contract, EmptyParams(), _fetch)

            t1 = asyncio.create_task(_c1())
            await entered_event.wait()
            t2 = asyncio.create_task(_c2())
            await asyncio.sleep(0)
            t1.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t1
            assert exited == 0
            proceed_event.set()
            assert await t2 == "base-pool:scoped"
            assert exited == 1
        finally:
            await runner.shutdown()
