# Spec Delta

## ADDED Requirements

### Requirement: pure_python_packages shall contain all pure-Python packages with CDN metadata [REQ-LOCK-001]

- **Boundary**: `contract`

`pure_python_packages` SHALL contain every pure-Python dependency. An entry with `in_pyodide_cdn: true` SHALL include `pyodide_file_name` and `pyodide_sha256`; an entry with `in_pyodide_cdn: false` SHALL omit both fields.

#### Scenario: [Contract] CDN-available pure-Python package entry

- **WHEN** pure-Python package `httpx` is available in the Pyodide CDN
- **THEN** its entry SHALL include `in_pyodide_cdn: true`, `pyodide_file_name: "httpx-0.28.1-py3-none-any.whl"`, and `pyodide_sha256`

#### Scenario: [Contract] Local-only pure-Python package entry

- **WHEN** pure-Python package `flask` is not available in the Pyodide CDN
- **THEN** its entry SHALL include `in_pyodide_cdn: false`
- **AND** it SHALL NOT have `pyodide_file_name` or `pyodide_sha256`
- **AND** it SHALL always be bundled from the local installation

#### Scenario: [Contract] Pure-Python CDN package is bundled when serve_all_deps=True

- **WHEN** `serve_all_deps=True` and a pure-Python package has `in_pyodide_cdn: true`
- **THEN** the build SHALL download the wheel, verify its SHA-256, extract it, and bundle it

#### Scenario: [Contract] Pure-Python CDN package is loaded from CDN when serve_all_deps=False

- **WHEN** `serve_all_deps=False` and a pure-Python package has `in_pyodide_cdn: true`
- **THEN** its name SHALL be included in `#wc-manifest` `pyodide.packages` for CDN loading
- **AND** it SHALL NOT be bundled

### Requirement: The lock file shall be version-controlled for reproducibility [REQ-LOCK-002]

- **Boundary**: `api`

`webcompy-lock.json` SHALL be committed to version control and SHALL NOT be listed in `.gitignore`; a committed lock file SHALL give every clone the same dependency classification and versions without re-resolution.

#### Scenario: [API] Lock file committed to version control

- **WHEN** a lock file is generated with `webcompy lock` or by auto-generation
- **THEN** it SHALL be committed to the project repository
- **AND** every clone SHALL get the same dependency classification without re-resolving

#### Scenario: [API] Lock file in CI

- **WHEN** CI runs `webcompy generate` with a committed lock file whose dependencies and `pyodide_version` still match
- **THEN** the lock file SHALL be used as-is with no re-resolution

### Requirement: The lock file position shall be in the app package directory alongside webcompy_config.py [REQ-LOCK-003]

- **Boundary**: `contract`

The lock file SHALL be stored as `webcompy-lock.json` in the app package directory, the directory containing `webcompy_config.py`.

#### Scenario: [Contract] Finding the lock file path

- **WHEN** the app package directory is `myapp/` and it contains `webcompy_config.py`
- **THEN** the lock file path SHALL be `myapp/webcompy-lock.json`

### Requirement: The lock file shall support querying CDN-available pure-Python package names [REQ-LOCK-004]

- **Boundary**: `api`

`get_cdn_pure_python_package_names()` SHALL return the names of `pure_python_packages` entries with `in_pyodide_cdn: true`, excluding entries with `false`, to supply `#wc-manifest` `pyodide.packages` when `serve_all_deps=False`.

#### Scenario: [API] Querying CDN pure-Python names

- **WHEN** `pure_python_packages` contains `httpx` with `in_pyodide_cdn: true` and `flask` with `in_pyodide_cdn: false`
- **THEN** the query SHALL return exactly `["httpx"]`

### Requirement: get_bundled_deps shall consider serve_all_deps [REQ-LOCK-005]

- **Boundary**: `api`

`get_bundled_deps()` SHALL return only `pure_python_packages` entries with `in_pyodide_cdn: false` whose local package directory exists, for both `serve_all_deps=True` and `serve_all_deps=False`; CDN-available and WASM entries SHALL NOT be returned.

#### Scenario: [API] get_bundled_deps with serve_all_deps=True

- **WHEN** `serve_all_deps=True`
- **THEN** `get_bundled_deps()` SHALL return only `in_pyodide_cdn: false` entries with a local package directory
- **AND** CDN packages to be downloaded SHALL be handled through the download path, not this result

