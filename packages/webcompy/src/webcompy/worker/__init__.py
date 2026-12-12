"""Web Worker runtime, declarations, client transport, and composables."""

from __future__ import annotations

from webcompy.worker._client import WorkerClient
from webcompy.worker._composable import use_worker
from webcompy.worker._definition import WebWorker, WorkerRegistry
from webcompy.worker._peer import inject_worker_peer
from webcompy.worker._runtime import WorkerServer, run_worker

__all__ = [
    "WebWorker",
    "WorkerClient",
    "WorkerRegistry",
    "WorkerServer",
    "inject_worker_peer",
    "run_worker",
    "use_worker",
]
