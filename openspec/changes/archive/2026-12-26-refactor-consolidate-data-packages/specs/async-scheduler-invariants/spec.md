## MODIFIED Requirements

### Requirement: Allowlisted direct creation in ports, aio runners, and singleflight caches [INV-ASCHED-002]

- **Boundary**: `contract`
- **Scope**: `ports/_browser/_async_scheduler.py`, `webcompy_server/ports/_async_scheduler.py`, `aio/_aio.py`, `webcompy/data/cache.py`, `webcompy_server/data/cache.py`, `webcompy_testing/_renderer.py`, `webcompy_testing/_worker.py`

Direct creation SHALL be permitted only where a port registers the task, an aio or test-double runner retains it or runs a no-context fallback, or a shielded singleflight entry shares it.

#### Scenario: [Contract] Singleflight caches create a real shielded task

- **WHEN** `ClientQueryCache` or `ServerCacheStore` deduplicates concurrent calls for one key
- **THEN** a real task SHALL be created and shielded even when the injected scheduler is the fake port

#### Scenario: [Contract] Worker runner retains its direct task

- **WHEN** `_aio_run_worker` runs without an injected scheduler
- **THEN** it SHALL create the task with `asyncio.ensure_future`, retain it until completion, and emit no missing-context warning
