# browser-dualrun: skip
"""Lifecycle, pooling, multi-context isolation, and SSR degradation tests for use_worker."""

from __future__ import annotations

import asyncio
import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pytest

from webcompy.components._generator import define_component
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.exception import WebComPyException
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.rpc import Procedure, RpcError
from webcompy.worker import WebWorker, WorkerServer, use_worker
from webcompy_testing import TestRenderer, create_test_app


@dataclass
class _SquareParams:
    value: int


_SQUARE = Procedure("square", _SquareParams, int)


def _square_worker(name: str = "math", script: str | None = "/w.py") -> WebWorker:
    w = WebWorker(name, script=script)

    @w.bind(_SQUARE)
    def _square(p: _SquareParams) -> int:
        return p.value * p.value

    return w


class _StubLoopbackConnection(WorkerConnection):
    def __init__(self, port: _StubWorkerPort, worker: WorkerDescriptor) -> None:
        self._port = port
        self.worker_name = worker.name
        self._ready = True
        self._closed = False
        self._on_message: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error: Callable[[Exception], None] | None = None
        resolved = port.workers_by_name[worker.name]
        self._server = WorkerServer(
            resolved,
            self._deliver,
            task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
        )

    @property
    def ready(self) -> bool:
        return self._ready and not self._closed

    def _deliver(self, raw: str, bufs: tuple[bytes, ...]) -> None:
        if not self._closed and self._on_message is not None:
            self._on_message(raw, bufs)

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        if not self.ready:
            raise WebComPyException("closed")
        asyncio.get_running_loop().call_soon(self._server.handle_message, payload, tuple(buffers))

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        self._on_message = callback

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        self._on_error = callback

    def _close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._ready = False
        self._server.close()
        self._port.closed_count += 1

    async def close(self) -> None:
        self._close_sync()


class _StubWorkerPort(WorkerPort):
    def __init__(self, *workers: WebWorker) -> None:
        self.workers_by_name = {w.name: w for w in workers}
        self.spawn_calls: list[str] = []
        self.closed_count = 0

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        self.spawn_calls.append(worker.name)
        return _StubLoopbackConnection(self, worker)


@define_component("ssr-worker-root")
def _SsrRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({}, "root")


@pytest.mark.asyncio
async def test_shared_use_worker_shares_single_connection_across_siblings_until_last_release() -> None:
    worker = _square_worker()
    stub_port = _StubWorkerPort(worker)
    app = create_test_app(root_component=_SsrRoot)
    ctx = app.create_render_context()
    ctx.provide(WORKER_PORT_KEY, stub_port)
    try:
        c1 = use_worker(worker, shared=True)
        c2 = use_worker(worker, shared=True)
        assert c1 is not c2

        r1 = await _SQUARE(c1, _SquareParams(4))
        r2 = await _SQUARE(c2, _SquareParams(5))
        assert (r1, r2) == (16, 25)
        assert stub_port.spawn_calls == ["math"]

        await c1.close()
        assert c1.closed is True
        assert stub_port.closed_count == 0
        # Remaining sibling continues using the shared session.
        assert await _SQUARE(c2, _SquareParams(6)) == 36

        await c2.close()
        assert stub_port.closed_count == 1
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_dedicated_use_worker_opens_isolated_connections_and_rejects_name_conflict() -> None:
    worker = _square_worker("solo", "/solo.py")
    other = _square_worker("solo", "/different.py")
    stub_port = _StubWorkerPort(worker)
    app = create_test_app(root_component=_SsrRoot)
    ctx = app.create_render_context()
    ctx.provide(WORKER_PORT_KEY, stub_port)
    try:
        d1 = use_worker(worker, shared=False)
        d2 = use_worker(worker, shared=False)
        assert await _SQUARE(d1, _SquareParams(2)) == 4
        assert await _SQUARE(d2, _SquareParams(3)) == 9
        assert stub_port.spawn_calls == ["solo", "solo"]

        await d1.close()
        assert stub_port.closed_count == 1

        use_worker(worker, shared=True)
        with pytest.raises(ValueError, match="Conflicting WebWorker declarations"):
            use_worker(other, shared=True)
    finally:
        ctx.dispose()
    assert stub_port.closed_count == 2


@pytest.mark.asyncio
async def test_render_context_isolation_and_dispose_materialized_only() -> None:
    worker = _square_worker()
    stub1 = _StubWorkerPort(worker)
    stub2 = _StubWorkerPort(worker)
    app = create_test_app(root_component=_SsrRoot)

    # Context that never uses use_worker skips pool materialization on dispose.
    unused_ctx = app.create_render_context()
    raw_provider = unused_ctx._di_scope._providers[_WORKER_CLIENT_POOL_KEY]  # type: ignore[union-attr]
    assert callable(raw_provider)
    unused_ctx.dispose()

    ctx1 = app.create_render_context()
    ctx1.provide(WORKER_PORT_KEY, stub1)
    c1 = use_worker(worker, shared=True)
    assert await _SQUARE(c1, _SquareParams(7)) == 49

    ctx2 = app.create_render_context()
    ctx2.provide(WORKER_PORT_KEY, stub2)
    c2 = use_worker(worker, shared=True)
    assert await _SQUARE(c2, _SquareParams(8)) == 64

    assert stub1.spawn_calls == ["math"]
    assert stub2.spawn_calls == ["math"]

    ctx1.dispose()
    assert stub1.closed_count == 1
    assert stub2.closed_count == 0
    assert await _SQUARE(c2, _SquareParams(9)) == 81

    ctx2.dispose()
    assert stub2.closed_count == 1


@pytest.mark.asyncio
async def test_ssr_degrades_safely_without_spawning() -> None:
    worker = _square_worker()
    app = create_test_app(root_component=_SsrRoot)
    ctx = app.create_render_context()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            client = use_worker(worker)
        assert client.closed is True
        assert any("SSR" in str(w.message) for w in caught)
        assert callable(ctx._di_scope._providers[_WORKER_CLIENT_POOL_KEY])  # type: ignore[union-attr]

        with pytest.raises(RpcError, match="SSR"):
            await _SQUARE(client, _SquareParams(3))
        stream = client.stream("any", _SquareParams(1))
        items = [x async for x in stream]
        assert items == []
    finally:
        ctx.dispose()


def test_component_before_destroy_hook_releases_pooled_lease() -> None:
    worker = _square_worker()
    stub = _StubWorkerPort(worker)
    clients = []

    @define_component("worker-user")
    def WorkerUser(context):
        from webcompy.elements import raw as html

        clients.append(use_worker(worker, shared=True))
        return html.DIV({}, "child")

    from webcompy.di._scope import DIScope

    parent = DIScope()
    parent.provide(WORKER_PORT_KEY, stub)
    from webcompy.worker._composable import _WorkerClientPool

    pool = _WorkerClientPool()
    parent.provide(_WORKER_CLIENT_POOL_KEY, pool)
    clients.clear()

    rendered = TestRenderer.render(WorkerUser, parent_scope=parent)
    try:
        assert len(clients) == 1
        assert clients[0].closed is False

        async def _use_and_close() -> int:
            return await _SQUARE(clients[0], _SquareParams(11))

        assert asyncio.run(_use_and_close()) == 121
        assert stub.spawn_calls == ["math"]
        assert stub.closed_count == 0

        rendered._instance._remove_element()
        assert clients[0].closed is True
        assert stub.closed_count == 1
    finally:
        rendered.close()
        parent.dispose()
