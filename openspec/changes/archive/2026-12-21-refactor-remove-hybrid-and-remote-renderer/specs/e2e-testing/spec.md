# Delta Specification: e2e-testing

## REMOVED Requirements

### Requirement: Dual-mode E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and sub-millisecond seed resets
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: E2E suite shall support dual runtime_mode execution across prod and static serving modes
**Reason**: The `--runtime-mode` flag and `e2e/core/test_hybrid_runtime.py` are retired with the MicroPython renderer and Remote DOM runtime.
**Migration**: Run `scripts/run-e2e-tests.sh` against the single Pyodide runtime across `prod` and `static` serving modes.

## ADDED Requirements

### Requirement: Data-layer E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and seed resets

`e2e/core/test_data_layer_dual_mode.py` (in a `data-layer` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`) SHALL execute across both `prod` and `static` serving modes, verifying `DataServerPlugin` `WCPB` binary sync into `SqliteWorkerConnection`, `WorkerPoolExecutor` P2P access with root Pinning and `flush()` reload persistence, and `SqliteTestHarness` `deserialize()` resets.

#### Scenario: Data-layer E2E verifies WCPB binary sync and stateful SQLite E2E resets

- **WHEN** `scripts/run-e2e-tests.sh data-layer` runs in `prod` and `static` serving modes
- **THEN** in `prod` mode, `WCPB` v1 binary `ArrowTableBytes` and sync batches SHALL exclude SSR `boot_app` baking and sync into `SqliteWorkerConnection`
- **AND** in both `prod` and `static` modes, concurrent `WorkerPoolExecutor` P2P writes followed by `await source.flush()` SHALL persist across page reloads without collateral worker termination on pool shutdown, while `SqliteTestHarness.reset()` resets SQL state cleanly between stateful `create -> filter -> mutate -> re-aggregate` tests and `dump_to()` produces a valid `.db` file
