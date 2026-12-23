# async-scheduler-invariants Specification

## Purpose

Permanent implementation invariants for async task creation in WebComPy: background work routes through `AsyncSchedulerPort`, direct task creation is confined to the port implementations, the aio fallback and worker runners, shielded singleflight caches, and owner-retained long-lived tasks, and the render flag is recorded only by the browser port. Private symbols and source paths appear only in Scope lines here.

## Requirements

### Requirement: No bare asyncio task creation outside scoped exceptions [INV-ASCHED-001]

- **Boundary**: `contract`
- **Scope**: all framework packages; exceptions in INV-ASCHED-002 and INV-ASCHED-003

Framework code SHALL NOT use `asyncio.create_task`, `asyncio.ensure_future`, or `loop.create_task` for background work outside INV-ASCHED-002/003 Scope. Such work SHALL route through `schedule` or `aio_run` so the owning drain accounts for every task.

#### Scenario: [Contract] Render background work routes through the port

- **WHEN** framework code needs background execution during a render
- **THEN** it SHALL schedule through the injected port or `aio_run`
- **AND** every created task SHALL be awaitable through `await_pending`

### Requirement: Allowlisted direct creation in ports, aio runners, and singleflight caches [INV-ASCHED-002]

- **Boundary**: `contract`
- **Scope**: `ports/_browser/_async_scheduler.py`, `webcompy_server/ports/_async_scheduler.py`, `aio/_aio.py` (`_aio_run_browser`, `_aio_run_worker`, `_aio_run_server`, `_aio_run_task`), `webcompy_data/cache.py`, `webcompy_data_server/cache.py`, `webcompy_testing/_renderer.py`, `webcompy_testing/_worker.py` (peer tasks, `task_runner`)

Direct creation SHALL be permitted only where a port registers the task, an aio or test-double runner retains it or runs a no-context fallback, or a shielded singleflight entry shares it.

#### Scenario: [Contract] Singleflight caches create a real shielded task

- **WHEN** `ClientQueryCache` or `ServerCacheStore` deduplicates concurrent calls for one key
- **THEN** a real task SHALL be created and shielded even when the injected scheduler is the fake port

#### Scenario: [Contract] Worker runner retains its direct task

- **WHEN** `_aio_run_worker` runs without an injected scheduler
- **THEN** it SHALL create the task with `asyncio.ensure_future`, retain it until completion, and emit no missing-context warning

### Requirement: Owner-retained long-lived tasks outside the port [INV-ASCHED-003]

- **Boundary**: `contract`
- **Scope**: `webcompy/worker/_pool.py` (`runner_task`, `_warm_one`), `webcompy_server/rpc/_subscriptions.py` (`_unstarted_cleanup_task`, `source_task`, `idle_task`, `sender_task`), `webcompy_server/rpc/_streams.py` (`stream_tasks`), `webcompy_server/rpc/_dispatcher.py`

Long-lived tasks SHALL be stored on the owning slot, pool, stream, subscription, or connection and cancelled or removed at owner end; the dispatcher pair SHALL be waited, then cancelled and gathered.

#### Scenario: [Contract] Owner end releases the retained task

- **WHEN** a pool slot, stream, subscription, or connection ends
- **THEN** its retained task SHALL be cancelled or discarded from the owner collection

### Requirement: Render flag recorded only by the browser port [INV-ASCHED-004]

- **Boundary**: `contract`
- **Scope**: `webcompy/ports/_browser/_async_scheduler.py` (`_registry` entries pair each task with its render flag), `webcompy_server/ports/_async_scheduler.py` (`_registry` stores tasks without the flag)

The render flag SHALL be recorded only by the browser port registry; the server port registry SHALL store tasks without the flag and drain all registered tasks regardless of it. Render scoping SHALL NOT change server drain completeness.

#### Scenario: [Contract] Server drain ignores the render flag

- **WHEN** the server port schedules render and plain tasks
- **THEN** `await_pending` SHALL drain both, while the browser port registry SHALL retain the flag per task

### Requirement: Review enforcement without an automated grep guard [INV-ASCHED-005]

- **Boundary**: `contract`
- **Scope**: pull-request review; no grep guard exists in `scripts/` or `.github/` at refresh time

No automated grep guard enforces INV-ASCHED-001. Review SHALL flag any new direct `asyncio.create_task`, `asyncio.ensure_future`, or `loop.create_task` outside the Scope of INV-ASCHED-002 and INV-ASCHED-003 as an invariant violation.

#### Scenario: [Contract] Review flags a new bare task creation

- **WHEN** a pull request adds a bare `asyncio.ensure_future` outside the INV-ASCHED-002 and INV-ASCHED-003 Scope sites
- **THEN** review SHALL flag it as an INV-ASCHED-001 violation
