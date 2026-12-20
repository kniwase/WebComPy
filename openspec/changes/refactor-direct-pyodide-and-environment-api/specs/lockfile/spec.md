# Delta Specification: lockfile

## REMOVED Requirements

### Requirement: The lock file shall use v2 schema with wasm_packages and pure_python_packages
**Reason**: Lock file schema v2 and its `pyscript_version` key are replaced by `LOCKFILE_VERSION = 3`.
**Migration**: Regenerate `webcompy-lock.json` via `webcompy lock` for v3 schema.

### Requirement: export_requirements shall include all packages from v2 lock file
**Reason**: Superseded by v3 lock file export requirements.
**Migration**: Export from a v3 `webcompy-lock.json`.

### Requirement: Lock file v2 shall support optional per-worker dependency sections
**Reason**: Superseded by v3 lock file per-worker dependency requirements.
**Migration**: Retain `"workers"` under `version = 3` without `pyscript_version`.

### Requirement: The lock file shall be validated against current dependencies
**Reason**: Superseded by direct-Pyodide v3 dependency and `pyodide_version` validation without `pyscript_version`.
**Migration**: Validate `webcompy-lock.json` (`version = 3`) against `pyodide_version` and explicit main/worker dependencies.

### Requirement: wasm_packages shall contain only WASM packages
**Reason**: Superseded by `#wc-manifest` `pyodide.packages` wording replacing `py-config.packages`.
**Migration**: Record WASM-only packages in `wasm_packages` loaded via `#wc-manifest` `pyodide.packages`.

## MODIFIED Requirements

### Requirement: pure_python_packages shall contain all pure-Python packages with CDN metadata
`pure_python_packages` SHALL contain all pure-Python dependencies regardless of CDN availability. Entries for CDN-available packages SHALL include `in_pyodide_cdn: true` with `pyodide_file_name` and `pyodide_sha256` for download. Entries for local-only packages SHALL have `in_pyodide_cdn: false`.

#### Scenario: CDN-available pure-Python package entry
- **WHEN** a pure-Python package `httpx` is available in the Pyodide CDN
- **THEN** the entry SHALL include `in_pyodide_cdn: true`, `pyodide_file_name: "httpx-0.28.1-py3-none-any.whl"`, and `pyodide_sha256`
- **AND** `serve_all_deps=True` SHALL cause this package to be downloaded at build time

#### Scenario: Local-only pure-Python package entry
- **WHEN** a pure-Python package `flask` is NOT available in the Pyodide CDN
- **THEN** the entry SHALL include `in_pyodide_cdn: false`
- **AND** it SHALL NOT have `pyodide_file_name` or `pyodide_sha256`
- **AND** this package SHALL always be bundled from local installation

#### Scenario: Pure-Python CDN package is bundled when serve_all_deps=True
- **WHEN** `serve_all_deps=True` and a pure-Python package has `in_pyodide_cdn: true`
- **THEN** the build system SHALL download the wheel, verify SHA256, extract, and bundle it

#### Scenario: Pure-Python CDN package is loaded from CDN when serve_all_deps=False
- **WHEN** `serve_all_deps=False` and a pure-Python package has `in_pyodide_cdn: true`
- **THEN** the package name SHALL be included in `#wc-manifest` `pyodide.packages` for CDN loading
- **AND** the package SHALL NOT be bundled

### Requirement: The lock file shall support querying CDN-available pure-Python package names
`get_cdn_pure_python_package_names(lockfile)` SHALL return the names of pure-Python packages with `in_pyodide_cdn=True`. This is used when `serve_all_deps=False` to generate the `#wc-manifest` `pyodide.packages` list.

#### Scenario: Querying CDN pure-Python names
- **WHEN** a lock file contains `pure_python_packages` with `httpx (in_pyodide_cdn=true)` and `flask (in_pyodide_cdn=false)`
- **THEN** `get_cdn_pure_python_package_names()` SHALL return `["httpx"]`