#### Scenario: [API] get_bundled_deps with serve_all_deps=False

- **WHEN** `serve_all_deps=False`
- **THEN** `get_bundled_deps()` SHALL return only `in_pyodide_cdn: false` entries with a local package directory

### Requirement: The lock file shall support comparison with external dependency specifications [REQ-LOCK-006]

- **Boundary**: `api`

`webcompy lock --sync` SHALL discover `requirements.txt` and `pyproject.toml` at the project root, compare their entries with the lock file, and report matches, mismatches, unpinned entries, and extra entries without modifying the lock file.

#### Scenario: [API] Sync from requirements.txt with matching versions

- **WHEN** `webcompy lock --sync` runs, `requirements.txt` exists at the project root, and all its entries match the lock file versions
- **THEN** the report SHALL state that each pinned entry matches its lock file version

#### Scenario: [API] Sync from requirements.txt with version mismatches

- **WHEN** `requirements.txt` has `markupsafe==3.0.2` and the lock file has `markupsafe` version `2.1.5`
- **THEN** the report SHALL state the mismatch with lock `2.1.5` and requirements.txt `3.0.2`
- **AND** it SHALL suggest `pip install markupsafe==2.1.5`

#### Scenario: [API] Sync from requirements.txt with extra entries

- **WHEN** `requirements.txt` contains a package absent from the lock file
- **THEN** the report SHALL list that package as not in the lock file

#### Scenario: [API] Sync from pyproject.toml with sync_group

- **WHEN** `LockfileSyncConfig(sync_group="browser")` is set and `pyproject.toml` has `[project.optional-dependencies]` with a `browser` key
- **THEN** the comparison SHALL use `[project.optional-dependencies.browser]` entries
- **AND** it SHALL NOT compare `[project.dependencies]` entries

#### Scenario: [API] Sync from pyproject.toml without sync_group

- **WHEN** `LockfileSyncConfig.sync_group` is `None`
- **THEN** the comparison SHALL use `[project.dependencies]` entries

#### Scenario: [API] Sync from pyproject.toml with version ranges

- **WHEN** `[project.dependencies]` contains `requests>=2.31`
- **THEN** the report SHALL state that `requests` is not pinned
- **AND** it SHALL suggest pinning `requests` to the lock file version

#### Scenario: [API] Sync with both requirements.txt and pyproject.toml

- **WHEN** both `requirements.txt` and `pyproject.toml` exist at the project root
- **THEN** the comparison SHALL cover both sources
- **AND** results SHALL be reported in separate sections per source

### Requirement: The lock file shall support installing dependencies from the lock file [REQ-LOCK-007]

- **Boundary**: `api`

`webcompy lock --install` SHALL require an existing lock file, export its pinned dependencies to the discovered `requirements.txt`, and install them with `uv` when `uv` is on PATH, otherwise with the active interpreter `pip`; a non-zero installer exit code SHALL be propagated.

#### Scenario: [API] Installing dependencies from lock file with uv available

- **WHEN** `webcompy lock --install` runs and `uv` is on PATH
- **THEN** a `requirements.txt` SHALL be generated by export
- **AND** `uv pip install -r {path}` SHALL be executed
- **AND** its exit code SHALL be propagated on failure

#### Scenario: [API] Installing dependencies with pip fallback

- **WHEN** `webcompy lock --install` runs and `uv` is not on PATH
- **THEN** the active interpreter `pip install -r {path}` SHALL be executed
- **AND** its exit code SHALL be propagated on failure

#### Scenario: [API] Install with no lock file

- **WHEN** `webcompy lock --install` runs without an existing lock file
- **THEN** an error SHALL state that the lock file must be generated first with `webcompy lock`
- **AND** the exit code SHALL be `1`

### Requirement: Project root discovery shall use pyproject.toml as boundary [REQ-LOCK-008]

- **Boundary**: `api`

Project-root discovery SHALL walk upward from the app package directory to the first directory containing `pyproject.toml`; `requirements.txt` and `pyproject.toml` SHALL be searched there. When `requirements_path` is configured, discovery SHALL be skipped and that path SHALL be used.

#### Scenario: [API] Project root found via pyproject.toml

- **WHEN** the app package is `project/my_app/` and `project/pyproject.toml` exists
- **THEN** the project root SHALL be `project/`
- **AND** `requirements.txt` and `pyproject.toml` SHALL be searched in `project/`

#### Scenario: [API] Project root not found

