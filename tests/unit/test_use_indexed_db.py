from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any

import pytest

import webcompy
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.hydration._codec import encode as codec_encode
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY, AsyncSchedulerPort, StorageQuotaError
from webcompy.ports._indexed_db import BufferLike
from webcompy.storage import IndexedDBState, get_indexed_db_port, use_indexed_db
from webcompy_server.ports import ServerIndexedDBPort
from webcompy_testing import FakeAsyncSchedulerPort, FakeIndexedDBPort, TestRenderer


class _DelayedFakeIndexedDBPort(FakeIndexedDBPort):
    def __init__(self, initial=None, *, quota_bytes=None) -> None:
        super().__init__(initial, quota_bytes=quota_bytes)
        self.get_gate: asyncio.Event | None = None
        self.get_started: asyncio.Event | None = None
        self.put_gate: asyncio.Event | None = None
        self.put_started: asyncio.Event | None = None
        self.delete_gate: asyncio.Event | None = None
        self.delete_started: asyncio.Event | None = None
        self.put_calls: list[tuple[str, bytes]] = []
        self.active_puts = 0
        self.max_concurrent_puts = 0

    async def get(self, key: str) -> bytes | None:
        if self.get_started is not None:
            self.get_started.set()
        if self.get_gate is not None:
            await self.get_gate.wait()
        return await super().get(key)

    async def put(self, key: str, value: BufferLike) -> None:
        self.active_puts += 1
        self.max_concurrent_puts = max(self.max_concurrent_puts, self.active_puts)
        try:
            if self.put_started is not None:
                self.put_started.set()
            if self.put_gate is not None:
                await self.put_gate.wait()
            await super().put(key, value)
            self.put_calls.append((key, bytes(value)))
        finally:
            self.active_puts -= 1

    async def delete(self, key: str) -> None:
        if self.delete_started is not None:
            self.delete_started.set()
        if self.delete_gate is not None:
            await self.delete_gate.wait()
        await super().delete(key)


class _LiveAsyncSchedulerPort(AsyncSchedulerPort):
    def __init__(self) -> None:
        self.tasks: list[asyncio.Task[Any]] = []
        self.render_tasks: list[asyncio.Task[Any]] = []

    def schedule(self, coro: Coroutine[Any, Any, Any], *, render: bool = False) -> asyncio.Task[Any]:
        task = asyncio.get_running_loop().create_task(coro)
        self.tasks.append(task)
        if render:
            self.render_tasks.append(task)
        return task

    async def await_pending(self, *, only_render: bool = False) -> None:
        pool = self.render_tasks if only_render else self.tasks
        while True:
            pending = [t for t in pool if not t.done()]
            if not pending:
                break
            await asyncio.gather(*pending, return_exceptions=True)


def test_top_level_lazy_exports() -> None:
    assert webcompy.use_indexed_db is use_indexed_db
    assert webcompy.IndexedDBState is IndexedDBState
    assert webcompy.get_indexed_db_port is get_indexed_db_port
    assert webcompy.StorageQuotaError is StorageQuotaError


def test_get_indexed_db_port_requires_active_scope() -> None:
    with pytest.raises(WebComPyException):
        get_indexed_db_port()

    fake = FakeIndexedDBPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, fake)
    with scope:
        assert get_indexed_db_port() is fake
    scope.dispose()


def test_use_indexed_db_requires_paired_encode_decode() -> None:
    with pytest.raises(ValueError):
        use_indexed_db("k", 0, encode=lambda v: str(v).encode())
    with pytest.raises(ValueError):
        use_indexed_db("k", 0, decode=lambda b: int(b.decode()))


def test_use_indexed_db_initial_load_and_transfer_codec_types() -> None:
    ts = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    payload = {"when": ts, "blob": b"\x01\x02", "tags": {"a", "b"}}
    raw_bytes = json.dumps(codec_encode(payload), separators=(",", ":")).encode("utf-8")

    port = FakeIndexedDBPort({"prefs": raw_bytes})
    scheduler = FakeAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("prefs", {})
            assert state.ready.value is False
            assert state.value.value == {}
            await scheduler.await_pending()
            assert state.ready.value is True
            assert state.value.value == payload
            assert state.error.value is None

    asyncio.run(_run())
    scope.dispose()


