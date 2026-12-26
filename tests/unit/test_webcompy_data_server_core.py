# browser-dualrun: skip
from __future__ import annotations

import asyncio
import importlib.metadata
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

import httpx
import pytest

from webcompy.rpc import ProcedureRegistry, RpcError, RpcRequestContext
from webcompy.rpc._binary_codec import WCPB_FRAME_MEDIA_TYPE, decode_wcpb, encode_wcpb
from webcompy.data import (
    ArrowTableBytes,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
)
from webcompy_server.data.cache import ServerCacheStore
from webcompy_server.data.connection import BaseConnection, bind_query, inject_connection
from webcompy_server.data.plugin import DataServerPlugin
from webcompy_server.data.registry import CONNECTOR_ENTRY_POINT_GROUP, ConnectorRegistry
from webcompy_server.data.secrets import ConnectionConfigError
from webcompy_server.data.testing import FakeConnection, InMemorySQLiteConnection, create_test_data_plugin
from webcompy_server.data.tickets import build_dataset_ticket
from webcompy_server._plugin import ServerPluginRunner
from webcompy_server.rpc._dispatcher import create_dispatcher_app
from webcompy_testing import test_rpc_context


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class UserFilter:
    role: str


@dataclass(frozen=True)
class UserRow:
    id: int
    name: str
    role: str


@dataclass(frozen=True)
class UserListResult:
    rows: list[UserRow]


@dataclass(frozen=True)
class CreateUserParams:
    name: str
    role: str


class _CustomClickHouseConnection(BaseConnection["_CustomClickHouseConnection"]):
    connector_type = "clickhouse"
    config_schema: ClassVar[dict[str, type[Any]]] = {"host": str, "port": int}

    def __init__(self, *, name: str = "default", host: str = "localhost", port: int = 8123, **kwargs: Any) -> None:
        super().__init__(name=name, **kwargs)
        self.host = host
        self.port = port
        self.closed = False

    async def close(self) -> None:
        self.closed = True


class _FakeEntryPoint:
    def __init__(self, name: str, target: type[BaseConnection[Any]]) -> None:
        self.name = name
        self._target = target

    def load(self) -> type[BaseConnection[Any]]:
        return self._target


