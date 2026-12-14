---
title: Hybrid Runtime Showcase
description: Live interactive showcase running MicroPython on the main thread paired with a Dedicated Pyodide App Worker, P2P Compute Worker, StoragePort, and async layout measurement.
---

# Hybrid Runtime Showcase (Experimental)

This live demo boots inside an isolated iframe using the experimental `runtime_mode="micropython-worker"` topology: a lightweight MicroPython `v1.28+` renderer (`<script type="mpy">`) owns the iframe main thread while the full WebComPy application runs inside a Dedicated Pyodide App Worker (`WorkerAppRenderContext`), communicating with a peer Pyodide Compute Worker over a direct `MessageChannel`.

## What this demo demonstrates

- **Live runtime telemetry**: Inspects `IS_WORKER` and `is_live_client()` inside the App Worker while the MicroPython renderer patches the DOM.
- **App Worker + P2P Compute Worker**: Clicking **Run Worker Pipeline** dispatches a Monte Carlo pi estimation RPC to the `"hybrid-compute"` worker over a main-thread-brokered P2P `MessageChannel` while **UI Ping** stays responsive on the main thread.
- **Async layout measurement**: Clicking **Measure Telemetry Card** calls `await card_ref.get_bounding_client_rect()` across the worker boundary to read live `BoundingClientRect` geometry.
- **StoragePort persistence**: Edits to the notes field persist through `use_local_storage("wc-hybrid-notes", ...)` via `RemoteStoragePort`.

## Compute worker (`worker.py`)

```python
import random
import time
from dataclasses import dataclass

from webcompy.rpc import Procedure
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker


@dataclass
class MonteCarloParams:
    samples: int
    seed: int = 42


@dataclass
class MonteCarloResult:
    samples: int
    inside: int
    pi_estimate: float
    duration_ms: int


estimate_pi = Procedure("hybrid.estimate_pi", MonteCarloParams, MonteCarloResult)
hybrid_compute = WebWorker("hybrid-compute", script="/_demos/hybrid_runtime/worker.py")


@hybrid_compute.bind(estimate_pi)
def _estimate_pi(params: MonteCarloParams) -> MonteCarloResult:
    started = time.perf_counter()
    rng = random.Random(params.seed)
    inside = sum(1 for _ in range(params.samples) if rng.random() ** 2 + rng.random() ** 2 <= 1.0)
    duration_ms = int((time.perf_counter() - started) * 1000)
    return MonteCarloResult(
        samples=params.samples,
        inside=inside,
        pi_estimate=round(4.0 * inside / max(params.samples, 1), 5),
        duration_ms=duration_ms,
    )


if IS_WORKER:
    run_worker(hybrid_compute)
```

## Enabling Hybrid Runtime in your app

In a CLI-managed application, opt in via `webcompy_config.py` (no manual `wc-manifest` or `standard.html` wiring is required):

```python
import my_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    standalone=True,
    wheel_mode="split",
    runtime_mode="micropython-worker",
)
```

## Next steps

- Read the complete architectural guide in [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime).
- Compare with standalone background workers in [Web Worker Showcase](/documents/examples/web-workers) and [Matplotlib in Worker](/documents/examples/worker-matplotlib).
- Review hybrid build artifacts and cache headers in [Serving Modes](/documents/server/serving-modes).
- Test hybrid apps without a browser using `InMemoryRemoteTransport`, `FakeStoragePort`, and `InProcessWorkerPort` in [Testing](/documents/server/testing).
