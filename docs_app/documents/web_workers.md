---
title: Web Workers
description: Offload CPU-heavy Python to background PyScript Web Workers with WebWorker, typed RPC contracts, use_worker(), zero-copy binary transfers, CLI-generated worker bootstrap scripts, and browserless testing with InProcessWorkerPort.
---

# Web Workers

`webcompy.worker` runs Python code in a dedicated background PyScript Web Worker and talks to it through the same typed RPC contracts (`Procedure`, `StreamingProcedure`) you already use for server RPC. The main thread stays responsive while the worker crunches numbers, parses files, or transforms binary data.

You have two ways to run Python off the main thread: **zero-boilerplate task pools** via `WorkerPoolExecutor` and `use_worker_executor()` (running arbitrary top-level functions using your calling runtime's exact code and dependencies), or **contract-based workers** via `WebWorker`, bound contracts, and `use_worker()` (supporting isolated dependencies via `WorkerBuildConfig`, streaming generators, stateful actors, and peer-to-peer services). On the server and in CLI builds, `/_webcompy-worker/_wc_executor-<hash8>.py` and every registered entrypoint worker are wired automatically into rendered HTML across `pyodide` and `micropython-worker` runtime modes.

## When to use

- **Ad-hoc parallel CPU compute (`WorkerPoolExecutor` / `use_worker_executor`)** — when you want concurrent multi-worker execution of top-level functions or `functools.partial` calls using the **same code bundle and dependencies** as your calling Pyodide runtime, with zero contract boilerplate, `"codec"` or `"pickle"` Transferable serialization, `cancel(force=True)` hard termination, and automatic `idle_timeout` reclamation.
- **Stateful, streaming, or dependency-isolated services (`WebWorker` / `use_worker`)** — when handlers need per-worker third-party dependencies or external workspace packages (`WorkerBuildConfig`), `StreamingProcedure` generators, stateful Single-Writer memory, or explicit worker-to-worker channels (`inject_worker_peer`).
- **Large binary payloads** — `bytes`, `bytearray`, and `memoryview` values move between the caller and workers as transferable `ArrayBuffer`s without base64 encoding.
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

### 4. Split contracts from a heavy worker implementation (optional)

This step turns `my_app/workers.py` from step 1 into a `my_app/workers/` package. When handlers import heavy packages such as `numpy` or `matplotlib`, keep those imports out of every module the UI imports. Put the contracts and the `WebWorker` declaration in one module, and the handlers in a second module that only the worker loads:

```python
# my_app/workers/contracts.py  (imported by components, the server, and the CLI)
from dataclasses import dataclass

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker


@dataclass
class ChartParams:
    harmonics: int


@dataclass
class ChartResult:
    png: bytes


render_chart = Procedure("chart.render", ChartParams, ChartResult)
chart_worker = WebWorker("chart", entrypoint="my_app.workers.impl:chart_worker")
```

```python
# my_app/workers/impl.py  (loaded only inside the worker)
import io

import matplotlib

matplotlib.use("Agg")
import numpy as np
from matplotlib import pyplot as plt

from my_app.workers.contracts import ChartParams, ChartResult, chart_worker, render_chart


@chart_worker.bind(render_chart)
def _render(params: ChartParams) -> ChartResult:
    x = np.linspace(0, 2 * np.pi, 400)
    fig, ax = plt.subplots()
    ax.plot(x, sum(np.sin((2 * k + 1) * x) / (2 * k + 1) for k in range(params.harmonics)))
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    return ChartResult(png=buffer.getvalue())
```

Components import `contracts` only, and the app registers the same `chart_worker` object (`app.workers.register(chart_worker)`). The `entrypoint` points at `impl`, so the generated bootstrap imports the implementation inside the worker while the main thread never imports `numpy` or `matplotlib`. The CLI only checks that the entrypoint module exists (and, for an external package, inspects its source statically) without importing it, so the build machine does not need those packages installed either. To make the packages available inside the worker without loading them on the main thread, see [Isolate per-worker dependencies](/documents/advanced/web-workers#isolate-per-worker-dependencies-workerbuildconfig).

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

### Isolate per-worker dependencies (WorkerBuildConfig)

Third-party packages that only a worker needs should not slow down the main thread. Declare them per worker on `WebComPyBuildConfig.workers` instead of adding them to the main `dependencies`:

```python
# my_app/webcompy_config.py
import my_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=[],  # the main thread needs no third-party packages
    workers={
        "chart": WorkerBuildConfig(dependencies=["numpy", "matplotlib"]),
        # or resolve a dependency group from pyproject.toml:
        # "chart": WorkerBuildConfig(dependencies_from="worker-chart"),
    },
)
```

- The keys are the worker names you pass to `WebWorker(...)`, and each worker must be registered with `app.workers.register(...)`; otherwise the CLI stops with `WebComPyBuildConfig.workers references unregistered worker(s)`. `dependencies` and `dependencies_from` are mutually exclusive; `dependencies_from` names a `[project.optional-dependencies]` group in `pyproject.toml`.
- Pure-Python packages that are not in the Pyodide lock are bundled into a per-worker archive, `worker_{slug}_deps-0+sha.<hash8>.zip`, that the worker extracts when it starts. Pyodide-CDN pure-Python packages are bundled too with `serve_all_deps=True` (the default) and are otherwise listed in the worker's `packages`. Binary (WASM) packages are resolved by the worker's own PyScript configuration.
- The main page keeps its fast `.zip` bootstrap without `micropip`, and nothing worker-specific is downloaded until `use_worker()` spawns the worker.
- `webcompy lock` records the resolved packages under a `"workers"` entry in `webcompy-lock.json`. See [Project Configuration](/documents/server/project-configuration) for the lock file details.

### Use an external worker package (package_path & uv workspace)

A worker can live in its own pure-Python package with its own `pyproject.toml`, for example in a `uv` workspace, so its code and dependencies never enter the main application bundle. Share the contracts through a small package that both sides import:

```text
my-workspace/
├── pyproject.toml            # [tool.uv.workspace] members
├── shared_contracts/         # contracts + WebWorker declaration (no heavy imports)
├── main_app/                 # UI, imports shared_contracts only
└── workers/chart_pkg/        # worker implementation with its own pyproject.toml
    ├── pyproject.toml        # dependencies = ["numpy", "matplotlib"]
    └── src/chart_pkg/        # or chart_pkg/ directly, or a directory with __init__.py
        ├── __init__.py
        └── impl.py
```

```python
# shared_contracts/__init__.py
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker

# ... dataclasses and Procedure definitions ...
chart_worker = WebWorker("chart", entrypoint="chart_pkg.impl:chart_worker")
```

```python
# main_app/webcompy_config.py
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=["shared_contracts"],
    workers={"chart": WorkerBuildConfig(package_path="../workers/chart_pkg")},
)
```

- `package_path` accepts a package directory, a project root with `src/<pkg>/`, or a project root with a flat `<pkg>/` layout. Relative paths resolve against the application package directory.
- With `package_path`, dependencies default to the external project's own `pyproject.toml` (or its `dependencies_from` group), so you usually do not list them again.
- The `entrypoint` module must belong to the external package (`chart_pkg.impl` above). The CLI checks the source statically and rejects a missing attribute, an import-time `run_worker()` call (including one under `if IS_WORKER:`), native extensions (`.so`, `.pyd`, `.dylib`), a path that overlaps the application package, and package names that collide with `webcompy` or the application.
- `webcompy start --dev` also watches the external package directory, so edits to the worker reload the dev server.
- Shared contract modules that the external implementation imports (such as `shared_contracts`) reach the worker through the main bundle's inherited `files` mapping, so list them in the main `dependencies` (or workspace members) as shown above.

### Customize or override worker PyScript config

`WebWorker(..., config={...})` adjusts the PyScript configuration of a single worker:

```python
chart_worker = WebWorker(
    "chart",
    script="/static/workers/chart.py",
    config={
        "packages": ["numpy", "matplotlib"],  # appended to inherited packages
        "interpreter": None,  # drop the inherited local interpreter
        "lockFileURL": None,  # drop the inherited local lock file
    },
)
```

- With the default `inherit_config=True`, the worker starts from the page configuration, then applies `<meta name="webcompy-worker-configs">` metadata, then your `config`. Mappings such as `files` and `js_modules` merge key by key, `packages` are combined without duplicates, and a `None` value removes the inherited entry.
- This `config` route suits hand-written `script=` workers and online use. A build with `standalone=True` or `wasm_serving="local"` prints a warning for `packages` in `WebWorker.config`, and a worker without the local `interpreter` and `lockFileURL` fetches the default CDN runtime, so it cannot work offline. Prefer `WorkerBuildConfig` for standalone, local-serving, or offline PWA builds.
- Clearing `interpreter` and `lockFileURL` lets the worker resolve `numpy` or `matplotlib` from the default PyScript runtime even when the page itself uses a local runtime with no extra packages. The [Matplotlib in Worker](/documents/examples/worker-matplotlib) example uses exactly this configuration.
- With `inherit_config=False`, `config` replaces the inherited configuration entirely, so you must provide everything the worker needs (including the files that map your application package).

### Run ad-hoc functions in parallel (`WorkerPoolExecutor`)

When all you want is parallel execution of pure Python functions using the same bundle and dependencies as your app, use `use_worker_executor()` inside a component or `WorkerPoolExecutor` directly without defining any contracts or registering workers:

```python
# my_app/compute.py
from dataclasses import dataclass


@dataclass
class FrameChunk:
    tag: str
    raw: bytes


def process_chunk(chunk: FrameChunk, factor: int = 1) -> FrameChunk:
    # Runs inside an isolated "__webcompy_executor__" Pyodide worker
    return FrameChunk(tag=f"{chunk.tag}:{factor}", raw=chunk.raw[::-1])
```

```python
# my_app/pages/compute.py
import functools

from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.signal import use_state
from webcompy.worker import WorkerExecutionError, as_completed, use_worker_executor

from my_app.compute import FrameChunk, process_chunk


@define_component()
def ComputePage(context: ComponentContext[None]):
    executor = use_worker_executor(max_workers=2, min_workers=0, idle_timeout=60.0)
    status = use_state(lambda: "idle")

    async def on_run(_ev) -> None:
        status.value = "running"
        try:
            futures = [
                executor.submit(functools.partial(process_chunk, factor=i), FrameChunk("c", b"abc"))
                for i in range(4)
            ]
            done = [await fut async for fut in as_completed(futures)]
            status.value = f"done:{len(done)}"
        except WorkerExecutionError as exc:
            status.value = f"error:{exc.remote_type}"

    return html.DIV(
        {},
        html.BUTTON({"@click": on_run}, "Run Pool"),
        html.SPAN({}, status),
    )
```

- **Same-code/same-deps vs `WebWorker`**: `WorkerPoolExecutor` spawns dedicated workers using the built-in `"__webcompy_executor__"` entrypoint (`/_webcompy-worker/_wc_executor-<hash8>.py`), inheriting `<script type="py" config>` in `"pyodide"` mode or `wc-manifest["app_worker"]` in `"micropython-worker"` mode. Choose `WebWorker` + `WorkerBuildConfig` instead whenever you need isolated dependencies, external `package_path` wheels, streaming responses, or long-lived worker state.
- **Callable constraints**: Submit module-level functions (`def` or `async def`), `@staticmethod`, `@classmethod`, or nested `functools.partial` wrappers. `submit()` and `map()` reject `lambda`, local `<locals>` closures, `__main__` functions, and bound instance methods synchronously with `TypeError`.
- **`"codec"` vs `"pickle"` Transferables**: Both modes frame `bytes`, `bytearray`, `memoryview`, and pickled bytes as zero-copy `Transferable` `ArrayBuffer`s without base64 encoding. Use `"codec"` (default) for dataclasses and JSON primitives, or pass `serializer="pickle"` for arbitrary picklable Python objects. In `"micropython-worker"` mode, payloads move directly over worker-to-worker P2P `MessageChannel`s without relaying binaries through MicroPython.
- **Hard cancellation & idle reclamation**: `fut.cancel(force=False)` returns `False` once a task starts running (matching `concurrent.futures.Future`), while `fut.cancel(force=True)` immediately terminates the backing Pyodide worker so synchronous CPU loops stop without stalling queued tasks on healthy replacement slots. Idle slots above `min_workers` are terminated automatically after `idle_timeout` seconds.
- **Dual-runtime & DI lifecycle**: Inside a component, `use_worker_executor(shared=True)` shares one pool per `RenderContext` (reusing the first active caller's `max_workers` / `min_workers` / `idle_timeout` settings and raising `ValueError` if siblings disagree on `serializer`) and shuts down automatically on last unmount or `RenderContext.dispose()`. When `max_workers=None`, it defaults to `max(1, min(4, hardwareConcurrency - 1))` (or `2` if unavailable).

## Behavior notes

- **Generated bootstrap scripts**: The CLI always generates `/_webcompy-worker/_wc_executor-<hash8>.py` for the built-in `"__webcompy_executor__"` worker (in both `pyodide` and `micropython-worker` runtime modes), plus `/_webcompy-worker/{slug}-{hash8}.py` for every user-registered entrypoint worker. The file name contains a content hash so it stays safe to cache. The dev and production servers serve these files at `/_webcompy-worker/` (respecting `base_url`), `webcompy generate` writes them into the output directory, and `webcompy prebuild` records them in `PrebuildManifest.worker_scripts`. See [Serving Modes](/documents/server/serving-modes).
- **Worker metadata in HTML**: Rendered pages include `<meta name="webcompy-workers">` mapping `"__webcompy_executor__"` and any generated user worker names to their script URLs, and `BrowserWorkerPort.spawn()` / the MicroPython worker broker resolve them automatically.
- **Inherited PyScript configuration**: By default (`inherit_config=True`), a worker inherits the page's PyScript configuration (interpreter, lock file, packages, and archives) with URLs resolved against the page origin, then layers any per-worker `<meta name="webcompy-worker-configs">` metadata and the explicit `WebWorker(..., config=...)` mapping on top (`files` and sub-mappings such as `js_modules` shallow-merge, `packages` are ordered-deduplicated and omitted when empty, and explicit `None` values clear inherited entries). The worker therefore imports your application package from the same bundle as the main thread without extra downloads while extending worker settings. Pass `inherit_config=False` when you need `config=` to replace the inherited configuration completely.
- **No cross-origin isolation required**: Workers run with `sync_main_only` enabled and communicate over a `MessageChannel`, so you do not need `Cross-Origin-Opener-Policy` or `Cross-Origin-Embedder-Policy` headers.
- **Environment flags**: Inside a worker, `webcompy.utils.IS_WORKER` and `IS_EMSCRIPTEN` are `True`, while `ENVIRONMENT` is `"other"` (only the main browser thread reports `"pyscript"`). `webcompy.logging` writes to the browser console from both the main thread and workers.
- **Server rendering**: During SSR and `webcompy generate`, the worker port is the `ServerWorkerPort` no-op. `use_worker()` returns a closed placeholder client and emits a warning: awaiting `Procedure`, `batch(...)`, `notify(...)`, or `connect()` on it raises `RpcError`, while calling a `StreamingProcedure` returns an already-closed empty `RpcStream`. Likewise, `use_worker_executor()` warns and returns a closed executor whose `submit()` raises `RpcError`. Call workers from event handlers or other client-side code paths, not while rendering on the server.
- **PWA precaching**: With [Progressive Web App](/documents/advanced/pwa) support enabled and `precache="auto"`, the lightweight generated `_webcompy-worker/` scripts (including `_wc_executor-<hash8>.py`) are precached like any other asset. Heavy `worker_{slug}_deps-*.zip` archives and worker-only local WASM wheels are deferred and fetched when the worker first spawns, unless you set `precache_runtime=True`.
- **Per-worker dependency archives**: Workers declared in `WebComPyBuildConfig.workers` get a `worker_{slug}_deps-0+sha.<hash8>.zip` archive that is extracted into `./_wc_worker_deps/` inside the worker. The resolved worker configuration is delivered through `<meta name="webcompy-worker-configs">`, so the main thread stays free of `micropip` and of worker-only packages. See [Serving Modes](/documents/server/serving-modes).
- **External package validation**: The CLI statically validates entrypoints that belong to a `package_path` package before serving or building, and `webcompy start --dev` reloads when files in that package change.
- **Failures**: If a contract worker crashes or fails to start, pending calls fail with `RpcError` and the client is closed. A later `use_worker()` call from a newly mounted component spawns a fresh worker. If an executor worker slot crashes, only the active task's `WorkerFuture` fails while healthy replacement slots continue draining the queue.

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

### Test split contract and implementation modules

When the contracts and the implementation live in separate modules, the component under test imports only the contracts, so the handlers are not bound yet. Either import and register the implementation explicitly, or let the port resolve the declared `entrypoint` lazily:

```python
import asyncio

from webcompy.worker import WorkerClient
from webcompy_testing import InProcessWorkerPort

from my_app.workers.contracts import ChartParams, chart_worker, render_chart


def test_render_chart_with_lazy_entrypoint() -> None:
    async def scenario() -> None:
        port = InProcessWorkerPort(resolve_entrypoints=True)
        client = WorkerClient(await port.spawn(chart_worker), registry=chart_worker.rpc)
        result = await render_chart(client, ChartParams(harmonics=3))
        assert result.png.startswith(b"\x89PNG")
        await client.close()

    asyncio.run(scenario())
```

- `InProcessWorkerPort(resolve_entrypoints=True)` imports the declared `entrypoint` on the first `spawn()` when the worker has no bound handlers yet.
- `port.register_entrypoint("my_app.workers.impl:chart_worker")` imports and registers an implementation eagerly. Pass `name=` to register it under a different worker name.
- `port.register(impl_worker)` registers a worker object you already imported.
- These helpers import the implementation module in CPython, so its third-party packages (here `numpy` and `matplotlib`) must be installed in the test environment.

Use `worker_port.register(other_worker)` to substitute a worker declaration (for example, when the main thread only knows a `script=` declaration without handlers), and `worker_port.fail_worker("compute")` to simulate a crash. See [Testing](/documents/server/testing) for the full helper reference.

### Test components using `use_worker_executor()`

Components calling `use_worker_executor()` or direct `WorkerPoolExecutor` instances work out of the box with `TestRenderer` and `InProcessWorkerPort`:

```python
from webcompy.worker import WorkerPoolExecutor, use_worker_executor
from webcompy_testing import InProcessWorkerPort, TestRenderer


def double(n: int) -> int:
    return n * 2


port = InProcessWorkerPort(resolve_entrypoints=False)
# "__webcompy_executor__" resolves automatically without calling port.register()
```

- `InProcessWorkerPort` auto-resolves the built-in `"__webcompy_executor__"` worker even when `resolve_entrypoints=False`, allocating one isolated in-process `WorkerServer` per active pool slot.
- Calling `port.register(custom_worker)` with `name="__webcompy_executor__"` overrides the built-in executor when a test needs a custom stub.
- Unmounting the component or calling `rendered.close()` disposes the shared/dedicated pool and closes all in-process slot connections.

## Pitfalls

- **Calling `run_worker()` at import time in an `entrypoint=` module**: The generated bootstrap already calls it. A top-level call immediately raises `WebComPyException` when the app imports the module on the main thread or the server.
- **Malformed `entrypoint`**: The value must be exactly `"<module>:<attr>"` with valid Python identifiers. The CLI rejects other forms (and modules missing from your app package) at build or server start.
- **Two declarations with the same name**: Two different `WebWorker` objects named `"compute"` with different `script` or `entrypoint` values raise `ValueError` when both are used in one render context.
- **Using the reserved `"__webcompy_executor__"` name**: `app.workers.register(...)` rejects `"__webcompy_executor__"` with `ValueError` because WebComPy automatically emits `/_webcompy-worker/_wc_executor-<hash8>.py` for `WorkerPoolExecutor`.
- **Passing lambdas, nested functions, `<locals>`, or `__main__` callables to `WorkerPoolExecutor`**: `submit()` and `map()` validate `__module__` and `__qualname__` synchronously and reject non-importable callables with `TypeError`. Use top-level functions, `@staticmethod`, `@classmethod`, or nested `functools.partial` wrappers over them.
- **Using arbitrary classes with default `serializer="codec"`**: Only primitives, JSON containers, `bytes`/`bytearray`/`memoryview`, and `@dataclass` objects are supported in `"codec"` mode; pass `serializer="pickle"` on `WorkerPoolExecutor` or `use_worker_executor(..., serializer="pickle")` for arbitrary picklable objects.
- **Using `Subscription` contracts**: Worker clients support `Procedure` and `StreamingProcedure` only. Calling a `Subscription` raises `RpcError`. Use [RPC over WebSocket](/documents/advanced/rpc-websocket) for push feeds.
- **Heavy imports in a single-file worker module**: If the module that the UI imports also imports `numpy` or `matplotlib` at the top level, the main thread loads them too. Split contracts from the implementation as shown in [Split contracts from a heavy worker implementation](/documents/advanced/web-workers#4-split-contracts-from-a-heavy-worker-implementation-optional).
- **Worker keys that are not registered**: Every key of `WebComPyBuildConfig.workers` must match a worker registered with `app.workers.register(...)`. Otherwise the CLI stops with `WebComPyBuildConfig.workers references unregistered worker(s)`.
- **Importing the implementation from the contracts package**: In the split layout, `my_app/workers/__init__.py` and `contracts.py` must not import `impl`, or the main thread loads the heavy packages again.
- **Calling `run_worker()` in an external `package_path` entrypoint**: The CLI rejects any import-time call, including one guarded by `if IS_WORKER:`. The generated bootstrap calls it for you. A `if __name__ == "__main__":` guard is allowed.
- **Native extensions or overlapping paths in `package_path`**: Packages containing `.so`, `.pyd`, or `.dylib` files, paths that overlap the application package, and names that collide with `webcompy` or the application are rejected at build time. Declare binary dependencies in `dependencies` instead.
- **Expecting DOM access inside the worker**: Handlers run off the main thread. Return data and update signals on the main thread instead of touching `document` from the worker.

## Worker DI scopes and P2P channels (`inject_worker_peer`)

Each `WorkerServer` owns a long-lived `WorkerServer.di_scope` (`DIScope`) and creates a per-call child `DIScope` paired with an `AsyncExitStack` around every incoming RPC call so per-request dependencies are cleaned up deterministically when the call returns or cancels.

Inside a worker handler, call `inject_worker_peer(target, *, shared=True)` (`webcompy.worker`) to obtain a `WorkerClient` connected directly to another worker over a browser-brokered `MessageChannel` (avoiding main-thread payload relays):

- In [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime), the MicroPython main thread brokers the `MessageChannel` automatically between the App Worker and compute workers, and `is_live_client()` returns `True` in both main-thread Pyodide and the App Worker (whereas `IS_WORKER` is `True` inside any PyScript worker).
- In headless tests, `InProcessWorkerPort(parent_scope=..., shared=True)` mirrors both DI inheritance and Single-Writer peer routing.

## Next steps

- Run the entire application off the main thread with MicroPython rendering and P2P worker channels in [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime).
- Run a Single-Writer SQLite database inside a Pyodide Web Worker with `WorkerPoolExecutor` P2P pinning in [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync).
- Try the live Unary, streaming, and binary demo in the [Web Worker Showcase](/documents/examples/web-workers) example.
- Try Matplotlib running only inside a worker, with a zero-`micropip` main thread, in the [Matplotlib in Worker](/documents/examples/worker-matplotlib) example.
- Review contract definitions, `batch(...)`, and `notify(...)` in [RPC Contracts](/documents/advanced/rpc-contracts).
- See where `/_webcompy-worker/` scripts are served from in [Serving Modes](/documents/server/serving-modes).
- Test worker-backed components without a browser in [Testing](/documents/server/testing).
- Declare `WorkerBuildConfig`, `workers`, and the `"workers"` lock file entry in [Project Configuration](/documents/server/project-configuration).
- Precache worker scripts for offline use in [Progressive Web App](/documents/advanced/pwa).
- Full API: [Data, Forms & i18n API](/documents/api/data) and [Testing API](/documents/api/testing).