- **WHEN** no `pyproject.toml` exists at or above the app package directory
- **THEN** an error SHALL instruct setting `LockfileSyncConfig.requirements_path` in `webcompy_config.py`

#### Scenario: [API] Explicit path overrides auto-discovery

- **WHEN** `LockfileSyncConfig(requirements_path="../requirements.txt")` is set
- **THEN** the path SHALL be resolved relative to the app package directory
- **AND** no upward directory walk SHALL be performed

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig [REQ-LOCK-009]

- **Boundary**: `api`

When auto-discovery finds the project root during `--export` and no `requirements_path` is configured, the relative `requirements_path` SHALL be recorded as `lockfile_sync_config` in `webcompy_config.py`; later runs SHALL use the recorded path without re-discovery.

#### Scenario: [API] Recording discovered path

- **WHEN** `webcompy lock --export` runs first with `requirements_path` unset and discovery finds the project root
- **THEN** `LockfileSyncConfig(requirements_path='<relative path>')` SHALL be written to `webcompy_config.py` as `lockfile_sync_config`

#### Scenario: [API] Using recorded path on subsequent runs

- **WHEN** `webcompy lock --export` runs again with `requirements_path` already set
- **THEN** the recorded path SHALL be used without re-running discovery

### Requirement: The lock file shall record the WASM serving mode and local asset metadata [REQ-LOCK-010]

- **Boundary**: `contract`

`webcompy-lock.json` SHALL include `wasm_serving`, `"cdn"` by default or `"local"`. `wasm_packages` entries SHALL contain `version`, `file_name`, and `source`, plus `sha256` when known; in `"local"` mode a known `sha256` SHALL verify the downloaded file.

#### Scenario: [Contract] Lock file with local WASM serving

- **WHEN** a lock file is generated with `wasm_serving="local"` and a WASM entry has a known `sha256`
- **THEN** the lock file SHALL contain `"wasm_serving": "local"`
- **AND** that entry SHALL include `file_name` and `sha256` for download verification

#### Scenario: [Contract] Lock file with CDN WASM serving

- **WHEN** a lock file is generated with the default `wasm_serving="cdn"`
- **THEN** the lock file SHALL contain `"wasm_serving": "cdn"`
- **AND** WASM entries SHALL include `file_name` with no build-time download verification required

### Requirement: The lock file shall record the runtime serving mode [REQ-LOCK-011]

- **Boundary**: `contract`

`webcompy-lock.json` SHALL include `runtime_serving`, `"cdn"` by default or `"local"`, indicating whether direct-Pyodide runtime assets are served from the CDN or locally.

#### Scenario: [Contract] Lock file with local runtime serving

- **WHEN** a lock file is generated with `runtime_serving="local"`
- **THEN** it SHALL contain `"runtime_serving": "local"`
- **AND** it SHALL include a `runtime_assets` section

#### Scenario: [Contract] Lock file with CDN runtime serving

- **WHEN** a lock file is generated with the default `runtime_serving="cdn"`
- **THEN** it SHALL contain `"runtime_serving": "cdn"`
- **AND** the `runtime_assets` section SHALL NOT be present

### Requirement: The lockfile shall record all runtime assets [REQ-LOCK-012]

- **Boundary**: `contract`

When `runtime_serving="local"`, `runtime_assets` SHALL contain the 5 core files for the active `pyodide_version`, each mapping a filename to `{"url": ..., "sha256": ...}`; `sha256` SHALL be `null` at generation and SHALL hold the verified SHA-256 after download.

#### Scenario: [Contract] Initial lockfile generation with runtime_serving=local

- **WHEN** `webcompy lock` runs with `runtime_serving="local"` or `standalone=True`
- **THEN** `runtime_assets` SHALL contain the 5 core files with `url` set and `sha256: null` until download

#### Scenario: [Contract] Lockfile updated after generate/start downloads bundle

- **WHEN** `webcompy generate` or `webcompy start` downloads runtime assets with `runtime_serving="local"`
- **THEN** `runtime_assets` SHALL record all 5 downloaded core files with computed `sha256` hashes

#### Scenario: [Contract] Lockfile regeneration when stale bundle files

- **WHEN** an existing lock file has stale or incomplete `runtime_assets` and `webcompy generate` or `webcompy start` runs with `runtime_serving="local"`
- **THEN** `runtime_assets` SHALL be replaced with the complete downloaded set and verified SHA-256 hashes

