# Spec Delta: browser-api

## ADDED Requirements

### Requirement: The framework shall expose ContextVar-scoped live-client runtime detection

`webcompy.utils` SHALL expose `is_live_client() -> bool` alongside the unchanged import-time markers `IS_EMSCRIPTEN: Final[bool]`, `IS_WORKER: Final[bool]`, and `ENVIRONMENT: Final[Literal["pyscript", "other"]]`. `is_live_client()` SHALL resolve using the following strict precedence:

1. If the per-context live-client `ContextVar` is explicitly bound (`True` or `False`), return that boolean value.
2. Otherwise, if `ENVIRONMENT == "pyscript"`, return `True`.
3. Otherwise, return the stack-restored live-client fallback boolean registered by an active, undisposed live-client `RenderContext` (and `False` when none is active).

#### Scenario: Main-thread PyScript defaults to live-client mode
- **WHEN** `is_live_client()` is called on the browser main thread (`ENVIRONMENT == "pyscript"`) before or during `BrowserRenderContext` execution
- **THEN** `is_live_client()` SHALL return `True`

#### Scenario: Compute PyScript Web Worker defaults to non-live-client mode
- **WHEN** `is_live_client()` is called inside a PyScript Web Worker (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`) running `WorkerServer` with no live-client `RenderContext`
- **THEN** `is_live_client()` SHALL return `False`
- **AND** `ENVIRONMENT` SHALL remain `"other"`

#### Scenario: Live-client RenderContext inside a worker activates live-client mode including across JS callbacks
- **WHEN** a `RenderContext` subclass with `is_live_client == True` is active inside a non-`pyscript` runtime (such as a Pyodide Web Worker)
- **THEN** `is_live_client()` SHALL return `True` both inside the context's `ContextVar` scope and inside callbacks where `ContextVar` bindings were dropped across the FFI boundary
- **AND** once that `RenderContext` is disposed, `is_live_client()` SHALL return `False`

#### Scenario: ServerRenderContext and TestRenderer isolate live-client state in the same process
- **WHEN** a live-client `RenderContext` is active in the current Python process and `ServerRenderContext` or `TestRenderer.render()` executes concurrently or nested in its own `ContextVar` context
- **THEN** `is_live_client()` inside `ServerRenderContext` and `TestRenderer.render()` SHALL return `False`

## MODIFIED Requirements

### Requirement: Worker async scheduling shall run on the worker event loop

Inside a PyScript Web Worker (`IS_WORKER == True`), `webcompy.aio._aio.aio_run` and `_aio_run_task` SHALL delegate coroutine scheduling to `inject(ASYNC_SCHEDULER_PORT_KEY)` when `is_live_client()` is `True` and an `AsyncSchedulerPort` is provided in the active DI scope, and SHALL otherwise schedule coroutines directly onto the running worker event loop with task reference retention without emitting `RenderContext` DI warnings or invoking `asyncio.run()`.

#### Scenario: Scheduling async work with aio_run inside a PyScript Web Worker
- **WHEN** compute worker code passes a coroutine to `webcompy.aio._aio.aio_run` while `IS_WORKER` is `True` and `is_live_client()` is `False`
- **THEN** the coroutine SHALL be scheduled onto the active worker event loop and retained until completion
- **AND** no missing-render-context warning SHALL be logged and `asyncio.run()` SHALL NOT be called

#### Scenario: Scheduling async work with aio_run inside a live-client worker RenderContext
- **WHEN** component or framework code calls `aio_run` while `IS_WORKER` is `True`, `is_live_client()` is `True`, and an `AsyncSchedulerPort` is provided in the active DI scope
- **THEN** `aio_run` SHALL delegate the coroutine to `AsyncSchedulerPort.schedule()` so `await scheduler.await_pending()` tracks and drains the task
