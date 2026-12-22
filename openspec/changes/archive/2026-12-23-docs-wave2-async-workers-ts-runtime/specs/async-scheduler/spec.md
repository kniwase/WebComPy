# Spec Delta

## ADDED Requirements

### Requirement: AsyncSchedulerPort shall provide a unified async task scheduling interface [REQ-ASCHED-001]

- **Boundary**: `contract`

`AsyncSchedulerPort` SHALL define `schedule(coro, *, render=False)` returning a task and `await_pending(*, only_render=False)`. Each render context SHALL provide one port instance through `ASYNC_SCHEDULER_PORT_KEY`; tasks scheduled with `render=True` SHALL complete before hydration reveal.

#### Scenario: [Contract] Scheduling a coroutine during render

- **WHEN** framework code needs to schedule an async task during the render pipeline
- **THEN** the code SHALL call `schedule(coro)` on the injected port, with `render=True` for hydration tasks so the hydration drain can await them

#### Scenario: [Contract] Injecting the scheduler port

- **WHEN** a render context is created in the browser-main or server environment
- **THEN** its DI scope SHALL provide an `AsyncSchedulerPort` instance under `ASYNC_SCHEDULER_PORT_KEY`

### Requirement: BrowserAsyncSchedulerPort shall use fire-and-forget scheduling [REQ-ASCHED-002]

- **Boundary**: `contract`

`BrowserAsyncSchedulerPort.schedule` SHALL create the task on the browser event loop and register it with its render flag. `await_pending(only_render=True)` SHALL await unfinished render tasks except the current task, re-checking for tasks added during the drain; plain tasks SHALL stay registered and task exceptions SHALL NOT propagate.

#### Scenario: [Contract] Browser schedules a fire-and-forget task

- **WHEN** `schedule(coro)` is called on the browser port
- **THEN** a task SHALL be created, registered with its render flag, and run on the browser event loop

#### Scenario: [Contract] Browser hydration drain awaits only render-marked tasks

- **WHEN** render tasks and a plain task are pending and `await_pending(only_render=True)` is called
- **THEN** the call SHALL await only the render-marked tasks and SHALL NOT wait for the plain task

#### Scenario: [Contract] Recursive render scheduling is drained

- **WHEN** a render-marked task schedules another render-marked task before completing and `await_pending(only_render=True)` is called
- **THEN** the new render task SHALL also complete before the call returns, and the drain SHALL stop with a logged warning after exceeding 1000 iterations

#### Scenario: [Contract] Render-only drain keeps non-render tasks registered

- **WHEN** a plain task and a `render=True` task are scheduled and `await_pending(only_render=True)` is called
- **THEN** the plain task SHALL NOT be awaited by that call, SHALL remain registered, and a later `await_pending()` SHALL await it

### Requirement: ServerAsyncSchedulerPort shall register and drain tasks [REQ-ASCHED-003]

- **Boundary**: `contract`

`ServerAsyncSchedulerPort.schedule` SHALL register each task per instance and return it; the render flag SHALL be accepted and ignored. `await_pending` SHALL drain every registered task regardless of the flag, re-checking for tasks added during the drain until empty or the iteration bound, and SHALL NOT propagate task exceptions.

#### Scenario: [Contract] Server registers a scheduled task

- **WHEN** `schedule(coro)` is called on the server port
- **THEN** the created task SHALL be registered on the port instance and returned to the caller

#### Scenario: [Contract] Server drains all pending tasks

- **WHEN** `await_pending()` is called
- **THEN** every registered task SHALL be awaited to completion, no scheduled task SHALL remain registered after return, and task exceptions SHALL NOT propagate

#### Scenario: [Contract] Server handles tasks scheduled during drain

- **WHEN** a scheduled task schedules additional tasks and `await_pending()` is called
- **THEN** the drain SHALL re-check and gather newly added tasks until none remain, stopping with a logged warning after exceeding 20 iterations

### Requirement: aio_run shall delegate to AsyncSchedulerPort when a DI scope is active [REQ-ASCHED-004]

- **Boundary**: `contract`

`aio_run` SHALL schedule through the injected scheduler when a DI scope is active on browser-main and server runtimes, and SHALL schedule directly with a missing-context warning when injection fails. In a web worker it SHALL use an injected scheduler for a live client when one is present, otherwise schedule directly and retain the task.

#### Scenario: [Contract] aio_run within a render context

