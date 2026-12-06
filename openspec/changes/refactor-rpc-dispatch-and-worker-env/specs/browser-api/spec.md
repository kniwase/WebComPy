# Spec Delta

## MODIFIED Requirements

### Requirement: The framework shall detect the browser environment at import time

The framework SHALL compute `IS_EMSCRIPTEN: Final[bool]`, `IS_WORKER: Final[bool]`, and `ENVIRONMENT: Final[Literal["pyscript", "other"]]` at import time. `IS_EMSCRIPTEN` SHALL reflect `platform.system() == "Emscripten"`, `IS_WORKER` SHALL reflect whether execution runs inside a PyScript Web Worker, and `ENVIRONMENT` SHALL be `"pyscript"` only when `IS_EMSCRIPTEN` is `True`, `pyscript` is importable, and `IS_WORKER` is `False`.

#### Scenario: Running in the browser via PyScript
- **WHEN** the application runs on the browser main thread via PyScript (`platform.system() == "Emscripten"` and `pyscript` is importable with worker status false)
- **THEN** `IS_EMSCRIPTEN` SHALL equal `True`
- **AND** `IS_WORKER` SHALL equal `False`
- **AND** `ENVIRONMENT` SHALL equal `"pyscript"`
- **AND** `browser` SHALL be a proxy object providing access to browser APIs

#### Scenario: Running inside a PyScript Web Worker
- **WHEN** the application runs inside a PyScript Pyodide Web Worker
- **THEN** `IS_EMSCRIPTEN` SHALL equal `True`
- **AND** `IS_WORKER` SHALL equal `True`
- **AND** `ENVIRONMENT` SHALL equal `"other"`
- **AND** `browser` SHALL be `None` without accessing `window` or `document`

#### Scenario: Running on a standard Python server
- **WHEN** the application runs on a standard Python interpreter (`platform.system() != "Emscripten"`)
- **THEN** `IS_EMSCRIPTEN` SHALL equal `False`
- **AND** `IS_WORKER` SHALL equal `False`
- **AND** `ENVIRONMENT` SHALL equal `"other"`
- **AND** `browser` SHALL be `None`

#### Scenario: Running on server-side Emscripten/Pyodide without PyScript (e.g., Cloudflare Workers Python)
- **WHEN** the application runs on an Emscripten/Pyodide server runtime where `platform.system() == "Emscripten"` and `pyscript` is not importable
- **THEN** `IS_EMSCRIPTEN` SHALL equal `True`
- **AND** `IS_WORKER` SHALL equal `False`
- **AND** `ENVIRONMENT` SHALL equal `"other"`
- **AND** `browser` SHALL be `None` without attempting to import `pyscript`
- **AND** components and SSR rendering SHALL take server-side code paths rather than browser hydration/DOM paths

### Requirement: Logging uses pyscript.context directly

The `webcompy.logging` module SHALL route log calls (`debug`, `info`, `warn`, `warning`, `error`) directly to `pyscript.context.window.console` when `ENVIRONMENT == "pyscript"`, to worker `js.console` without accessing `window` when `IS_WORKER` is `True`, and to the `uvicorn` logger otherwise, without port abstraction.

#### Scenario: Logging outputs to browser console
- **WHEN** any logging level (`debug`, `info`, `warn`, `error`) is called in the PyScript main-thread environment
- **THEN** it SHALL output via the corresponding method on `pyscript.context.window.console`

#### Scenario: Logging inside a PyScript Web Worker uses worker console
- **WHEN** `webcompy.logging` is imported and any logging level is called inside a PyScript Web Worker without COOP/COEP headers
- **THEN** it SHALL output via worker `js.console` without accessing `pyscript.context.window` or raising a `SharedArrayBuffer` error

## ADDED Requirements

### Requirement: Worker async scheduling shall run on the worker event loop

Inside a PyScript Web Worker (`IS_WORKER == True`), `webcompy.aio._aio.aio_run` SHALL schedule coroutines directly onto the running event loop with task reference retention and SHALL NOT emit `RenderContext` DI warnings or invoke `asyncio.run()`.

#### Scenario: Scheduling async work with aio_run inside a PyScript Web Worker
- **WHEN** worker code passes a coroutine to `webcompy.aio._aio.aio_run` while `IS_WORKER` is `True`
- **THEN** the coroutine SHALL be scheduled onto the active worker event loop and retained until completion
- **AND** no missing-render-context warning SHALL be logged and `asyncio.run()` SHALL NOT be called
