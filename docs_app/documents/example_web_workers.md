---
title: Web Worker Showcase
description: Live demo running Python in a background Pyodide Web Worker — typed Unary RPC offloading, streaming progress with cancellation, zero-copy binary transfer, and a responsive main thread — plus production CLI entrypoint wiring.
---

# Web Worker Showcase

This example runs real Python code in a background Pyodide Web Worker spawned from the demo below. A typed `Procedure` counts primes off the main thread, a `StreamingProcedure` streams progress that you can cancel mid-flight, and a `bytes` payload travels to the worker and back without base64 encoding. While the worker is busy, the main-thread counter keeps responding to clicks.

The demo declares `WebWorker("compute", script="/_demos/web_workers/worker.py")` and calls it through `use_worker()`. In a regular application built with the CLI you use `entrypoint=` instead and let WebComPy generate the worker script, as shown in [Production CLI entrypoint wiring](/documents/examples/web-workers#production-cli-entrypoint-wiring).

## What this demonstrates

- **Unary CPU offloading**: `count_primes = Procedure("compute.primes", PrimeParams, PrimeResult)` runs a deliberately simple trial-division loop inside the worker. Pick a larger limit and click `"Count primes"`, then click `"+1 on main thread"` while it runs — the counter updates immediately because the main thread is free.
- **Streaming progress with cancellation**: `stream_steps = StreamingProcedure("compute.stream_steps", StepParams, StepChunk)` yields one chunk every 250 ms. `"Cancel stream"` calls `close()` on the returned stream, which tells the worker to stop the async generator.
- **Zero-copy binary transfer**: `MaskJob.payload` is a `bytes` field. WebComPy moves it out of the JSON-RPC frame into a separate binary buffer, transfers it to the worker, and rebuilds it as `bytes` on the other side. The demo XORs the result again on the main thread to verify the round trip.
- **Shared, lazily spawned worker**: `use_worker(compute)` returns a `WorkerClient`, and the worker only starts on the first call. All three demos share one worker connection.

## How it works

The demo consists of two files:

- `app.py` (shown in the Code card above) runs on the main thread inside the demo iframe. It declares the same dataclasses and contracts as the worker, creates `WebWorker("compute", script=...)`, and renders the UI.
- `worker.py` runs inside the worker. It binds a handler to each contract with `@compute_worker.bind(...)` and starts the worker loop with `run_worker(compute_worker)`.

Both files declare their own copies of the contracts because each one is loaded as a single standalone script. Contracts match by method name and dataclass shape, so the copies interoperate over the worker channel. In a packaged application you define them once in a module and import it from both sides.

`worker.py` adds `"."` to `sys.path` before importing `webcompy` because the framework archive is unpacked into the worker's working directory. Its `if IS_WORKER:` guard keeps the module importable in regular CPython tests, where `TestRenderer` executes the same handlers in-process through `InProcessWorkerPort`.

Complete `worker.py`:

```python
import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

from webcompy.rpc import Procedure, StreamingProcedure
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker


@dataclass
class PrimeParams:
    limit: int


@dataclass
class PrimeResult:
    limit: int
    count: int
    largest: int
    duration_ms: int


@dataclass
class StepParams:
    steps: int
    delay_ms: int


@dataclass
class StepChunk:
    step: int
    total: int
    value: int


@dataclass
class MaskJob:
    payload: bytes
    mask: int


@dataclass
class MaskResult:
    payload: bytes
    length: int
    checksum: int


count_primes = Procedure("compute.primes", PrimeParams, PrimeResult)
stream_steps = StreamingProcedure("compute.stream_steps", StepParams, StepChunk)
xor_mask = Procedure("compute.xor_mask", MaskJob, MaskResult)

compute_worker = WebWorker("compute", script="/_demos/web_workers/worker.py")


def _is_prime(n: int) -> bool:
    if n < 4:
        return n >= 2
    if n % 2 == 0:
        return False
    return all(n % d for d in range(3, int(n**0.5) + 1, 2))


@compute_worker.bind(count_primes)
def _count_primes(params: PrimeParams) -> PrimeResult:
    started = time.perf_counter()
    count = 0
    largest = 0
    for n in range(2, params.limit + 1):
        if _is_prime(n):
            count += 1
            largest = n
    duration_ms = int((time.perf_counter() - started) * 1000)
    return PrimeResult(limit=params.limit, count=count, largest=largest, duration_ms=duration_ms)


@compute_worker.bind(stream_steps)
async def _stream_steps(params: StepParams) -> AsyncIterator[StepChunk]:
    total = 0
    for step in range(1, params.steps + 1):
        await asyncio.sleep(params.delay_ms / 1000)
        total += step * step
        yield StepChunk(step=step, total=params.steps, value=total)


@compute_worker.bind(xor_mask)
def _xor_mask(job: MaskJob) -> MaskResult:
    out = bytes(b ^ job.mask for b in job.payload)
    return MaskResult(payload=out, length=len(out), checksum=sum(out) % 65536)


if IS_WORKER:
    run_worker(compute_worker)
```

## Production CLI entrypoint wiring

In an application built and served by the CLI, keep the worker, its contracts, and its handlers in one module inside your package, and point `entrypoint=` at the exported `WebWorker`. Do not call `run_worker()` in that module:

```python
# my_app/workers.py
from dataclasses import dataclass

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker


@dataclass
class PrimeParams:
    limit: int


@dataclass
class PrimeResult:
    limit: int
    count: int
    largest: int
    duration_ms: int


count_primes = Procedure("compute.primes", PrimeParams, PrimeResult)

worker = WebWorker("compute", entrypoint="my_app.workers:worker")


@worker.bind(count_primes)
def _count_primes(params: PrimeParams) -> PrimeResult:
    ...
```

Register it on the app, and call it from components exactly like the demo does:

```python
# my_app/app.py
from webcompy.app import WebComPyApp

from my_app.workers import worker

app = WebComPyApp(root_component=Root, router=router)
app.workers.register(worker)
```

`webcompy start`, `webcompy generate`, and `webcompy prebuild` then generate `/_webcompy-worker/compute-<hash>.py`, which configures `sys.path` (when packaged as a `.zip` archive), imports `my_app.workers`, and calls `run_worker(worker)`. Every rendered page carries `<meta name="webcompy-workers">`, so `use_worker(worker)` finds the script without a hard-coded URL. Use an explicit `script=` only for standalone pages that the CLI does not build, like this demo.

When the handlers depend on heavy packages, split the contracts and the `WebWorker` declaration (imported by the UI) from the implementation module that `entrypoint=` points at, and declare the packages for that worker in `WebComPyBuildConfig.workers`. The [Matplotlib in Worker](/documents/examples/worker-matplotlib) example applies this idea to Matplotlib, and the [Web Workers](/documents/advanced/web-workers#4-split-contracts-from-a-heavy-worker-implementation-optional) guide walks through the layout.

## Next steps

- Read the full guide, including SSR behavior, PWA precaching, and pitfalls, in [Web Workers](/documents/advanced/web-workers).
- Keep a heavy scientific library off the main thread in [Matplotlib in Worker](/documents/examples/worker-matplotlib).
- Run the entire application inside a Pyodide App Worker paired with a MicroPython main thread in the [Hybrid Runtime Showcase](/documents/examples/hybrid-runtime).
- Design `Procedure` and `StreamingProcedure` contracts, `batch(...)`, and `notify(...)` in [RPC Contracts](/documents/advanced/rpc-contracts).
- See how `/_webcompy-worker/` scripts are served in each deployment mode in [Serving Modes](/documents/server/serving-modes).
- Test worker-backed components with `InProcessWorkerPort` in [Testing](/documents/server/testing).