- **WHEN** `aio_run(coro)` is called during a render with a DI scope active
- **THEN** the coroutine SHALL be scheduled via the injected port and, on the server, registered for drain

#### Scenario: [Contract] aio_run outside a render context

- **WHEN** `aio_run(coro)` is called outside any DI scope
- **THEN** the fallback SHALL create the task directly and log a missing-context warning, and on the server with no running loop the coroutine SHALL run to completion synchronously

#### Scenario: [Contract] aio_run inside a web worker

- **WHEN** `aio_run(coro)` runs inside a web worker
- **THEN** a live-client injected scheduler SHALL be used when present, otherwise the task SHALL be created directly and retained until completion, with no missing-context warning

### Requirement: No bare asyncio scheduling shall exist outside AsyncSchedulerPort [REQ-ASCHED-005]

- **Boundary**: `contract`

Background work scheduled during a render SHALL be tracked by the injected scheduler so `await_pending` accounts for it, and render-marked work SHALL complete before hydration reveal. Work scheduled outside the port SHALL NOT be awaited by `await_pending`.

#### Scenario: [Contract] Port-tracked render work gates the drain

- **WHEN** a task is scheduled with `render=True` during hydration and `await_pending(only_render=True)` is called
- **THEN** the call SHALL NOT return until the render task completes

### Requirement: A FakeAsyncSchedulerPort shall be provided for testing [REQ-ASCHED-006]

- **Boundary**: `contract`

`FakeAsyncSchedulerPort` SHALL collect scheduled coroutines without executing them, tracking the render flag per coroutine. `drain()` and `await_pending()` SHALL execute matching coroutines with recursive re-check and a bounded iteration guard logging a warning; executed placeholders SHALL settle done with the exception recorded and callbacks invoked.

#### Scenario: [Contract] Fake port collects scheduled coroutines

- **WHEN** `schedule(coro)` is called on the fake port
- **THEN** the coroutine SHALL be collected without execution, a placeholder task SHALL be returned, and cancelling an unexecuted placeholder SHALL drop its coroutine

#### Scenario: [Contract] Fake port drains collected coroutines

- **WHEN** `drain()` is called on the fake port
- **THEN** all collected coroutines SHALL execute and no collected coroutine SHALL remain

#### Scenario: [Contract] Fake port honors the render flag

- **WHEN** one plain and one `render=True` coroutine are scheduled and `await_pending(only_render=True)` is called
- **THEN** only the render-marked coroutine SHALL execute and the plain coroutine SHALL remain collected

#### Scenario: [Contract] Fake port drains recursively scheduled coroutines

- **WHEN** a scheduled coroutine schedules another before completing and `drain()` is called
- **THEN** the newly scheduled coroutine SHALL also execute before the call returns

#### Scenario: [Contract] Fake port settles executed placeholders

- **WHEN** a scheduled coroutine completes during `drain()` or `await_pending()`
- **THEN** its placeholder SHALL be done, registered done callbacks SHALL be invoked with it, and `exception()` SHALL return the raised exception if any

#### Scenario: [Contract] Cancelling an executed placeholder is a no-op

- **WHEN** `cancel()` is called on a placeholder whose coroutine already executed
- **THEN** `cancel()` SHALL return `False` and the placeholder SHALL NOT be marked cancelled

## REMOVED Requirements

### Requirement: AsyncSchedulerPort shall provide a unified async task scheduling interface
**Reason**: Refreshed in place with ID and boundary; body compressed to the observable port contract.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-001`).

### Requirement: BrowserAsyncSchedulerPort shall use fire-and-forget scheduling
**Reason**: Refreshed in place with ID and boundary; drain bound corrected to the browser port's own limit.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-002`).

### Requirement: ServerAsyncSchedulerPort shall register and drain tasks
**Reason**: Refreshed in place with ID and boundary; registry internals removed from behavior text.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-003`).

### Requirement: aio_run shall delegate to AsyncSchedulerPort when a DI scope is active
**Reason**: Refreshed in place with ID and boundary; worker dispatch aligned to the live-client scheduler path.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-004`).

### Requirement: No bare asyncio scheduling shall exist outside AsyncSchedulerPort
**Reason**: Narrowed to observable port tracking; the permanent codebase-wide prohibition is extracted to `async-scheduler-invariants`.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-005`) for observable routing and `INV-ASCHED-001` for the permanent rule.

### Requirement: A FakeAsyncSchedulerPort shall be provided for testing
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-ASCHED-006`).