def test_use_indexed_db_early_user_write_wins_over_delayed_initial_get() -> None:
    stored = json.dumps(codec_encode({"count": 1})).encode("utf-8")
    port = _DelayedFakeIndexedDBPort({"prefs": stored})
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        port.get_gate = asyncio.Event()
        with scope:
            state = use_indexed_db("prefs", {"count": 0})
            await asyncio.sleep(0)
            state.value.value = {"count": 42}
            port.get_gate.set()
            await scheduler.await_pending()
            assert state.value.value == {"count": 42}
            assert state.ready.value is True
            persisted = await port.get("prefs")
            assert persisted is not None
            assert json.loads(persisted.decode("utf-8")) == {"count": 42}

    asyncio.run(_run())
    scope.dispose()


def test_use_indexed_db_burst_coalescing_writes_minimal_puts() -> None:
    port = _DelayedFakeIndexedDBPort()
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("counter", 0)
            await scheduler.await_pending()

            port.put_started = asyncio.Event()
            port.put_gate = asyncio.Event()

            state.value.value = 1
            await port.put_started.wait()
            for i in range(2, 11):
                state.value.value = i

            port.put_gate.set()
            await scheduler.await_pending()

            assert len(port.put_calls) <= 2
            persisted = await port.get("counter")
            assert persisted == b"10"

    asyncio.run(_run())
    scope.dispose()


def test_use_indexed_db_unmount_flushes_pending_and_detaches_listener() -> None:
    port = _DelayedFakeIndexedDBPort()
    captured: list[IndexedDBState[int]] = []

    @define_component()
    def IdbFlushComp(context: ComponentContext[None]):
        state = use_indexed_db("item", 0)
        captured.append(state)
        return html.DIV({}, "ok")

    async def _run() -> None:
        parent = DIScope()
        parent.provide(INDEXED_DB_PORT_KEY, port)
        with TestRenderer.render(IdbFlushComp, parent_scope=parent) as res:
            scheduler = res._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            state = captured[0]
            port.put_started = asyncio.Event()
            port.put_gate = asyncio.Event()
            state.value.value = 7
            drain_task = asyncio.create_task(scheduler.await_pending())
            await port.put_started.wait()
            state.value.value = 9

            res._instance._remove_element()
            state.value.value = 999

            port.put_gate.set()
            await drain_task
            await scheduler.await_pending()

        assert await port.get("item") == b"9"
        parent.dispose()

    asyncio.run(_run())


def test_use_indexed_db_manual_save_remove_and_reload() -> None:
    port = FakeIndexedDBPort()
    scheduler = FakeAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("doc", "init", auto_save=False)
            await scheduler.await_pending()
            state.value.value = "edited"
            await scheduler.await_pending()
            assert await port.get("doc") is None

            await state.save()
            assert await port.get("doc") == b'"edited"'

            await port.put("doc", b'"external"')
            await state.reload()
            assert state.value.value == "external"

            await state.remove()
            await scheduler.await_pending()
            assert state.value.value == "init"
            assert await port.get("doc") is None

    asyncio.run(_run())
    scope.dispose()


def test_use_indexed_db_corrupted_payload_and_quota_error() -> None:
    port = FakeIndexedDBPort({"bad": b"{not-json"}, quota_bytes=16)
    scheduler = FakeAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            bad_state = use_indexed_db("bad", "fallback")
            await scheduler.await_pending()
            assert bad_state.ready.value is True
            assert bad_state.value.value == "fallback"
            assert bad_state.error.value is not None

            quota_state = use_indexed_db("big", "")
            await scheduler.await_pending()
            quota_state.value.value = "x" * 100
            await scheduler.await_pending()
            assert isinstance(quota_state.error.value, StorageQuotaError)
            assert quota_state.saving.value is False

    asyncio.run(_run())
    scope.dispose()