class TestConnectorRegistryAndDeclarativeBindings:
    def test_entry_points_discovery_and_toml_instantiation(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        assert CONNECTOR_ENTRY_POINT_GROUP == "webcompy_server.data.connectors"

        def _fake_entry_points(*, group: str = "") -> list[_FakeEntryPoint]:
            if group == CONNECTOR_ENTRY_POINT_GROUP:
                return [_FakeEntryPoint("clickhouse", _CustomClickHouseConnection)]
            return []

        monkeypatch.setattr(importlib.metadata, "entry_points", _fake_entry_points)
        registry = ConnectorRegistry()
        resolved = registry.resolve("clickhouse")
        assert resolved is _CustomClickHouseConnection

        toml_path = tmp_path / "connections.toml"
        toml_path.write_text(
            '[connections.analytics]\ntype = "clickhouse"\nhost = "ch.internal"\nport = 9000\n',
            encoding="utf-8",
        )
        plugin = DataServerPlugin(file_path=toml_path, load_env=False, registry=registry)
        runner = ServerPluginRunner([plugin])
        asyncio.run(runner.startup())
        try:
            conn = plugin.connections["analytics"]
            assert isinstance(conn, _CustomClickHouseConnection)
            assert conn.host == "ch.internal"
            assert conn.port == 9000
        finally:
            asyncio.run(runner.shutdown())
            assert conn.closed is True

    @pytest.mark.asyncio
    async def test_declarative_binding_validates_connection_and_cache_scope_on_startup(self) -> None:
        rpc_reg = ProcedureRegistry()
        get_users = QueryContract("users.list", EmptyParams, UserListResult)
        bind_query(rpc_reg, get_users, "SELECT name FROM users", connection="missing_db")

        plugin = create_test_data_plugin(
            connections={"default": FakeConnection()},
            rpc_registries=[rpc_reg],
        )
        runner = ServerPluginRunner([plugin])
        with pytest.raises(ConnectionConfigError, match="missing_db"):
            await runner.startup()

        rpc_reg2 = ProcedureRegistry()
        bind_query(rpc_reg2, get_users, "SELECT 1", connection="req_db", cache_scope="global")
        plugin2 = create_test_data_plugin(
            connections={"req_db": FakeConnection(scope="request", cache_scope="user")},
            rpc_registries=[rpc_reg2],
        )
        runner2 = ServerPluginRunner([plugin2])
        with pytest.raises(ConnectionConfigError, match="cache_scope='global'"):
            await runner2.startup()


class TestFailClosedServerCacheStore:
    @pytest.mark.asyncio
    async def test_user_isolation_fail_closed_singleflight_and_mutation_invalidation(self) -> None:
        now = 100.0
        call_count = 0
        gate = asyncio.Event()
        started = asyncio.Event()

        def _resolver(ctx: RpcRequestContext) -> str | None:
            return ctx.headers.get("x-user-id")

        store = ServerCacheStore(principal_resolver=_resolver, clock=lambda: now)
        conn = FakeConnection(name="main", default_ttl=60.0, cache_scope="user")
        contract = QueryContract("orders.count", UserFilter, int, tags=("orders",))

        async def _slow_fetch(tag: str) -> int:
            nonlocal call_count
            call_count += 1
            started.set()
            await gate.wait()
            return call_count * 10

        async with test_rpc_context(headers={"x-user-id": "alice"}):
            t1 = asyncio.create_task(
                store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("a"))
            )
            t2 = asyncio.create_task(
                store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("a"))
            )
            await started.wait()
            gate.set()
            r1, r2 = await asyncio.gather(t1, t2)
            assert r1 == 10 and r2 == 10
            assert call_count == 1

        async with test_rpc_context(headers={"x-user-id": "bob"}):
            bob_res = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("b"))
            assert bob_res == 20
            assert call_count == 2

        async with test_rpc_context(headers={}):
            anon1 = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("anon1"))
            anon2 = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("anon2"))
            assert anon1 == 30
            assert anon2 == 40
            assert call_count == 4

        async with test_rpc_context(headers={"x-user-id": "alice"}):
            cached_alice = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("a2"))
            assert cached_alice == 10
            assert call_count == 4

        removed = store.invalidate(tags=("orders",))
        assert removed == 2

        async with test_rpc_context(headers={"x-user-id": "alice"}):
            refreshed = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("a3"))
            assert refreshed == 50

        now = 200.0
        async with test_rpc_context(headers={"x-user-id": "alice"}):
            expired = await store.get_or_execute(conn, contract, UserFilter("admin"), lambda: _slow_fetch("a4"))
            assert expired == 60

    def test_request_scoped_connection_forbids_global_cache(self) -> None:
        with pytest.raises(ConnectionConfigError, match="cache_scope='global'"):
            FakeConnection(name="req", scope="request", cache_scope="global")

    @pytest.mark.asyncio
    async def test_singleflight_request_scoped_cancellation_cleans_up_without_leak(self) -> None:
        store = ServerCacheStore(principal_resolver=lambda ctx: ctx.headers.get("x-user-id"))
        conn = FakeConnection(name="req_sf", scope="request", default_ttl=60.0, cache_scope="user")
        contract = QueryContract("req.slow", EmptyParams, int)

        started = asyncio.Event()
        release = asyncio.Event()

        async def _slow_fetch() -> int:
            await conn.acquire_client()
            started.set()
            await release.wait()
            return 99

        async with test_rpc_context(headers={"x-user-id": "alice"}):
            t1 = asyncio.create_task(store.get_or_execute(conn, contract, EmptyParams(), _slow_fetch))
            await started.wait()
            t1.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t1
            await asyncio.sleep(0)

        assert conn.request_opens == 1
        assert conn.request_closes == 1

        started.clear()
        release.clear()

        async with test_rpc_context(headers={"x-user-id": "alice"}):
            t2 = asyncio.create_task(store.get_or_execute(conn, contract, EmptyParams(), _slow_fetch))
            await started.wait()
            t3 = asyncio.create_task(store.get_or_execute(conn, contract, EmptyParams(), _slow_fetch))
            await asyncio.sleep(0)
            t2.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t2
            release.set()
            assert await t3 == 99

        assert conn.request_opens == 2
        assert conn.request_closes == 2

    @pytest.mark.asyncio
    async def test_singleflight_survives_request1_scope_disposal_and_skips_stale_write_on_invalidate(self) -> None:
        conn = FakeConnection(name="req_sf2", scope="request", default_ttl=60.0, cache_scope="user")
        plugin = create_test_data_plugin(
            connections={"req_sf2": conn},
            principal_resolver=lambda ctx: ctx.headers.get("x-user-id"),
        )
        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            store = plugin.cache_store
            contract = QueryContract("req.multi", EmptyParams, int, tags=("multi",))

            entered = asyncio.Event()
            proceed = asyncio.Event()
            calls = 0

            async def _fetch() -> int:
                nonlocal calls
                calls += 1
                await conn.acquire_client()
                entered.set()
                await proceed.wait()
                assert inject_connection("req_sf2") is conn
                return calls

            async def _run_req1() -> int:
                async with test_rpc_context(headers={"x-user-id": "alice"}, parent_scope=runner.server_scope):
                    return await store.get_or_execute(conn, contract, EmptyParams(), _fetch)

            async def _run_req2() -> int:
                async with test_rpc_context(headers={"x-user-id": "alice"}, parent_scope=runner.server_scope):
                    return await store.get_or_execute(conn, contract, EmptyParams(), _fetch)

            t1 = asyncio.create_task(_run_req1())
            await entered.wait()
            t2 = asyncio.create_task(_run_req2())
            await asyncio.sleep(0)

            t1.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t1

            store.invalidate(tags=("multi",))
            proceed.set()
            assert await t2 == 1
            assert conn.request_opens == 1
            assert conn.request_closes == 1

            async with test_rpc_context(headers={"x-user-id": "alice"}, parent_scope=runner.server_scope):
                proceed.set()
                fresh = await store.get_or_execute(conn, contract, EmptyParams(), _fetch)
                assert fresh == 2
        finally:
            await runner.shutdown()


