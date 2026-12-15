from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from webcompy.app import WebComPyApp
from webcompy.app._worker_context import WorkerAppRenderContext
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.ports import INDEXED_DB_PORT_KEY, StorageQuotaError
from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort
from webcompy.ports._remote import InMemoryRemoteTransport
from webcompy.worker import WebWorker, WorkerServer
from webcompy_server._context import ServerRenderContext
from webcompy_server.ports import ServerIndexedDBPort
from webcompy_testing import FakeIndexedDBPort, InProcessWorkerPort, TestRenderer


def test_fake_indexed_db_port_crud_and_prefix() -> None:
    async def _run() -> None:
        port = FakeIndexedDBPort({"init:1": b"\x00\x01"})
        assert await port.get("init:1") == b"\x00\x01"
        assert await port.get("missing") is None

        await port.put("ds:a", bytearray(b"\x00\xff\x10"))
        await port.put("ds:b", memoryview(b"123"))
        await port.put("other:c", b"999")

        assert await port.get("ds:a") == b"\x00\xff\x10"
        assert await port.get("ds:b") == b"123"
        assert await port.keys() == ["ds:a", "ds:b", "init:1", "other:c"]
        assert await port.keys(prefix="ds:") == ["ds:a", "ds:b"]

        await port.delete("ds:b")
        assert await port.get("ds:b") is None

        await port.clear(prefix="ds:")
        assert await port.keys() == ["init:1", "other:c"]

        await port.clear()
        assert await port.keys() == []

        assert port.closed is False
        port.close()
        assert port.closed is True

    asyncio.run(_run())


def test_fake_indexed_db_port_quota_enforcement() -> None:
    async def _run() -> None:
        port = FakeIndexedDBPort({"a": b"12345"}, quota_bytes=8)
        await port.put("b", b"678")
        assert await port.get("b") == b"678"

        await port.put("a", b"12")
        assert await port.get("a") == b"12"

        with pytest.raises(StorageQuotaError):
            await port.put("c", b"1234")
        assert await port.get("c") is None
        assert await port.get("a") == b"12"
        assert await port.get("b") == b"678"

    asyncio.run(_run())


def test_server_indexed_db_port_noop() -> None:
    async def _run() -> None:
        port = ServerIndexedDBPort()
        assert port.noop is True
        assert await port.get("k") is None
        assert await port.keys() == []
        await port.put("k", b"abc")
        await port.delete("k")
        await port.clear()
        port.close()
        assert await port.get("k") is None

    asyncio.run(_run())


def test_browser_indexed_db_port_rejects_cpython() -> None:
    with pytest.raises(WebComPyException):
        BrowserIndexedDBPort()


def test_server_render_context_lazy_indexed_db_provisioning() -> None:
    @define_component()
    def RootApp(context: ComponentContext[None]):
        return html.DIV({}, "ok")

    app = WebComPyApp(root_component=RootApp)
    ctx = ServerRenderContext(app)
    try:
        provider = ctx.di_scope._providers.get(INDEXED_DB_PORT_KEY)
        assert callable(provider)
        port = ctx.di_scope.inject(INDEXED_DB_PORT_KEY)
        assert isinstance(port, ServerIndexedDBPort)
        assert port.noop is True
    finally:
        ctx.dispose()


def test_worker_app_render_context_lazy_indexed_db_and_disposal() -> None:
    @define_component()
    def RootApp(context: ComponentContext[None]):
        return html.DIV({}, "ok")

    app = WebComPyApp(root_component=RootApp)
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport, boot_payload={"body": {"tag": "div", "attrs": {}, "children": []}})
    try:
        provider = ctx.di_scope._providers.get(INDEXED_DB_PORT_KEY)
        assert callable(provider)
    finally:
        ctx.dispose()


def test_render_context_dispose_closes_materialized_indexed_db_port() -> None:
    @define_component()
    def RootApp(context: ComponentContext[None]):
        return html.DIV({}, "ok")

    app = WebComPyApp(root_component=RootApp)
    ctx = ServerRenderContext(app)
    fake = FakeIndexedDBPort()
    ctx.di_scope.provide(INDEXED_DB_PORT_KEY, fake)
    ctx.dispose()
    assert fake.closed is True


@dataclass
class _WriteSnapParams:
    key: str
    data: bytes


def test_test_renderer_and_in_process_worker_share_fake_indexed_db_port() -> None:
    from webcompy.di import inject
    from webcompy.rpc import Procedure
    from webcompy.worker import WorkerClient

    write_snap_proc = Procedure("write_snap", _WriteSnapParams, bool)
    worker = WebWorker("idb-test")

    @worker.bind(write_snap_proc)
    async def write_snap(p: _WriteSnapParams) -> bool:
        port = inject(INDEXED_DB_PORT_KEY)
        await port.put(p.key, p.data)
        return True

    @define_component()
    def WorkerIdbComp(context: ComponentContext[None]):
        return html.DIV({}, "worker-idb")

    with TestRenderer.render(WorkerIdbComp) as res:
        idb_port = res.indexed_db_port
        assert isinstance(idb_port, FakeIndexedDBPort)
        worker_port = res.worker_port
        assert isinstance(worker_port, InProcessWorkerPort)
        worker_port.register(worker)

        server = WorkerServer(worker, parent_scope=res._scope)
        assert server.di_scope.inject(INDEXED_DB_PORT_KEY) is idb_port

        async def _call() -> None:
            conn = await worker_port.spawn(worker)
            client = WorkerClient(conn)
            try:
                ok = await client.call("write_snap", {"key": "snap", "data": b"sqlite-bytes"})
                assert ok is True
                assert await idb_port.get("snap") == b"sqlite-bytes"
            finally:
                await conn.close()
                server.close()

        asyncio.run(_call())

    assert idb_port.closed is True