#### Scenario: [Contract] Runtime assets absent in CDN mode

- **WHEN** a lock file is generated with `runtime_serving="cdn"`
- **THEN** the `runtime_assets` section SHALL NOT be present

### Requirement: The lock file shall record the standalone flag [REQ-LOCK-013]

- **Boundary**: `contract`

When `standalone=True`, `webcompy-lock.json` SHALL contain `"standalone": true` with resolved `wasm_serving` and `runtime_serving` of `"local"` and a populated `runtime_assets`; no `standalone_assets` section SHALL be written. Otherwise `standalone` SHALL be `false`.

#### Scenario: [Contract] Lock file with standalone mode

- **WHEN** a lock file is generated with `standalone=True`
- **THEN** it SHALL contain `"standalone": true`, `"wasm_serving": "local"`, and `"runtime_serving": "local"`
- **AND** `runtime_assets` SHALL be populated

#### Scenario: [Contract] Lock file without standalone mode

- **WHEN** a lock file is generated without standalone mode
- **THEN** the `standalone` field SHALL be `false`

### Requirement: The lock file shall reflect the current standalone mode when regenerated [REQ-LOCK-014]

- **Boundary**: `contract`

When a lock file is generated or regenerated, `standalone`, `wasm_serving`, `runtime_serving`, and `runtime_assets` SHALL reflect the resolved modes for that generation. A configuration switch alone SHALL NOT rewrite an existing lock file that still matches `pyodide_version` and explicit dependencies.

#### Scenario: [Contract] Regenerating lock file after switching from standalone to non-standalone

- **WHEN** a lock file generated with `standalone=True` is regenerated with `standalone=False`
- **THEN** `standalone` SHALL be `false`, `wasm_serving` SHALL be `"cdn"`, and `runtime_serving` SHALL be `"cdn"`
- **AND** `runtime_assets` SHALL be omitted

#### Scenario: [Contract] Regenerating lock file after switching from non-standalone to standalone

- **WHEN** a lock file generated with `standalone=False` is regenerated with `standalone=True`
- **THEN** `standalone` SHALL be `true`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"`
- **AND** `runtime_assets` SHALL be populated with URLs for all runtime assets

### Requirement: Local environment validation shall differentiate missing worker CDN pure-Python packages [REQ-LOCK-015]

- **Boundary**: `api`

For a package present only under `workers.<name>` and absent from top-level `pure_python_packages`, validation SHALL error when a local-only entry (`in_pyodide_cdn: false`) is missing locally and SHALL warn without failing when a CDN-available entry (`in_pyodide_cdn: true`) is missing locally.

#### Scenario: [API] Missing worker-only LOCAL_PURE_PYTHON package fails validation

- **WHEN** a worker entry has a local-only package absent from the active environment
- **THEN** validation SHALL report an error naming the package and its lock file version

#### Scenario: [API] Missing worker-only CDN_PURE_PYTHON package warns instead of failing

- **WHEN** a worker-only CDN-available package is absent from the local environment
- **THEN** validation SHALL emit a worker-prefixed warning noting SSR workers are no-ops and in-process worker tests need a local install
- **AND** the build SHALL continue

### Requirement: Lockfile resolution and sync shall support external worker package manifests [REQ-LOCK-016]

- **Boundary**: `contract`

Resolution SHALL persist an external worker's third-party dependencies under `workers.<name>`, omitting empty worker entries and an empty `workers` object. `--sync` SHALL compare that worker entry against the external package's own `pyproject.toml`, ignoring framework, main-app, and self package names.

#### Scenario: [Contract] Omitting empty worker section when external worker has no third-party dependencies

- **WHEN** an external worker with `package_path="../workers/pure_ext"` declares only `webcompy` or zero dependencies
- **THEN** the lock file SHALL omit `"pure_ext"` from `"workers"` and SHALL omit `"workers"` if empty
- **AND** build packaging SHALL still bundle the external package archive

#### Scenario: [Contract] Syncing lockfile entries against external worker pyproject.toml

- **WHEN** `webcompy lock --sync` runs for an external worker configured with `package_path`
- **THEN** it SHALL compare `workers[worker_name]` against that worker's `pyproject.toml` `[project.dependencies]` or its `dependencies_from` group
- **AND** it SHALL NOT compare against the main app `pyproject.toml` for that worker

### Requirement: The lock file shall use v3 schema with wasm_packages and pure_python_packages [REQ-LOCK-017]

