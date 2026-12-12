"""Per-RenderContext pooled Web Worker composable lifecycle."""

from __future__ import annotations

import warnings
from typing import Any

from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.ports._worker import WorkerPort
from webcompy.utils._environment import is_live_client
from webcompy.worker._client import WorkerClient, _WorkerSession
from webcompy.worker._definition import WebWorker

_SSR_WORKER_MSG = "webcompy worker: use_worker called during SSR; returning a closed no-op client"
_NO_PORT_WORKER_MSG = "webcompy worker: use_worker called with no WorkerPort; returning a closed client"


class _WorkerClientPool:
    """Per-RenderContext pool managing shared and dedicated worker sessions."""

    def __init__(self) -> None:
        self._shared: dict[str, list[Any]] = {}
        self._dedicated: set[_WorkerSession] = set()

    def acquire_shared(self, worker: WebWorker, port: WorkerPort) -> WorkerClient:
        key = worker.name
        entry = self._shared.get(key)
        if entry is not None:
            existing_worker: WebWorker = entry[0]
            existing_session: _WorkerSession = entry[1]
            if (existing_worker.script, existing_worker.entrypoint) != (worker.script, worker.entrypoint):
                raise ValueError(f"Conflicting WebWorker declarations registered for pooled worker name {key!r}")
            if not existing_session.is_closed:
                entry[2] += 1
                session = existing_session
            else:
                session = _WorkerSession(port=port, worker=worker)
                entry = [worker, session, 1]
                self._shared[key] = entry
        else:
            session = _WorkerSession(port=port, worker=worker)
            entry = [worker, session, 1]
            self._shared[key] = entry

        def _release_sync() -> None:
            cur = self._shared.get(key)
            if cur is None or cur[1] is not session:
                return
            cur[2] -= 1
            if cur[2] <= 0:
                self._shared.pop(key, None)
                session.close_sync()

        async def _release_async() -> None:
            cur = self._shared.get(key)
            if cur is None or cur[1] is not session:
                return
            cur[2] -= 1
            if cur[2] <= 0:
                self._shared.pop(key, None)
                await session.close()

        return WorkerClient._from_session(
            session,
            worker.rpc,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def acquire_dedicated(self, worker: WebWorker, port: WorkerPort) -> WorkerClient:
        session = _WorkerSession(port=port, worker=worker)
        self._dedicated.add(session)

        def _release_sync() -> None:
            self._dedicated.discard(session)
            session.close_sync()

        async def _release_async() -> None:
            self._dedicated.discard(session)
            await session.close()

        return WorkerClient._from_session(
            session,
            worker.rpc,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def dispose(self) -> None:
        """Close all shared and dedicated worker sessions owned by this pool."""
        shared_sessions = [entry[1] for entry in self._shared.values()]
        self._shared.clear()
        dedicated_sessions = list(self._dedicated)
        self._dedicated.clear()
        for session in shared_sessions + dedicated_sessions:
            session.close_sync()


def use_worker(worker: WebWorker, *, shared: bool = True) -> WorkerClient:
    """Acquire a :class:`WorkerClient` scoped to the active component lifecycle.

    Inside a live-client context (or under an in-process test port), resolves
    ``WORKER_PORT_KEY`` from the active ``RenderContext``. When ``shared=True``
    (default), sibling components in the same ``RenderContext`` share a single
    reference-counted worker connection until the last handle closes or the
    render context disposes. When ``shared=False``, a dedicated worker
    connection is opened for the caller and closed on component destruction.
    Outside live-client contexts with a no-op port (such as SSR), returns a
    closed non-spawning client handle.

    Args:
        worker: :class:`WebWorker` declaration to connect to.
        shared: Whether to share a pooled worker connection per
            ``RenderContext`` (default ``True``).

    Returns:
        A :class:`WorkerClient` transport bound to the worker.

    Raises:
        ValueError: If another ``WebWorker`` declaration with conflicting
            ``script`` or ``entrypoint`` is already pooled under the same name
            in this ``RenderContext``.

    """
    port = inject(WORKER_PORT_KEY, default=None)
    if port is None:
        warnings.warn(_NO_PORT_WORKER_MSG, UserWarning, stacklevel=2)
        return WorkerClient._ssr_handle(worker.rpc)
    if not is_live_client() and getattr(port, "noop", False):
        warnings.warn(_SSR_WORKER_MSG, UserWarning, stacklevel=2)
        return WorkerClient._ssr_handle(worker.rpc)

    pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
    if isinstance(pool, _WorkerClientPool):
        try:
            client = pool.acquire_shared(worker, port) if shared else pool.acquire_dedicated(worker, port)
        except ValueError:
            raise
    else:
        ephemeral = _WorkerClientPool()
        client = ephemeral.acquire_dedicated(worker, port)

    _register_before_destroy_chained(client._close_lease)
    return client
