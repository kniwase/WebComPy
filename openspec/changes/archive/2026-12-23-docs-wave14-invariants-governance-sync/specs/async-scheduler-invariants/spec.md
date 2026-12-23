# Delta for async-scheduler-invariants

## MODIFIED Requirements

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