### Requirement: The lock file shall record the runtime serving mode
`webcompy-lock.json` SHALL include a `runtime_serving` field indicating whether direct Pyodide runtime assets are served from CDN or locally.

#### Scenario: Lock file with local runtime serving
- **WHEN** a lock file is generated with `runtime_serving="local"`
- **THEN** the lock file SHALL contain `"runtime_serving": "local"`
- **AND** the lock file SHALL include a `runtime_assets` section

#### Scenario: Lock file with CDN runtime serving (default)
- **WHEN** a lock file is generated with `runtime_serving="cdn"` (default)
- **THEN** the lock file SHALL contain `"runtime_serving": "cdn"`
- **AND** the `runtime_assets` section SHALL NOT be present

### Requirement: The lockfile shall record all runtime assets
When `runtime_serving="local"`, the lockfile SHALL record the 5 direct-Pyodide core files (`get_pyodide_runtime_assets(pyodide_version)`) in `runtime_assets` (omitting retired PyScript `.js`/`.css` files; wheel-bundled TypeScript `_runtime/` bundles are not CDN-downloaded lockfile entries). Each entry SHALL map filename to `{"url": ..., "sha256": ...}` with progressive `null` -> verified SHA-256 population.

#### Scenario: Initial lockfile generation with runtime_serving=local
- **WHEN** `webcompy lock` is run with `runtime_serving="local"` (or `standalone=True`)
- **THEN** the lockfile SHALL contain `runtime_assets` entries for the 5 Pyodide core files with `url` set and `sha256: null` until files are downloaded

#### Scenario: Lockfile updated after generate/start downloads bundle
- **WHEN** `webcompy generate` or `webcompy start` runs with `runtime_serving="local"` and downloads Pyodide runtime assets
- **THEN** `runtime_assets` SHALL record all 5 downloaded Pyodide core files with computed `sha256` hashes

#### Scenario: Lockfile regeneration when stale bundle files
- **WHEN** an existing lockfile contains stale or incomplete `runtime_assets` entries
- **AND** `webcompy generate` or `webcompy start` runs with `runtime_serving="local"`
- **THEN** `verify_and_update_runtime_assets()` SHALL replace `runtime_assets` with the complete set of downloaded Pyodide core files and verified SHA-256 hashes

#### Scenario: Runtime assets absent in CDN mode
- **WHEN** a lock file is generated with `runtime_serving="cdn"`
- **THEN** the `runtime_assets` section SHALL NOT be present

## ADDED Requirements

### Requirement: The lock file shall use v3 schema with wasm_packages and pure_python_packages
`webcompy-lock.json` (version-controlled beside `webcompy_config.py`) SHALL use `LOCKFILE_VERSION = 3`, omitting `pyscript_version` and recording `pyodide_version`, `wasm_packages`, and `pure_python_packages` (classified by `PackageKind`, with CDN metadata fields). Loading a v2 lock file SHALL fail fast instructing regeneration via `webcompy lock`; v1 (or other legacy versions) SHALL return `None` to trigger regeneration.

#### Scenario: Lock file generated on first run
- **WHEN** a developer runs `webcompy start` or `webcompy generate` without an existing lock file
- **THEN** the lock file SHALL be automatically generated and saved with `version: 3`, no `pyscript_version` key, `PackageKind`-classified `wasm_packages` / `pure_python_packages`, and `in_pyodide_cdn`, `pyodide_file_name`, and `pyodide_sha256` metadata for CDN-available pure-Python packages

#### Scenario: v3 lock file schema
- **WHEN** a v3 lock file is generated
- **THEN** it SHALL contain `version: 3`, `pyodide_version`, `wasm_packages`, and `pure_python_packages`, and SHALL omit `pyscript_version`

#### Scenario: v1 lock file rejection
- **WHEN** `load_lockfile()` encounters a lock file with `version: 1`
- **THEN** it SHALL return `None` and the build system SHALL regenerate the lock file for v3