- **Boundary**: `contract`

`webcompy-lock.json` SHALL use `version: 3` with `pyodide_version`, `wasm_packages`, and `pure_python_packages`, and SHALL NOT contain `pyscript_version`. Loading `version: 2` SHALL raise an error requiring regeneration with `webcompy lock`; any other non-3 version SHALL be treated as absent and regenerated.

#### Scenario: [Contract] Lock file generated on first run

- **WHEN** `webcompy start` or `webcompy generate` runs without an existing lock file
- **THEN** a lock file SHALL be generated and saved with `version: 3` and no `pyscript_version` key
- **AND** CDN-available pure-Python entries SHALL include `in_pyodide_cdn`, `pyodide_file_name`, and `pyodide_sha256`

#### Scenario: [Contract] v3 lock file schema

- **WHEN** a v3 lock file is generated
- **THEN** it SHALL contain `version: 3`, `pyodide_version`, `wasm_packages`, and `pure_python_packages`
- **AND** it SHALL omit `pyscript_version`

#### Scenario: [Contract] v1 lock file rejection

- **WHEN** the lock file has `version: 1`
- **THEN** it SHALL be treated as absent
- **AND** the build SHALL regenerate it as v3

#### Scenario: [Contract] Version 2 lock file fails with regeneration error

- **WHEN** the lock file has `version: 2`
- **THEN** loading SHALL raise an error stating version 2 is unsupported and must be regenerated with `webcompy lock`
- **AND** the `webcompy lock` regeneration path SHALL replace it with a `version: 3` file

### Requirement: export_requirements shall include all packages from v3 lock file [REQ-LOCK-018]

- **Boundary**: `api`

`webcompy lock --export` SHALL write the discovered `requirements.txt` with `name==version` for every top-level `pure_python_packages` and `wasm_packages` entry in the v3 lock file, unless `requirements_path` is configured.

#### Scenario: [API] Exporting all packages from v3 lock file

- **WHEN** `--export` runs on a v3 lock file with `wasm_packages` (`numpy`) and `pure_python_packages` (`httpx`, `flask`)
- **THEN** `requirements.txt` SHALL contain `numpy==<version>`, `httpx==<version>`, and `flask==<version>`

#### Scenario: [API] Exporting requirements when project root is auto-discovered

- **WHEN** `--export` runs with `requirements_path` unset
- **THEN** the project root SHALL be found by walking up to `pyproject.toml` and `requirements.txt` SHALL be written there

#### Scenario: [API] Exporting requirements with explicit path configuration

- **WHEN** `LockfileSyncConfig(requirements_path="../requirements.txt")` is set in `webcompy_config.py`
- **THEN** the file SHALL be written relative to the app package directory with auto-discovery skipped

#### Scenario: [API] Exporting requirements with no pyproject.toml found

- **WHEN** `requirements_path` is unset and no `pyproject.toml` exists at or above the app package directory
- **THEN** an error SHALL instruct setting `LockfileSyncConfig.requirements_path` in `webcompy_config.py`

#### Scenario: [API] Exporting requirements with no lock file

- **WHEN** `--export` runs without an existing lock file
- **THEN** an error SHALL report that the lock file must be generated first with `webcompy lock`

### Requirement: Lock file v3 shall support optional per-worker dependency sections [REQ-LOCK-019]

- **Boundary**: `contract`

A v3 lock file SHALL support an optional `workers` object mapping each worker name to `{"wasm_packages": ..., "pure_python_packages": ...}`, omitting empty entries and omitting `workers` when empty. `--export`, `--sync`, and `--install` SHALL use the deduplicated union of main and worker dependencies, with `--sync` comparing each scope separately.

#### Scenario: [Contract] Omitting workers key when no worker dependencies exist

- **WHEN** `workers` is `None` or every configured worker declares no dependencies
- **THEN** `webcompy-lock.json` SHALL omit `"workers"`

#### Scenario: [Contract] Persisting per-worker packages separately from top-level packages

- **WHEN** worker `chart` declares `numpy` and `my-pure-helper` with empty main dependencies
- **THEN** `"numpy"` SHALL be recorded under `workers["chart"]["wasm_packages"]` and `"my-pure-helper"` under `workers["chart"]["pure_python_packages"]`
- **AND** the top-level package maps SHALL remain empty

#### Scenario: [Contract] Exporting, syncing, and installing main and worker dependency unions

