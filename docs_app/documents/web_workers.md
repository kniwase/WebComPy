---
title: Web Workers
description: Offload CPU-heavy Python to background PyScript Web Workers with WebWorker, typed RPC contracts, use_worker(), zero-copy binary transfers, CLI-generated worker bootstrap scripts, and browserless testing with InProcessWorkerPort.
---

# Web Workers

`webcompy.worker` runs Python code in a dedicated background PyScript Web Worker and talks to it through the same typed RPC contracts (`Procedure`, `StreamingProcedure`) you already use for server RPC. The main thread stays responsive while the worker crunches numbers, parses files, or transforms binary data.

You declare a `WebWorker`, bind handler functions to contracts, register the worker on your app, and call it from components through `use_worker()`. The CLI generates the worker bootstrap script for you, serves it under `/_webcompy-worker/`, and wires the worker metadata into every rendered page, so the same code works on the dev server, the production server, prebuilt deployments, and static exports.

## When to use

- **CPU-bound Python work in the browser** — number crunching, parsing, compression, or simulations that would otherwise freeze rendering and input handling on the main thread.
- **Large binary payloads** — `bytes` and `bytearray` fields (plus `memoryview` values in untyped containers or `bytes`-typed fields) are moved to the worker as transferable buffers instead of being serialized into JSON text.
- **Long-running progress reporting** — `StreamingProcedure` handlers stream incremental results back to the UI and can be cancelled from the main thread.
- **Not for server work** — when data lives on the server or needs secrets, call the server with [RPC Contracts](/documents/advanced/rpc-contracts) instead. A worker runs on the user's device and has no DOM access.

## Setup

### 1. Define contracts and bind handlers

Put the worker declaration, its contracts, and the handler implementations in a regular module of your application package. The `entrypoint` uses `"<module>:<attr>"` notation and points at the exported `WebWorker` instance itself:

```python
# my_app/workers.py
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from webcompy.rpc import Procedure, StreamingProcedure
from webcompy.worker import WebWorker


@dataclass
class PrimeParams:
    limit: int


@dataclass
class PrimeResult:
    count: int
    largest: int


@dataclass
class ProgressParams:
    steps: int


@dataclass
class ProgressChunk:
    step: int
    total: int


count_primes = Procedure("compute.count_primes", PrimeParams, PrimeResult)
progress = StreamingProcedure("compute.progress", ProgressParams, ProgressChunk)

worker = WebWorker("compute", entrypoint="my_app.workers:worker")


@worker.bind(count_primes)
def _count_primes(params: PrimeParams) -> PrimeResult:
    sieve = bytearray([1]) * (params.limit + 1)
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(params.limit**0.5) + 1):
        if sieve[i]:
            sieve[i * i :: i] = bytearray(len(sieve[i * i :: i]))
    primes = [i for i, flag in enumerate(sieve) if flag]
    return PrimeResult(count=len(primes), largest=primes[-1] if primes else 0)


@worker.bind(progress)
async def _progress(params: ProgressParams) -> AsyncIterator[ProgressChunk]:
    for step in range(1, params.steps + 1):
        yield ProgressChunk(step=step, total=params.steps)
```

Do **not** call `run_worker(worker)` in this module. The CLI-generated bootstrap script imports `my_app.workers`, configures `sys.path` for your packaged application, and calls `run_worker(worker)` inside the worker for you. Because the module has no import-time side effects, the main thread and the server can import the same contracts safely.

### 2. Register the worker on the app

```python
# my_app/app.py
from webcompy.app import WebComPyApp

from my_app.workers import worker

app = WebComPyApp(root_component=Root, router=router)
app.workers.register(worker)
```

Registration is what lets `webcompy start`, `webcompy generate`, and `webcompy prebuild` find the worker, validate its `entrypoint`, and emit `/_webcompy-worker/{slug}-{hash8}.py`. Worker names must be unique within one app.

### 3. Call the worker from a component

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.signal import use_state
from webcompy.worker import use_worker

from my_app.workers import PrimeParams, count_primes, worker


@define_component()
def PrimeCounter(context: ComponentContext[None]):
    client = use_worker(worker)
    summary = use_state(lambda: "Not started")

    async def on_click(_event) -> None:
        summary.value = "Counting..."
        result = await count_primes(client, PrimeParams(limit=200_000))
        summary.value = f"{result.count} primes, largest {result.largest}"

    return html.DIV(
        {},
        html.BUTTON({"type": "button", "@click": on_click}, "Count primes"),
        html.P({}, summary),
    )
