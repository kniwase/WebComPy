# Spec Delta: lockfile

## MODIFIED Requirements

### Requirement: The lock file shall be validated against current dependencies
When loading an existing lock file, the CLI SHALL enforce exact bidirectional package-name equality between main `dependencies` and explicit top-level entries, exact worker key and explicit dependency equality under `workers`, and matching `pyscript_version` / `pyodide_version`. Additions, removals, or main/worker scope moves SHALL invalidate the lock file for regeneration, and local environment checks SHALL verify required bundled packages.

#### Scenario: Lock file matches dependencies
- **WHEN** the lock file's explicit dependencies match `AppConfig.dependencies`
- **AND** its `pyscript_version` and `pyodide_version` match the active runtime pin
- **THEN** the lock file SHALL be used as-is

#### Scenario: Lock file is stale
- **WHEN** `AppConfig.dependencies` has been modified since the lock file was generated
- **THEN** the lock file SHALL be regenerated automatically

#### Scenario: Lock file has mismatched PyScript or Pyodide version
- **WHEN** an existing lock file records a different `pyscript_version` or `pyodide_version` than the active `PYSCRIPT_VERSION` (for example `2026.3.1` / `0.29.3` when `2026.7.3` / `314.0.3` is pinned)
- **THEN** the lock file SHALL be treated as stale and regenerated automatically for the active `PYSCRIPT_VERSION`

#### Scenario: Pure-Python package missing from local environment
- **WHEN** a package listed in `pure_python_packages` with `in_pyodide_cdn=false` is not found in the local Python environment via `importlib.util.find_spec()`
- **THEN** an error SHALL be reported with the package name, the lock file version, and a suggestion to install it (e.g., `pip install <package>==<version>`)
- **AND** the build SHALL fail

#### Scenario: CDN-available pure-Python package missing locally with serve_all_deps=True
- **WHEN** a package listed in `pure_python_packages` with `in_pyodide_cdn=true` is not found in the local environment
- **AND** `serve_all_deps=True`
- **THEN** a warning SHALL be reported indicating the package will be downloaded from the Pyodide CDN
- **AND** the build SHALL continue

#### Scenario: Pure-Python package version mismatch
- **WHEN** a pure-Python package listed in `pure_python_packages` has version `X.Y.Z` in the lock file, but `importlib.metadata.version()` reports a different version
- **THEN** an error SHALL be reported indicating the version mismatch (lock file version vs. local version)
- **AND** the error SHALL suggest installing the lock file version (e.g., `pip install <package>==X.Y.Z`)
- **AND** the build SHALL fail

#### Scenario: Pure-Python package version unknown locally
- **WHEN** a pure-Python package listed in `pure_python_packages` is found locally via `importlib.util.find_spec()`, but `importlib.metadata.version()` returns `None` (version cannot be determined)
- **THEN** an error SHALL be reported indicating the version could not be determined locally
- **AND** the error SHALL include the lock file version requirement
- **AND** the build SHALL fail

#### Scenario: CDN-available pure-Python package version mismatch
- **WHEN** a pure-Python package listed in `pure_python_packages` with `in_pyodide_cdn=true` has a version in the lock file that differs from the locally installed version
- **THEN** a warning SHALL be reported indicating the version mismatch
- **AND** the build SHALL continue (the local version will be used for SSR while the CDN version is recorded in the lock file)
- **AND** the warning SHALL note that the local version will be used for SSR/SSG

#### Scenario: WASM package not locally installed
- **WHEN** a package listed in `wasm_packages` is not found in the local environment
- **THEN** a warning SHALL be reported indicating the package is needed locally for SSR/SSG
- **AND** the build SHALL continue

#### Scenario: WASM package version mismatch
- **WHEN** a WASM package listed in `wasm_packages` has a version in the lock file that differs from the locally installed version
- **THEN** a warning SHALL be reported indicating the version mismatch
- **AND** the build SHALL continue (the local version will be used for SSR/SSG)
- **AND** the warning SHALL note that the local version will be used for SSR/SSG