class TestDataServerPluginAsgiWcpbAndTestingDoubles:
    @pytest.mark.asyncio
    async def test_asgi_wcpb_arrow_roundtrip_mutation_invalidation_and_error_sanitization(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        rpc_reg = ProcedureRegistry()
        db = InMemorySQLiteConnection(
            name="app_db",
            schema_sql=(
                "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, role TEXT NOT NULL);"
                "INSERT INTO users (name, role) VALUES ('Alice', 'admin'), ('Bob', 'member');"
            ),
            default_ttl=60.0,
            cache_scope="user",
        )
        req_conn = FakeConnection(name="req_conn", scope="request", cache_scope="user")

        list_users = QueryContract("users.list", UserFilter, UserListResult, tags=("users",))
        users_arrow = QueryContract("users.arrow", EmptyParams, ArrowTableBytes, tags=("users",))
        create_user = MutationContract("users.create", CreateUserParams, int, invalidates_tags=("users",))
        fail_driver = QueryContract("users.fail", EmptyParams, int)
        fail_domain = QueryContract("users.domain_err", EmptyParams, int)
        stream_users = StreamingQueryContract("users.stream", EmptyParams, UserListResult)

        plugin = create_test_data_plugin(
            connections={"app_db": db, "req_conn": req_conn},
            principal_resolver=lambda ctx: ctx.headers.get("x-principal"),
            verify_on_startup=True,
        )
        plugin.bind_query(
            rpc_reg, list_users, "SELECT id, name, role FROM users WHERE role = :role", connection="app_db"
        )
        plugin.bind_query(rpc_reg, users_arrow, "SELECT id, name, role FROM users ORDER BY id", connection="app_db")
        plugin.bind_mutation(
            rpc_reg,
            create_user,
            "INSERT INTO users (name, role) VALUES (:name, :role)",
            connection="app_db",
        )
        plugin.bind_streaming_query(
            rpc_reg,
            stream_users,
            "SELECT id, name, role FROM users ORDER BY id",
            connection="app_db",
            chunk_size=1,
        )

        @plugin.bind_query(rpc_reg, fail_driver, connection="req_conn")
        async def _boom(conn: FakeConnection, _params: EmptyParams) -> int:
            raise RuntimeError(
                "FATAL: connect postgresql://app:topsecret@10.0.0.5/prod failed on SELECT * FROM salaries"
            )

        @plugin.bind_query(rpc_reg, fail_domain, connection="app_db")
        async def _domain(_conn: Any, _params: EmptyParams) -> int:
            raise RpcError(-32010, "User quota exceeded")

        runner = ServerPluginRunner([plugin])
        await runner.startup()
        try:
            asgi_rpc = create_dispatcher_app(rpc_reg, plugin_runner=runner)
            transport = httpx.ASGITransport(app=asgi_rpc)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r_arrow = await client.post(
                    "/_webcompy-rpc",
                    content=encode_wcpb({"jsonrpc": "2.0", "method": "users.arrow", "params": {}, "id": 1}),
                    headers={
                        "Content-Type": WCPB_FRAME_MEDIA_TYPE,
                        "Accept": WCPB_FRAME_MEDIA_TYPE,
                        "x-principal": "u1",
                    },
                )
                assert r_arrow.status_code == 200
                assert r_arrow.headers["content-type"].startswith(WCPB_FRAME_MEDIA_TYPE)
                decoded = decode_wcpb(r_arrow.content)
                assert decoded["result"]["row_count"] == 2
                assert isinstance(decoded["result"]["data"], bytes)
                table = ArrowTableBytes(data=decoded["result"]["data"]).to_pyarrow()
                assert table.column("name").to_pylist() == ["Alice", "Bob"]

                r_create = await client.post(
                    "/_webcompy-rpc",
                    json={
                        "jsonrpc": "2.0",
                        "method": "users.create",
                        "params": {"name": "Cara", "role": "admin"},
                        "id": 2,
                    },
                    headers={"x-principal": "u1"},
                )
                assert r_create.json()["result"] == 1

                r_list = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "users.list", "params": {"role": "admin"}, "id": 3},
                    headers={"x-principal": "u1"},
                )
                names = [row["name"] for row in r_list.json()["result"]["rows"]]
                assert names == ["Alice", "Cara"]

                with caplog.at_level(logging.ERROR):
                    r_fail = await client.post(
                        "/_webcompy-rpc",
                        json={"jsonrpc": "2.0", "method": "users.fail", "params": {}, "id": 4},
                        headers={"x-principal": "u1"},
                    )
                err_obj = r_fail.json()["error"]
                assert err_obj["code"] == -32603
                assert err_obj["message"] == "Database operation failed"
                assert "topsecret" not in err_obj["message"]
                assert "10.0.0.5" not in err_obj["message"]
                assert "salaries" not in err_obj["message"]
                assert req_conn.request_opens == 1
                assert req_conn.request_closes == 1
                assert all("topsecret" not in rec.getMessage() for rec in caplog.records)

                r_domain = await client.post(
                    "/_webcompy-rpc",
                    json={"jsonrpc": "2.0", "method": "users.domain_err", "params": {}, "id": 5},
                )
                assert r_domain.json()["error"]["code"] == -32010
                assert r_domain.json()["error"]["message"] == "User quota exceeded"
        finally:
            await runner.shutdown()
            assert req_conn.closed == 1

    @pytest.mark.asyncio
    async def test_reverse_order_shutdown_and_inject_connection(self) -> None:
        order: list[str] = []

        class _OrderConn(FakeConnection):
            async def close(self) -> None:
                order.append(self.name)
                await super().close()

        c1 = _OrderConn(name="first")
        c2 = _OrderConn(name="second")
        plugin = create_test_data_plugin(connections={"first": c1, "second": c2})
        runner = ServerPluginRunner([plugin])
        await runner.startup()
        async with test_rpc_context(parent_scope=runner.server_scope):
            assert inject_connection("first") is c1
            assert inject_connection("second") is c2
        await runner.shutdown()
        assert order == ["second", "first"]

    def test_build_dataset_ticket(self) -> None:
        ref = datetime(2026, 12, 19, 12, 0, 0, tzinfo=UTC)
        ticket = build_dataset_ticket(
            "https://r2.example.com/export.parquet?sig=abc",
            format="parquet",
            row_count=5000,
            byte_size=123456,
            ttl_seconds=120,
            headers=[("X-Custom", "1")],
            now=ref,
        )
        assert ticket.format == "parquet"
        assert ticket.row_count == 5000
        assert ticket.byte_size == 123456
        assert ticket.expires_at == "2026-12-19T12:02:00+00:00"
        assert ticket.headers == (("X-Custom", "1"),)

        with pytest.raises(ValueError, match="ttl_seconds"):
            build_dataset_ticket("https://example.com/a.parquet", format="parquet", ttl_seconds=0)