```

`use_worker()` returns a `WorkerClient`. The worker is spawned lazily on the first call, so pages that never call it pay no worker startup cost. With the default `shared=True`, every component in the same render context shares one reference-counted connection, which closes when the last component using it is destroyed.

## Recipes

### Stream progress and cancel early

A `StreamingProcedure` call returns an async iterator. Call `close()` on it to cancel the generator inside the worker:

```python
from my_app.workers import ProgressParams, progress

stream = progress(client, ProgressParams(steps=100))
async for chunk in stream:
    status.value = f"{chunk.step}/{chunk.total}"
    if cancel_requested.value:
        stream.close()
        break
```

The worker receives the cancellation and stops the handler's generator (a `finally:` block in the handler runs), so no further chunks are produced.

### Batch calls and fire-and-forget notifications

`batch(...)` and `notify(...)` from `webcompy.rpc` work with worker clients exactly as they do over HTTP:

```python
from webcompy.rpc import batch, notify

small, large = await batch(
    count_primes(client, PrimeParams(limit=1_000)),
    count_primes(client, PrimeParams(limit=100_000)),
)
await notify(record_event(client, EventParams(name="primes-counted")))
```

All calls in one `batch(...)` or `notify(...)` must target the same client.

### Send binary data without base64

Dataclass fields typed as `bytes` or `bytearray` are moved out of the JSON-RPC text frame into separate binary buffers, transferred to the worker zero-copy, and rebuilt with their original types on the other side:

```python
@dataclass
class MaskJob:
    payload: bytes
    mask: int


@dataclass
class MaskResult:
    payload: bytes
    length: int


xor_mask = Procedure("compute.xor_mask", MaskJob, MaskResult)


@worker.bind(xor_mask)
def _xor_mask(job: MaskJob) -> MaskResult:
    out = bytes(b ^ job.mask for b in job.payload)
    return MaskResult(payload=out, length=len(out))
```

No `bytes` or `bytearray` field ever goes through base64, so large images or archives stay cheap to send. Schema deserialization reconstructs fields as `bytes` or `bytearray` (never `memoryview`), so declare dataclass fields as `bytes` or `bytearray` — any `memoryview` value passed into a `bytes`-typed field or untyped container is packed as a binary buffer and arrives as `bytes`.

### Use a dedicated worker per component

Pass `shared=False` when a component needs its own isolated worker (for example, to run an independent long job that should be terminated together with the component):

```python
client = use_worker(worker, shared=False)
```

A dedicated worker is terminated when its component is destroyed.

### Point at a hand-written worker script

For standalone pages that are not built by the CLI (for example, a plain HTML page loading your app with PyScript), set `script=` to a worker file you serve yourself. That file must import its handlers and call `run_worker(...)` itself, guarded by `IS_WORKER`:

```python
# /static/workers/compute.py
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker

compute_worker = WebWorker("compute", script="/static/workers/compute.py")
# ... bind handlers here ...

if IS_WORKER:
    run_worker(compute_worker)