def test_use_indexed_db_ssr_noop_and_non_render_scheduling() -> None:
    ssr_port = ServerIndexedDBPort()
    ssr_scheduler = FakeAsyncSchedulerPort()
    ssr_scope = DIScope()
    ssr_scope.provide(INDEXED_DB_PORT_KEY, ssr_port)
    ssr_scope.provide(ASYNC_SCHEDULER_PORT_KEY, ssr_scheduler)

    async def _run() -> None:
        with ssr_scope:
            ssr_state = use_indexed_db("k", lambda: [1, 2])
            assert ssr_state.ready.value is False
            assert ssr_state.value.value == [1, 2]
            assert len(ssr_scheduler._coroutines) == 0

        delayed_port = _DelayedFakeIndexedDBPort()
        delayed_port.get_gate = asyncio.Event()
        client_scheduler = _LiveAsyncSchedulerPort()
        client_scope = DIScope()
        client_scope.provide(INDEXED_DB_PORT_KEY, delayed_port)
        client_scope.provide(ASYNC_SCHEDULER_PORT_KEY, client_scheduler)
        with client_scope:
            client_state = use_indexed_db("k", "default")
            await client_scheduler.await_pending(only_render=True)
            assert client_state.ready.value is False
            delayed_port.get_gate.set()
            await client_scheduler.await_pending()
            assert client_state.ready.value is True
        client_scope.dispose()

    asyncio.run(_run())
    ssr_scope.dispose()


def test_use_indexed_db_custom_binary_codec() -> None:
    port = FakeIndexedDBPort()
    scheduler = FakeAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db(
                "raw",
                b"\x00",
                encode=lambda v: v,
                decode=lambda b: b,
            )
            await scheduler.await_pending()
            state.value.value = b"\xde\xad\xbe\xef"
            await scheduler.await_pending()
            assert await port.get("raw") == b"\xde\xad\xbe\xef"

    asyncio.run(_run())
    scope.dispose()


def test_get_indexed_db_port_raises_when_missing_in_scope() -> None:
    scope = DIScope()
    with scope, pytest.raises(WebComPyException):
        get_indexed_db_port()
    scope.dispose()


def test_use_indexed_db_warns_when_port_missing(caplog: pytest.LogCaptureFixture) -> None:
    scope = DIScope()
    with scope, caplog.at_level(logging.WARNING):
        state = use_indexed_db("missing-port", "default")
        assert state.value.value == "default"
        assert state.ready.value is False
    assert any("IndexedDBPort" in rec.message for rec in caplog.records)
    scope.dispose()


def test_use_indexed_db_fallback_scheduler_without_async_port() -> None:
    port = FakeIndexedDBPort({"k": json.dumps(codec_encode("from-db")).encode("utf-8")})
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "default")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            assert state.ready.value is True
            assert state.value.value == "from-db"
            state.value.value = "updated"
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            raw = await port.get("k")
            assert raw is not None
            assert b"updated" in raw

    asyncio.run(_run())
    scope.dispose()


def test_save_and_auto_save_serialize_writes() -> None:
    port = _DelayedFakeIndexedDBPort()
    port.put_gate = asyncio.Event()
    port.put_started = asyncio.Event()
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "init")
            await scheduler.await_pending()
            state.value.value = "v1"
            assert port.put_started is not None
            await port.put_started.wait()
            state.value.value = "v2"
            save_task = asyncio.create_task(state.save())
            await asyncio.sleep(0)
            assert port.put_gate is not None
            port.put_gate.set()
            await save_task
            await scheduler.await_pending()
            assert port.max_concurrent_puts == 1
            raw = await port.get("k")
            assert raw is not None
            assert b"v2" in raw

    asyncio.run(_run())
    scope.dispose()