- **WHEN** `--export`, `--sync`, or `--install` runs with worker dependencies or `dependencies_from` groups
- **THEN** `--export` and `--install` SHALL use the deduplicated union of main and `workers` entries
- **AND** `--sync` SHALL compare main and per-worker scopes independently

### Requirement: The lock file shall be validated against current v3 dependencies and pyodide_version [REQ-LOCK-020]

- **Boundary**: `contract`

Validation SHALL require exact bidirectional equality of explicit main package names with `dependencies`, exact worker keys and per-worker explicit names, and matching `pyodide_version`; otherwise the lock file SHALL be regenerated. Local-environment rules for pure-Python packages SHALL follow the error and warning outcomes in the scenarios.

#### Scenario: [Contract] Lock file matches dependencies

- **WHEN** explicit lock file dependencies match the configured dependencies and `pyodide_version` matches the active pin
- **THEN** the lock file SHALL be used as-is

#### Scenario: [Contract] Lock file is stale

- **WHEN** configured dependencies changed since the lock file was generated
- **THEN** the lock file SHALL be regenerated automatically

#### Scenario: [Contract] Lock file has mismatched Pyodide version

- **WHEN** the lock file `pyodide_version` differs from the active version
- **THEN** it SHALL be treated as stale and regenerated for the active version

#### Scenario: [Contract] Pure-Python package missing from local environment

- **WHEN** a `pure_python_packages` entry with `in_pyodide_cdn: false` is absent locally
- **THEN** an error naming the package, lock version, and `pip install <package>==<version>` suggestion SHALL fail the build

#### Scenario: [Contract] CDN-available pure-Python package missing locally with serve_all_deps=True

- **WHEN** an entry with `in_pyodide_cdn: true` is missing locally and `serve_all_deps=True`
- **THEN** a warning SHALL state it will be downloaded from the Pyodide CDN
- **AND** the build SHALL continue

#### Scenario: [Contract] Pure-Python package version mismatch

- **WHEN** a local-only package local version differs from the lock file version `X.Y.Z`
- **THEN** an error reporting the mismatch and suggesting `pip install <package>==X.Y.Z` SHALL fail the build

#### Scenario: [Contract] Pure-Python package version unknown locally

- **WHEN** a local-only package is found locally but its local version cannot be determined
- **THEN** an error naming the lock file version requirement SHALL fail the build

#### Scenario: [Contract] CDN-available pure-Python package version mismatch

- **WHEN** an entry with `in_pyodide_cdn: true` has a different local version than the lock file
- **THEN** a warning SHALL state the local version is used and the build SHALL continue

#### Scenario: [Contract] WASM package not locally installed

- **WHEN** a `wasm_packages` entry is absent from the local environment
- **THEN** pure-Python local-environment validation SHALL NOT add an error or warning for that WASM entry

#### Scenario: [Contract] WASM package version mismatch

- **WHEN** a `wasm_packages` entry local version differs from the lock file
- **THEN** pure-Python local-environment validation SHALL NOT add an error or warning for that WASM entry

#### Scenario: [Contract] Moving a dependency from main to a worker invalidates stale top-level entries

- **WHEN** `"numpy"` moves from main dependencies to `workers["chart"]` dependencies while the lock file records it at top level
- **THEN** validation SHALL report the stale top-level entry and the lock file SHALL be regenerated without top-level `"numpy"`

#### Scenario: [Contract] Removing a worker or worker dependency triggers regeneration

- **WHEN** a worker or one of its declared dependencies is removed from the worker configuration
- **THEN** validation SHALL report the stale worker entry and the lock file SHALL be regenerated

#### Scenario: [Contract] Valid lockfile passes when main, worker, and runtime versions match

- **WHEN** main explicit packages, worker keys, per-worker explicit packages, and `pyodide_version` all match
- **THEN** validation SHALL report no issues and the lock file SHALL be used as-is

### Requirement: wasm_packages shall contain only WASM packages loaded via #wc-manifest [REQ-LOCK-021]

- **Boundary**: `contract`

`wasm_packages` SHALL contain only WASM packages loaded by name through `#wc-manifest` `pyodide.packages`. A pure-Python package available in the Pyodide CDN SHALL NOT appear in `wasm_packages`; it SHALL appear in `pure_python_packages`.

#### Scenario: [Contract] WASM package entry in v3 lock file

- **WHEN** dependency `numpy` is a WASM package
- **THEN** it SHALL be recorded in `wasm_packages` with `version`, `file_name`, and `source`

