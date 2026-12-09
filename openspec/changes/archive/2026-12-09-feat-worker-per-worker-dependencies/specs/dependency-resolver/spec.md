# Spec Delta: dependency-resolver

## ADDED Requirements

### Requirement: Per-worker dependencies shall be classified independently using the shared Pyodide lock
Dependency resolution (`resolve_dependencies()` and `classify_dependencies()`) SHALL resolve main-thread and per-worker dependencies independently using the single cached `pyodide-lock-{version}.json`. Each configured worker's `dependencies` or `dependencies_from` group SHALL produce its own `ClassifiedDependency` list (`WASM`, `CDN_PURE_PYTHON`, `LOCAL_PURE_PYTHON`) without adding worker-only explicit or transitive dependencies into main-thread results.

#### Scenario: Classifying worker dependencies independently from main dependencies
- **WHEN** main `WebComPyBuildConfig.dependencies` is empty and `workers["chart"].dependencies` lists `["numpy", "custom_pure_helper"]`
- **THEN** worker dependency resolution SHALL classify `numpy` as `PackageKind.WASM` and `custom_pure_helper` as `PackageKind.LOCAL_PURE_PYTHON` (or `CDN_PURE_PYTHON`) for `"chart"` alone
- **THEN** main `ClassifiedDependency` resolution SHALL remain empty

#### Scenario: Resolving worker optional dependency group from pyproject.toml
- **WHEN** `WorkerBuildConfig(dependencies_from="worker-chart")` is configured alongside `[project.optional-dependencies]` in `pyproject.toml`
- **THEN** resolver SHALL extract dependency strings from the `worker-chart` optional group and classify them with the shared Pyodide lock
- **THEN** a missing group name or missing `pyproject.toml` SHALL raise `WebComPyCliException`