```

On the main thread, declare `WebWorker("compute", script="/static/workers/compute.py")` with the same contracts. Workers with an explicit `script=` are not rewritten by the CLI. If the page loads WebComPy from a `.zip` archive mapped with PyScript `files` (`"./*"`), add `"."` to `sys.path` at the top of the worker script before importing `webcompy`, as the generated bootstrap does. The [Web Worker Showcase](/documents/examples/web-workers) example uses this approach because its demo runs inside an isolated iframe.

## Behavior notes

- **Generated bootstrap scripts**: For every registered worker without an explicit `script=`, the CLI writes `/_webcompy-worker/{slug}-{hash8}.py`. The file name contains a content hash, so it changes only when the bootstrap changes, which keeps it safe to cache. The dev and production servers serve these files at `/_webcompy-worker/` (respecting `base_url`), `webcompy generate` writes them into the output directory, and `webcompy prebuild` records them in `PrebuildManifest.worker_scripts`. See [Serving Modes](/documents/server/serving-modes).
- **Worker metadata in HTML**: When an app registers at least one entrypoint-backed worker, rendered pages contain `<meta name="webcompy-workers">` mapping worker names to generated script URLs, and `BrowserWorkerPort.spawn()` reads that tag when `use_worker()` connects without an explicit `script=`. Apps with no registered workers (or only explicit `script=` workers) emit neither the tag nor any `/_webcompy-worker/` files.
- **Inherited PyScript configuration**: By default (`inherit_config=True`), a worker inherits the page's PyScript configuration (interpreter, lock file, packages, and archives) with URLs resolved against the page origin, then layers any per-worker `<meta name="webcompy-worker-configs">` metadata and the explicit `WebWorker(..., config=...)` mapping on top (`files` and sub-mappings such as `js_modules` shallow-merge, `packages` are ordered-deduplicated and omitted when empty, and explicit `None` values clear inherited entries). The worker therefore imports your application package from the same bundle as the main thread without extra downloads while extending worker settings. Pass `inherit_config=False` when you need `config=` to replace the inherited configuration completely.
- **No cross-origin isolation required**: Workers run with `sync_main_only` enabled and communicate over a `MessageChannel`, so you do not need `Cross-Origin-Opener-Policy` or `Cross-Origin-Embedder-Policy` headers.
- **Environment flags**: Inside a worker, `webcompy.utils.IS_WORKER` and `IS_EMSCRIPTEN` are `True`, while `ENVIRONMENT` is `"other"` (only the main browser thread reports `"pyscript"`). `webcompy.logging` writes to the browser console from both the main thread and workers.
- **Server rendering**: During SSR and `webcompy generate`, the worker port is the `ServerWorkerPort` no-op. `use_worker()` returns a closed placeholder client and emits a warning: awaiting `Procedure`, `batch(...)`, `notify(...)`, or `connect()` on it raises `RpcError`, while calling a `StreamingProcedure` returns an already-closed empty `RpcStream`. Call workers from event handlers or other client-side code paths, not while rendering on the server.
- **PWA precaching**: With [Progressive Web App](/documents/advanced/pwa) support enabled and `precache="auto"`, the generated `_webcompy-worker/` scripts are part of the build output and are precached like any other asset.
- **Failures**: If the worker crashes or fails to start, pending calls fail with `RpcError` and the client is closed. A later `use_worker()` call from a newly mounted component spawns a fresh worker.

## Testing

`TestRenderer` installs an `InProcessWorkerPort` that runs bound handlers in the same Python process, so worker-backed components can be tested with `pytest` and no browser:

```python
import asyncio

from webcompy.worker import WorkerClient
from webcompy_testing import InProcessWorkerPort, TestRenderer

from my_app.components import PrimeCounter
from my_app.workers import PrimeParams, count_primes, worker


def test_count_primes_handler() -> None:
    async def scenario() -> None:
        port = InProcessWorkerPort()
        client = WorkerClient(await port.spawn(worker), registry=worker.rpc)
        result = await count_primes(client, PrimeParams(limit=100))
        assert (result.count, result.largest) == (25, 97)
        assert port.spawn_calls == ["compute"]
        await client.close()

    asyncio.run(scenario())


def test_prime_counter_uses_in_process_port() -> None:
    with TestRenderer.render(PrimeCounter) as rendered:
        assert isinstance(rendered.worker_port, InProcessWorkerPort)
        assert rendered.worker_port.spawn_calls == []  # spawned lazily on first call
```

Use `worker_port.register(other_worker)` to substitute a worker declaration (for example, when the main thread only knows a `script=` declaration without handlers), and `worker_port.fail_worker("compute")` to simulate a crash. See [Testing](/documents/server/testing) for the full helper reference.

## Pitfalls

- **Calling `run_worker()` at import time in an `entrypoint=` module**: The generated bootstrap already calls it. A top-level call immediately raises `WebComPyException` when the app imports the module on the main thread or the server.
- **Malformed `entrypoint`**: The value must be exactly `"<module>:<attr>"` with valid Python identifiers. The CLI rejects other forms (and modules missing from your app package) at build or server start.
- **Two declarations with the same name**: Two different `WebWorker` objects named `"compute"` with different `script` or `entrypoint` values raise `ValueError` when both are used in one render context.
- **Using `Subscription` contracts**: Worker clients support `Procedure` and `StreamingProcedure` only. Calling a `Subscription` raises `RpcError`. Use [RPC over WebSocket](/documents/advanced/rpc-websocket) for push feeds.
- **Expecting DOM access inside the worker**: Handlers run off the main thread. Return data and update signals on the main thread instead of touching `document` from the worker.

## Next steps

- Try the live Unary, streaming, and binary demo in the [Web Worker Showcase](/documents/examples/web-workers) example.
- Review contract definitions, `batch(...)`, and `notify(...)` in [RPC Contracts](/documents/advanced/rpc-contracts).
- See where `/_webcompy-worker/` scripts are served from in [Serving Modes](/documents/server/serving-modes).
- Test worker-backed components without a browser in [Testing](/documents/server/testing).
- Precache worker scripts for offline use in [Progressive Web App](/documents/advanced/pwa).
- Full API: [Data, Forms & i18n API](/documents/api/data) and [Testing API](/documents/api/testing).