#### Scenario: Moving a dependency from main to a worker invalidates stale top-level entries
- **WHEN** `"numpy"` is removed from `WebComPyBuildConfig.dependencies` and added to `workers["chart"].dependencies` while an older lock file still records `"numpy"` at top level
- **THEN** `validate_lockfile()` SHALL return `False` so the lock file is regenerated without `"numpy"` in top-level `wasm_packages`

#### Scenario: Removing a worker or worker dependency triggers regeneration
- **WHEN** a worker or one of its declared dependencies is removed from `WebComPyBuildConfig.workers`
- **THEN** `validate_lockfile()` SHALL detect the mismatch between configured workers and `lockfile.workers` and return `False`

#### Scenario: Valid lockfile passes when main, worker, and runtime versions match
- **WHEN** main explicit packages, worker keys, per-worker explicit packages, `pyscript_version`, and `pyodide_version` all match active configuration
- **THEN** `validate_lockfile()` SHALL return `True`

## ADDED Requirements

### Requirement: Lock file v2 shall support optional per-worker dependency sections
`webcompy-lock.json` (`version = 2`) SHALL support an optional `"workers"` object mapping worker names to `{"wasm_packages": ..., "pure_python_packages": ...}` entries using the v2 package schemas, omitting `"workers"` when no worker dependencies exist. `export_requirements()`, `webcompy lock --sync`, and `webcompy lock --install` SHALL process the deduplicated union of main and configured worker dependencies.

#### Scenario: Omitting workers key when no worker dependencies exist
- **WHEN** an application configures `workers=None` or all configured workers declare no dependencies
- **THEN** `save_lockfile()` SHALL omit the `"workers"` key from `webcompy-lock.json` so serialized output matches existing v2 format byte-for-byte

#### Scenario: Persisting per-worker packages separately from top-level packages
- **WHEN** `workers={"chart": WorkerBuildConfig(dependencies=["numpy", "my-pure-helper"])}` is locked with empty main `dependencies`
- **THEN** `webcompy-lock.json` SHALL record `"numpy"` under `workers["chart"]["wasm_packages"]` and `"my-pure-helper"` under `workers["chart"]["pure_python_packages"]` while top-level `wasm_packages` and `pure_python_packages` remain empty

#### Scenario: Exporting, syncing, and installing main and worker dependency unions
- **WHEN** `webcompy lock --export`, `--sync`, or `--install` runs on a project with worker dependencies or `dependencies_from` groups
- **THEN** `export_requirements()` and `--install` SHALL include deduplicated pinned versions from both top-level and `workers` sections
- **THEN** `--sync` SHALL compare main entries against main dependencies/`dependencies_from` and worker entries against each worker's `dependencies` or `[project.optional-dependencies.<group>]`

### Requirement: Local environment validation shall differentiate missing worker CDN pure-Python packages
For packages appearing only in `lockfile.workers` (absent from top-level main packages), `validate_local_environment()` SHALL treat a missing local `LOCAL_PURE_PYTHON` package (`in_pyodide_cdn=False`) as an error, and SHALL emit a warning instead of an error when a worker-only `CDN_PURE_PYTHON` package (`in_pyodide_cdn=True`) is absent from the local Python environment.

#### Scenario: Missing worker-only LOCAL_PURE_PYTHON package fails validation
- **WHEN** a worker lock entry includes a `LOCAL_PURE_PYTHON` package not installed in the active environment
- **THEN** `validate_local_environment()` SHALL report a fatal validation error because local bundling is impossible

#### Scenario: Missing worker-only CDN_PURE_PYTHON package warns instead of failing
- **WHEN** a worker-only `CDN_PURE_PYTHON` package is not installed in the server/build environment
- **THEN** `validate_local_environment()` SHALL log a warning noting that SSR workers are no-ops and `InProcessWorkerPort` tests require local installation, while allowing build/lock to continue
