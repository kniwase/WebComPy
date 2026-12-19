## ADDED Requirements

### Requirement: Dual-mode E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and sub-millisecond seed resets

`e2e/core/test_data_layer_dual_mode.py` (in a `data-layer` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`) SHALL execute across both `--runtime-mode=pyodide` and `--runtime-mode=micropython-worker` (`prod` and `static`), verifying `DataServerPlugin` `WCPB` binary sync into `SqliteWorkerConnection`, `WorkerPoolExecutor` P2P access with root Pinning and `flush()` reload persistence, and `SqliteTestHarness` `deserialize()` resets.

#### Scenario: Dual-mode E2E verifies zero MicroPython main-thread binary relay and stateful SQLite E2E resets

- **WHEN** `scripts/run-e2e-tests.sh data-layer` runs with `--runtime-mode=pyodide` and `--runtime-mode=micropython-worker`
- **THEN** in `prod` mode, `WCPB` v1 binary `ArrowTableBytes` and sync batches SHALL exclude SSR `boot_app` baking and flow directly from the Pyodide App Worker to `SqliteWorkerConnection` over P2P `MessageChannel` with zero MicroPython main-thread binary relay in `micropython-worker` mode
- **AND** in both `prod` and `static` modes, concurrent `WorkerPoolExecutor` P2P writes followed by `await source.flush()` SHALL persist across page reloads without collateral worker termination on pool shutdown, while `SqliteTestHarness.reset()` resets SQL state cleanly between stateful `create -> filter -> mutate -> re-aggregate` tests and `dump_to()` produces a valid `.db` file
