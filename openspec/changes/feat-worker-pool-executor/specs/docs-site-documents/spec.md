## ADDED Requirements

### Requirement: Documentation SHALL cover WorkerPoolExecutor usage, constraints, and differentiation from contract-based WebWorker

`docs_app/documents/web_workers.md`, the generated API reference, and `docs_app/llms_preamble.md` SHALL document `WorkerPoolExecutor`, `WorkerFuture`, `as_completed`, and `use_worker_executor()`, covering: (1) same-code/same-deps vs contract `WebWorker` + `WorkerBuildConfig`, (2) top-level/`functools.partial` rules (no `lambda`/`<locals>`), (3) `"codec"` vs `"pickle"` Transferables, (4) `cancel(force=True)` and `idle_timeout`, and (5) `TestRenderer` testing.

#### Scenario: Web Workers guide documents WorkerPoolExecutor alongside contract-based WebWorker

- **WHEN** the documentation site builds and `scripts/check_llms_docs.py` runs
- **THEN** `web_workers.md`, the generated API reference, and `llms_preamble.md` SHALL document `WorkerPoolExecutor` and `use_worker_executor()` and pass all doc and link validation checks