def test_reload_flushes_pending_write_and_respects_concurrent_mutation() -> None:
    port = _DelayedFakeIndexedDBPort({"k": json.dumps(codec_encode("initial")).encode("utf-8")})
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "default")
            await scheduler.await_pending()
            assert state.value.value == "initial"

            port.put_gate = asyncio.Event()
            port.put_started = asyncio.Event()
            state.value.value = "flushed-write"
            await port.put_started.wait()
            reload_task = asyncio.create_task(state.reload())
            await asyncio.sleep(0)
            port.put_gate.set()
            await reload_task
            assert state.value.value == "flushed-write"

            port.put_gate = None
            port.put_started = None
            await port.put("k", json.dumps(codec_encode("from-storage")).encode("utf-8"))
            port.get_gate = asyncio.Event()
            port.get_started = asyncio.Event()
            reload_task2 = asyncio.create_task(state.reload())
            await port.get_started.wait()
            state.value.value = "user-wins"
            port.get_gate.set()
            await reload_task2
            assert state.value.value == "user-wins"
            await scheduler.await_pending()

    asyncio.run(_run())
    scope.dispose()


def test_manual_save_during_initial_load_prevents_stale_overwrite() -> None:
    port = _DelayedFakeIndexedDBPort({"k": json.dumps(codec_encode("old-from-db")).encode("utf-8")})
    port.get_gate = asyncio.Event()
    port.get_started = asyncio.Event()
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "default", auto_save=False)
            assert port.get_started is not None
            await port.get_started.wait()
            await state.save()
            assert port.get_gate is not None
            port.get_gate.set()
            await scheduler.await_pending()
            assert state.ready.value is True
            assert state.value.value == "default"
            raw = await port.get("k")
            assert raw is not None
            assert b"default" in raw

    asyncio.run(_run())
    scope.dispose()


def test_remove_respects_concurrent_mutation_during_delete() -> None:
    port = _DelayedFakeIndexedDBPort({"k": json.dumps(codec_encode("saved")).encode("utf-8")})
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "default")
            await scheduler.await_pending()
            assert state.value.value == "saved"

            port.delete_gate = asyncio.Event()
            port.delete_started = asyncio.Event()
            remove_task = asyncio.create_task(state.remove())
            await port.delete_started.wait()
            state.value.value = "newer-value"
            port.delete_gate.set()
            await remove_task
            await scheduler.await_pending()
            assert state.value.value == "newer-value"
            raw = await port.get("k")
            assert raw is not None
            assert b"newer-value" in raw

    asyncio.run(_run())
    scope.dispose()


def test_remove_during_in_flight_put_respects_subsequent_mutation() -> None:
    port = _DelayedFakeIndexedDBPort()
    scheduler = _LiveAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "default")
            await scheduler.await_pending()

            port.put_gate = asyncio.Event()
            port.put_started = asyncio.Event()
            state.value.value = "v1"
            await port.put_started.wait()
            remove_task = asyncio.create_task(state.remove())
            await asyncio.sleep(0)
            state.value.value = "v2"
            port.put_gate.set()
            await remove_task
            await scheduler.await_pending()
            assert state.value.value == "v2"
            raw = await port.get("k")
            assert raw is not None
            assert b"v2" in raw

    asyncio.run(_run())
    scope.dispose()


def test_fake_scheduler_save_without_drain_clears_stale_placeholder() -> None:
    port = FakeIndexedDBPort()
    scheduler = FakeAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(INDEXED_DB_PORT_KEY, port)
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)

    async def _run() -> None:
        with scope:
            state = use_indexed_db("k", "init")
            await scheduler.await_pending()
            state.value.value = "v1"
            await state.save()
            raw_v1 = await port.get("k")
            assert raw_v1 is not None
            assert b"v1" in raw_v1

            state.value.value = "v2"
            await scheduler.await_pending()
            raw_v2 = await port.get("k")
            assert raw_v2 is not None
            assert b"v2" in raw_v2

    asyncio.run(_run())
    scope.dispose()