#### Scenario: [Contract] Pure-Python CDN package not in wasm_packages

- **WHEN** dependency `httpx` is a pure-Python package in the Pyodide CDN
- **THEN** it SHALL NOT appear in `wasm_packages`
- **AND** it SHALL appear in `pure_python_packages`

## REMOVED Requirements

### Requirement: pure_python_packages shall contain all pure-Python packages with CDN metadata

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; entry fields are stated as exact JSON keys.
**Migration**: See ADDED `REQ-LOCK-001` in this delta.

### Requirement: The lock file shall be version-controlled for reproducibility

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; reuse is conditioned on matching dependencies and `pyodide_version`.
**Migration**: See ADDED `REQ-LOCK-002` in this delta.

### Requirement: The lock file position shall be in the app package directory alongside webcompy_config.py

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the second config filename reference is removed to match the single config file.
**Migration**: See ADDED `REQ-LOCK-003` in this delta.

### Requirement: The lock file shall support querying CDN-available pure-Python package names

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the result is stated as an exact list.
**Migration**: See ADDED `REQ-LOCK-004` in this delta.

### Requirement: get_bundled_deps shall consider serve_all_deps

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the body now states the verified result for both flag values.
**Migration**: See ADDED `REQ-LOCK-005` in this delta.

### Requirement: The lock file shall support comparison with external dependency specifications

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; report outcomes are shortened to exact mismatch and pin suggestions.
**Migration**: See ADDED `REQ-LOCK-006` in this delta.

### Requirement: The lock file shall support installing dependencies from the lock file

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the missing-lock exit code is stated.
**Migration**: See ADDED `REQ-LOCK-007` in this delta.

### Requirement: Project root discovery shall use pyproject.toml as boundary

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the missing-root error now names the single config file.
**Migration**: See ADDED `REQ-LOCK-008` in this delta.

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the recording target is corrected to the single config file.
**Migration**: See ADDED `REQ-LOCK-009` in this delta.

### Requirement: The lock file shall record the WASM serving mode and local asset metadata

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; entries are stated with verified fields and `sha256` only when known.
**Migration**: See ADDED `REQ-LOCK-010` in this delta.

### Requirement: The lock file shall record the runtime serving mode

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; default and local field presence are stated exactly.
**Migration**: See ADDED `REQ-LOCK-011` in this delta.

### Requirement: The lockfile shall record all runtime assets

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the obsolete runtime reference and private path token are removed.
**Migration**: See ADDED `REQ-LOCK-012` in this delta.

### Requirement: The lock file shall record the standalone flag

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; the change-name references are removed.
**Migration**: See ADDED `REQ-LOCK-013` in this delta.

### Requirement: The lock file shall reflect the current standalone mode when regenerated

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; outcomes are conditioned on generation or regeneration occurring.
**Migration**: See ADDED `REQ-LOCK-014` in this delta.

### Requirement: Local environment validation shall differentiate missing worker CDN pure-Python packages

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; warning scope is limited to worker-only packages absent from top-level entries.
**Migration**: See ADDED `REQ-LOCK-015` in this delta.

### Requirement: Lockfile resolution and sync shall support external worker package manifests

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; ignored package categories are named without private symbols.
**Migration**: See ADDED `REQ-LOCK-016` in this delta.

### Requirement: The lock file shall use v3 schema with wasm_packages and pure_python_packages

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; version 2 and other non-3 handling are stated separately.
**Migration**: See ADDED `REQ-LOCK-017` in this delta.

### Requirement: export_requirements shall include all packages from v3 lock file

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; config filename references are corrected to the single config file.
**Migration**: See ADDED `REQ-LOCK-018` in this delta.

### Requirement: Lock file v3 shall support optional per-worker dependency sections

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; empty-entry omission is stated for workers and the top object.
**Migration**: See ADDED `REQ-LOCK-019` in this delta.

### Requirement: The lock file shall be validated against current v3 dependencies and pyodide_version

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; validation outcomes are stated as reported issues and regeneration, and WASM entries are excluded from pure-Python local checks.
**Migration**: See ADDED `REQ-LOCK-020` in this delta.

### Requirement: wasm_packages shall contain only WASM packages loaded via #wc-manifest

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOCK ID; CDN pure-Python exclusion is stated as map membership.
**Migration**: See ADDED `REQ-LOCK-021` in this delta.