#### Scenario: Loading a legacy v2 lockfile fails clearly
- **WHEN** `load_lockfile()` encounters a lockfile with `version = 2`
- **THEN** WebComPy fails fast with a clear error message stating that lockfile v2 is unsupported and must be regenerated via `webcompy lock`

### Requirement: export_requirements shall include all packages from v3 lock file
`export_requirements()` SHALL write `requirements.txt` containing pinned versions for all packages in `pure_python_packages` and `wasm_packages` from the v3 lock file (needed locally for SSR/SSG), resolving project root via `pyproject.toml` unless `LockfileSyncConfig.requirements_path` is set.

#### Scenario: Exporting all packages from v3 lock file
- **WHEN** a developer runs `webcompy lock --export` on a v3 lock file containing `wasm_packages` (`numpy`) and `pure_python_packages` (`httpx`, `flask`)
- **THEN** `requirements.txt` SHALL contain `numpy==<version>`, `httpx==<version>`, and `flask==<version>`

#### Scenario: Exporting requirements when project root is auto-discovered
- **WHEN** a developer runs `webcompy lock --export` and `LockfileSyncConfig.requirements_path` is not set
- **THEN** the project root SHALL be discovered by walking up from `app_package_path` until `pyproject.toml` is found and `requirements.txt` written there

#### Scenario: Exporting requirements with explicit path configuration
- **WHEN** `LockfileSyncConfig(requirements_path="../requirements.txt")` is set in `webcompy_server_config.py`
- **THEN** the requirements file SHALL be written relative to `app_package_path` and auto-discovery skipped

#### Scenario: Exporting requirements with no pyproject.toml found
- **WHEN** `LockfileSyncConfig.requirements_path` is not set and no `pyproject.toml` is found above `app_package_path`
- **THEN** an error SHALL instruct the developer to set `LockfileSyncConfig.requirements_path` in `webcompy_server_config.py`

#### Scenario: Exporting requirements with no lock file
- **WHEN** a developer runs `webcompy lock --export` without an existing lock file
- **THEN** an error SHALL report that the lock file must be generated first via `webcompy lock`

### Requirement: Lock file v3 shall support optional per-worker dependency sections
`webcompy-lock.json` (`version = 3`) SHALL support an optional `"workers"` object mapping worker names to `{"wasm_packages": ..., "pure_python_packages": ...}` entries (omitting `"workers"` when empty). `export_requirements()`, `webcompy lock --sync`, and `webcompy lock --install` SHALL process the deduplicated union of main and configured worker dependencies.

#### Scenario: Omitting workers key when no worker dependencies exist
- **WHEN** an application configures `workers=None` or all configured workers declare no dependencies
- **THEN** `save_lockfile()` SHALL omit `"workers"` from `webcompy-lock.json`

#### Scenario: Persisting per-worker packages separately from top-level packages
- **WHEN** `workers={"chart": WorkerBuildConfig(dependencies=["numpy", "my-pure-helper"])}` is locked with empty main `dependencies`
- **THEN** `webcompy-lock.json` SHALL record `"numpy"` under `workers["chart"]["wasm_packages"]` and `"my-pure-helper"` under `workers["chart"]["pure_python_packages"]` while top-level package maps remain empty

#### Scenario: Exporting, syncing, and installing main and worker dependency unions
- **WHEN** `webcompy lock --export`, `--sync`, or `--install` runs on a project with worker dependencies or `dependencies_from` groups
- **THEN** `--export` and `--install` SHALL use the deduplicated union of main and `workers` entries, and `--sync` SHALL compare main and per-worker scopes independently

### Requirement: The lock file shall be validated against current v3 dependencies and pyodide_version
When loading a v3 lock file, the CLI SHALL enforce exact bidirectional package-name equality between main `dependencies` and top-level entries, exact worker key and per-worker explicit dependency equality under `workers`, matching `pyodide_version` (no `pyscript_version`), and local environment verification for required packages.

#### Scenario: Lock file matches dependencies
- **WHEN** the lock file's explicit dependencies match `AppConfig.dependencies` and its `pyodide_version` matches the active runtime pin
- **THEN** the lock file SHALL be used as-is

