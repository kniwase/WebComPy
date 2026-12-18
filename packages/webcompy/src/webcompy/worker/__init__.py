"""Web Worker runtime, declarations, client transport, and composables."""

from __future__ import annotations

from webcompy.worker._client import WorkerClient
from webcompy.worker._composable import use_worker, use_worker_executor
from webcompy.worker._definition import WebWorker, WorkerRegistry
from webcompy.worker._executor import (
    WorkerExecutionError,
    WorkerFuture,
    WorkerPoolExecutor,
    as_completed,
    leaf_worker_guard,
)
from webcompy.worker._peer import inject_worker_peer
from webcompy.worker._runtime import WorkerServer, run_worker

__all__ = [
    "WebWorker",
    "WorkerClient",
    "WorkerExecutionError",
    "WorkerFuture",
    "WorkerPoolExecutor",
    "WorkerRegistry",
    "WorkerServer",
    "as_completed",
    "inject_worker_peer",
    "leaf_worker_guard",
    "run_worker",
    "use_worker",
    "use_worker_executor",
]
