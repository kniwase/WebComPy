"""Tests for WebWorker declarations, WorkerRegistry, WebComPyApp.workers, and RPC hooks."""

from __future__ import annotations

import asyncio
import json
import pathlib
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest

import webcompy
from webcompy import WebWorker, WorkerRegistry
from webcompy.exception import WebComPyException
from webcompy.rpc import Procedure, RpcError, StreamingProcedure, Subscription, batch, notify

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent.parent


@dataclass
class _NumParams:
    x: int


@pytest.mark.spec("TEST-WORKER-001")
def test_webworker_bind_supports_procedure_and_streaming_and_rejects_subscription() -> None:
    worker = WebWorker("compute", script="/workers/compute.py", entrypoint="app.workers.compute")
    assert worker.name == "compute"
    assert worker.script == "/workers/compute.py"
    assert worker.entrypoint == "app.workers.compute"

    double = Procedure("double", _NumParams, int)
    stream_nums = StreamingProcedure("stream_nums", _NumParams, int)
    sub = Subscription("events", _NumParams, int)

    @worker.bind(double)
    def _double(p: _NumParams) -> int:
        return p.x * 2

    def _stream(p: _NumParams) -> Iterator[int]:
        yield from range(p.x)

    worker.bind(stream_nums, _stream)

    assert worker.rpc.get("double") is not None
    assert worker.rpc.get("stream_nums") is not None

    with pytest.raises(WebComPyException, match="Subscriptions are not supported"):
        worker.bind(sub)
    with pytest.raises(WebComPyException, match="Subscriptions are not supported"):
        worker.bind(sub, lambda p: p)  # type: ignore[arg-type]


@pytest.mark.spec("TEST-WORKER-001")
def test_webworker_and_registry_validation() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        WebWorker("")
    with pytest.raises(ValueError, match="non-empty"):
        WebWorker("   ")

    default_worker = WebWorker("default-cfg")
    assert default_worker.inherit_config is True

    replace_worker = WebWorker("replace-cfg", config={"packages": ["numpy"]}, inherit_config=False)
    assert replace_worker.inherit_config is False

    for invalid_inherit in (1, 0, "yes", None):
        with pytest.raises(TypeError, match="inherit_config"):
            WebWorker("bad-inherit", inherit_config=invalid_inherit)  # type: ignore[arg-type]

    registry = WorkerRegistry()
    w1 = WebWorker("a")
    w2 = WebWorker("a")
    assert registry.register(w1) is w1
    assert "a" in registry
    assert registry.get("a") is w1
    assert registry.get("missing") is None
    assert registry.names() == ("a",)
    assert list(registry) == [w1]
    assert len(registry) == 1

    with pytest.raises(ValueError, match="already registered"):
        registry.register(w2)


@pytest.mark.spec("TEST-WORKER-010")
def test_webcompy_reexports_and_app_workers_are_lazy() -> None:
    assert webcompy.WebWorker is WebWorker
    assert webcompy.WorkerRegistry is WorkerRegistry

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "\n".join(
                [
                    "import json, sys",
                    "from webcompy.app import WebComPyApp, WebComPyAppConfig",
                    "from webcompy.components import define_component",
                    "@define_component('lazy-worker-root')",
                    "def LazyWorkerRoot(ctx):",
                    "    from webcompy.elements import html",
                    "    return html.DIV({}, 'ok')",
                    "app = WebComPyApp(root_component=LazyWorkerRoot, config=WebComPyAppConfig())",
                    "mod_before = 'webcompy.worker' in sys.modules",
                    "reg = app.workers",
                    "mod_after = 'webcompy.worker' in sys.modules",
                    "same = app.workers is reg",
                    "print(json.dumps({'mod_before': mod_before, 'mod_after': mod_after, 'same': same, 'type': type(reg).__name__}))",
                ]
            ),
        ],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout.strip())
    assert data == {
        "mod_before": False,
        "mod_after": True,
        "same": True,
        "type": "WorkerRegistry",
    }


@pytest.mark.spec("TEST-WORKER-002")
def test_batch_and_notify_delegate_to_custom_hooks_without_di_scope() -> None:
    recorded_batches: list[tuple[tuple[Any, ...], bool]] = []
    recorded_notifies: list[tuple[Any, ...]] = []
    expected_by_call_id: dict[int, int] = {}

    class _HookTransport:
        async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
            return params

        async def notify(self, method: str, params: Any = None) -> None:
            return None

        def stream(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
            raise RpcError(-32000, "stream")

        def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any:
            raise RpcError(-32000, "subscribe")

        async def _dispatch_batch(
            self,
            calls: tuple[Any, ...],
            *,
            return_exceptions: bool = False,
        ) -> tuple[Any, ...]:
            recorded_batches.append((calls, return_exceptions))
            return tuple(expected_by_call_id[id(c)] for c in calls)

        async def _dispatch_notify(self, calls: tuple[Any, ...]) -> None:
            recorded_notifies.append(calls)

    t = _HookTransport()
    p = Procedure("mul", _NumParams, int)

    batch_call_1 = p(t, _NumParams(2))
    batch_call_2 = p(t, _NumParams(3))
    expected_by_call_id[id(batch_call_1)] = 20
    expected_by_call_id[id(batch_call_2)] = 30

    res = asyncio.run(batch(batch_call_1, batch_call_2, return_exceptions=True))
    assert res == (20, 30)
    assert len(recorded_batches) == 1
    assert [id(c) for c in recorded_batches[0][0]] == [id(batch_call_1), id(batch_call_2)]
    assert recorded_batches[0][1] is True

    asyncio.run(notify(p(t, _NumParams(4)), p(t, _NumParams(5))))
    assert len(recorded_notifies) == 1
    assert len(recorded_notifies[0]) == 2