#### Scenario: Lock file is stale
- **WHEN** `AppConfig.dependencies` has been modified since the lock file was generated
- **THEN** the lock file SHALL be regenerated automatically

#### Scenario: Lock file has mismatched Pyodide version
- **WHEN** an existing lock file records a different `pyodide_version` than the active `PYODIDE_VERSION`
- **THEN** the lock file SHALL be treated as stale and regenerated automatically for the active `PYODIDE_VERSION`

#### Scenario: Pure-Python package missing from local environment
- **WHEN** a package in `pure_python_packages` with `in_pyodide_cdn=false` is not found via `importlib.util.find_spec()`
- **THEN** an error naming the package, lock version, and `pip install` suggestion SHALL fail the build

#### Scenario: CDN-available pure-Python package missing locally with serve_all_deps=True
- **WHEN** a package in `pure_python_packages` with `in_pyodide_cdn=true` is missing locally and `serve_all_deps=True`
- **THEN** a warning SHALL note it will be downloaded from Pyodide CDN and the build SHALL continue

#### Scenario: Pure-Python package version mismatch
- **WHEN** a local non-CDN pure-Python package version from `importlib.metadata.version()` differs from the lock file version `X.Y.Z`
- **THEN** an error reporting the mismatch and suggesting `pip install <package>==X.Y.Z` SHALL fail the build

#### Scenario: Pure-Python package version unknown locally
- **WHEN** a non-CDN pure-Python package is found via `find_spec()` but `importlib.metadata.version()` returns `None`
- **THEN** an error naming the lock file version requirement SHALL fail the build

#### Scenario: CDN-available pure-Python package version mismatch
- **WHEN** a package with `in_pyodide_cdn=true` has a different local version than recorded in the lock file
- **THEN** a warning SHALL note the local version is used for SSR/SSG and the build SHALL continue

#### Scenario: WASM package not locally installed
- **WHEN** a package in `wasm_packages` is not installed locally
- **THEN** a warning SHALL note it is needed locally for SSR/SSG and the build SHALL continue

#### Scenario: WASM package version mismatch
- **WHEN** a package in `wasm_packages` has a different local version than recorded in the lock file
- **THEN** a warning SHALL note the local version is used for SSR/SSG and the build SHALL continue

#### Scenario: Moving a dependency from main to a worker invalidates stale top-level entries
- **WHEN** `"numpy"` moves from `WebComPyBuildConfig.dependencies` to `workers["chart"].dependencies` while an older lock file records it at top level
- **THEN** `validate_lockfile()` SHALL return `False` so the lock file is regenerated without top-level `"numpy"`

#### Scenario: Removing a worker or worker dependency triggers regeneration
- **WHEN** a worker or one of its declared dependencies is removed from `WebComPyBuildConfig.workers`
- **THEN** `validate_lockfile()` SHALL return `False`

#### Scenario: Valid lockfile passes when main, worker, and runtime versions match
- **WHEN** main explicit packages, worker keys, per-worker explicit packages, and `pyodide_version` all match active configuration
- **THEN** `validate_lockfile()` SHALL return `True`

### Requirement: wasm_packages shall contain only WASM packages loaded via #wc-manifest
`wasm_packages` SHALL contain only WASM packages loaded from the Pyodide CDN by name via `#wc-manifest` `pyodide.packages`. Pure-Python packages available in the Pyodide CDN SHALL NOT appear in `wasm_packages`.

#### Scenario: WASM package entry in v3 lock file
- **WHEN** a dependency `numpy` is a WASM package
- **THEN** it SHALL be recorded in `wasm_packages` with `version`, `file_name`, and `source`

#### Scenario: Pure-Python CDN package not in wasm_packages
- **WHEN** a dependency `httpx` is a pure-Python package in the Pyodide CDN
- **THEN** it SHALL NOT appear in `wasm_packages` and SHALL appear in `pure_python_packages`
