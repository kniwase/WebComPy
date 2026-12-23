# async-scheduler-testing Specification

## Purpose

Verification specification for `async-scheduler`: each requirement traces exactly one `REQ-ASCHED-*` requirement to deterministic pass criteria. Tier-1 tests use CPython with the server port, the fake port, and constructed contexts, without a browser or network. `TEST-ASCHED-002` is tier-2 because the browser port construction requires the browser-main environment, which only the Direct Pyodide browser harness provides.

## Requirements

### Requirement: Unified scheduling interface verification [TEST-ASCHED-001]

- **Traces**: `REQ-ASCHED-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract AsyncSchedulerPort schedule/await_pending TypeError, ASYNC_SCHEDULER_PORT_KEY render-context injection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `AsyncSchedulerPort` is abstract with `schedule` and `await_pending`, direct instantiation raises `TypeError`, and a render context injects a port instance under `ASYNC_SCHEDULER_PORT_KEY` in the server environment.

#### Scenario: Traced requirement 001 holds

- **WHEN** the port ABC is imported and instantiated directly, and a server render context is created
- **THEN** the exception type SHALL be `TypeError` exactly and the injected instance SHALL be an `AsyncSchedulerPort`

### Requirement: Browser fire-and-forget scheduling verification [TEST-ASCHED-002]

- **Traces**: `REQ-ASCHED-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; render vs plain task registration, render-only drain skipping plain tasks, recursive render task drain, contained task exceptions
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the browser harness the port registers tasks with render flags, `await_pending(only_render=True)` completes render tasks including recursively scheduled ones while leaving plain tasks registered for a later full drain, and task exceptions do not propagate.

#### Scenario: Traced requirement 002 holds

- **WHEN** plain, render, and recursively scheduled render tasks run on the browser port and a failing task is scheduled
- **THEN** completion flags, registry contents, and the absence of propagated exceptions SHALL match expectations exactly

### Requirement: Server register-and-drain verification [TEST-ASCHED-003]

- **Traces**: `REQ-ASCHED-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; server task registration ignoring render flag, full drain including drain-scheduled tasks, contained exceptions and empty post-drain registry
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `schedule` returns the registered task for both flag values, `await_pending(only_render=True)` still drains plain tasks, tasks scheduled during the drain complete before return, and no task remains registered with no exception propagated.

#### Scenario: Traced requirement 003 holds

- **WHEN** plain, render, failing, and drain-scheduled tasks run on the server port through `await_pending(only_render=True)`
- **THEN** every task SHALL be done, the registry SHALL be empty, and no exception SHALL escape the call

### Requirement: aio_run delegation verification [TEST-ASCHED-004]

- **Traces**: `REQ-ASCHED-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; active DI-scope scheduler delegation, no-scope fallback warning and server sync run, worker-mode task retention with zero warnings
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a DI scope active the coroutine runs through the injected scheduler, outside a scope the fallback schedules directly with exactly one missing-context warning (and runs synchronously when no loop runs on the server), and the worker-mode runner schedules directly with the task retained and no missing-context warning.

#### Scenario: Traced requirement 004 holds

- **WHEN** `aio_run` runs inside a server DI scope, outside any scope with and without a running loop, and through the worker-mode runner
- **THEN** scheduling path, warning count, retained-task state, and completion values SHALL match expectations exactly

### Requirement: Port-tracked scheduling verification [TEST-ASCHED-005]

- **Traces**: `REQ-ASCHED-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; port-tracked render task gating await_pending(only_render=True), untracked outside task excluded from drain wait
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `render=True` task scheduled during hydration completes before `await_pending(only_render=True)` returns, and a task created outside the port does not block that return, proven by exact completion ordering flags.

#### Scenario: Traced requirement 005 holds

- **WHEN** a render task is scheduled through the port on the server port and a second task is created outside the port, then `await_pending(only_render=True)` is called
- **THEN** the port task SHALL be complete at return and the outside task SHALL NOT have been awaited by the call

### Requirement: Fake scheduler port verification [TEST-ASCHED-006]

- **Traces**: `REQ-ASCHED-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; deferred collection without execution, render-only vs full recursive drain, settled placeholder callbacks/exceptions, executed placeholder cancel() False
- **Pass-Criteria**: The traced behavior SHALL hold exactly: scheduling collects without executing, `await_pending(only_render=True)` executes only render coroutines, `drain()` executes all including recursively scheduled ones, executed placeholders are done with callbacks invoked and exceptions recorded, and cancelling an executed placeholder returns `False`.

#### Scenario: Traced requirement 006 holds

- **WHEN** plain, render, failing, recursive, and cancelled coroutines are scheduled on the fake port and drained in sequence
- **THEN** execution order, placeholder states, callback records, `exception()` values, and cancel results SHALL match expectations exactly
