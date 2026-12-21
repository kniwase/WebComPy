# Lock File

## Purpose

The lock file (`webcompy-lock.json`) ensures reproducible builds by recording the exact dependency classifications, versions, and sources used for browser deployment. It serves a similar role to `uv.lock` or `poetry.lock` — pinning the dependency graph so that all environments produce consistent output.

## Requirements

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

### Requirement: The lock file shall be version-controlled for reproducibility
The lock file SHALL be committed to version control (e.g., git) to ensure reproducible builds across environments. Like `uv.lock` or `poetry.lock`, it records the exact dependency classifications and versions used. Developers SHOULD NOT add `webcompy-lock.json` to `.gitignore`.

#### Scenario: Lock file committed to version control
- **WHEN** a developer generates a lock file via `webcompy lock` or auto-generation
- **THEN** the lock file SHALL be committed to the project repository
- **AND** other developers cloning the repository SHALL get the same dependency classification without re-resolving

#### Scenario: Lock file in CI
- **WHEN** a CI pipeline runs `webcompy generate`
- **AND** the lock file is present in the repository
- **THEN** the lock file SHALL be used as-is (no re-resolution) if `AppConfig.dependencies` has not changed

### Requirement: The lock file position shall be in the app package directory alongside webcompy_config.py
The lock file SHALL be stored at `app_package_path / "webcompy-lock.json"`, which is the same directory containing `webcompy_config.py` and `webcompy_server_config.py`.

#### Scenario: Finding the lock file path
- **WHEN** the app package is at `/project/myapp/` with `webcompy_config.py` at `/project/myapp/webcompy_config.py`
- **THEN** the lock file path SHALL be `/project/myapp/webcompy-lock.json`

### Requirement: The lock file shall support querying CDN-available pure-Python package names
`get_cdn_pure_python_package_names(lockfile)` SHALL return the names of pure-Python packages with `in_pyodide_cdn=True`. This is used when `serve_all_deps=False` to generate the `#wc-manifest` `pyodide.packages` list.

#### Scenario: Querying CDN pure-Python names
- **WHEN** a lock file contains `pure_python_packages` with `httpx (in_pyodide_cdn=true)` and `flask (in_pyodide_cdn=false)`
- **THEN** `get_cdn_pure_python_package_names()` SHALL return `["httpx"]`

### Requirement: get_bundled_deps shall consider serve_all_deps
`get_bundled_deps(lockfile, serve_all_deps=True)` SHALL return pure-Python packages to be bundled from local installation. CDN-available packages are handled separately via the download pipeline and are NEVER returned by `get_bundled_deps()`.

#### Scenario: get_bundled_deps with serve_all_deps=True
- **WHEN** `serve_all_deps=True`
- **THEN** `get_bundled_deps()` SHALL return only `pure_python_packages` entries with `in_pyodide_cdn=False` that have local `pkg_dir` available
- **AND** CDN packages to be downloaded are handled separately via the download pipeline

#### Scenario: get_bundled_deps with serve_all_deps=False
- **WHEN** `serve_all_deps=False`
- **THEN** `get_bundled_deps()` SHALL return only `pure_python_packages` entries with `in_pyodide_cdn=False`

### Requirement: The lock file shall support comparison with external dependency specifications
`webcompy lock --sync` SHALL auto-discover `requirements.txt` and `pyproject.toml` at the project root and compare their dependency entries with the lock file. The command SHALL report matching versions, mismatches, and missing entries without modifying the lock file.

#### Scenario: Sync from requirements.txt with matching versions
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `requirements.txt` exists at the project root
- **AND** all entries in `requirements.txt` match the versions in `webcompy-lock.json`
- **THEN** the command SHALL report that all versions match

#### Scenario: Sync from requirements.txt with version mismatches
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `requirements.txt` has `markupsafe==3.0.2` but the lock file has `markupsafe` version `2.1.5`
- **THEN** the command SHALL report the mismatch (lock file: `2.1.5`, requirements.txt: `3.0.2`)
- **AND** the command SHALL suggest installing the lock file version (`pip install markupsafe==2.1.5`)

#### Scenario: Sync from requirements.txt with extra entries
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `requirements.txt` contains a package not present in the lock file
- **THEN** the command SHALL report the extra entry as informational (it may be a non-browser dependency)

#### Scenario: Sync from pyproject.toml with sync_group
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `LockfileSyncConfig(sync_group="browser")` is set
- **AND** the `pyproject.toml` contains `[project.optional-dependencies]` with a `browser` key
- **THEN** the command SHALL compare `[project.optional-dependencies.browser]` entries against the lock file
- **AND** the command SHALL NOT compare `[project.dependencies]` entries

#### Scenario: Sync from pyproject.toml without sync_group
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `LockfileSyncConfig.sync_group` is `None` (default)
- **THEN** the command SHALL compare `[project.dependencies]` entries against the lock file

#### Scenario: Sync from pyproject.toml with version ranges
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** `[project.dependencies]` contains `requests>=2.31` (not pinned)
- **THEN** the command SHALL report that the dependency is not pinned
- **AND** the command SHALL suggest pinning it to the lock file version (e.g., `requests==2.32.4`)

#### Scenario: Sync with both requirements.txt and pyproject.toml
- **WHEN** a developer runs `webcompy lock --sync`
- **AND** both `requirements.txt` and `pyproject.toml` exist at the project root
- **THEN** the command SHALL compare against both sources
- **AND** the command SHALL report results from each source separately

### Requirement: The lock file shall support installing dependencies from the lock file
`webcompy lock --install` SHALL export the lock file dependencies to `requirements.txt` (via auto-discovery) and run a package manager to install matching versions locally.

#### Scenario: Installing dependencies from lock file with uv available
- **WHEN** a developer runs `webcompy lock --install`
- **AND** `uv` is available in the system PATH
- **THEN** a `requirements.txt` SHALL be generated via auto-discovery
- **AND** `uv pip install -r {path}` SHALL be executed
- **AND** the exit code of `uv pip install` SHALL be propagated

#### Scenario: Installing dependencies with pip fallback
- **WHEN** a developer runs `webcompy lock --install`
- **AND** `uv` is not available in the system PATH
- **THEN** `sys.executable -m pip install -r {path}` SHALL be executed
- **AND** the exit code of `pip install` SHALL be propagated

#### Scenario: Install with no lock file
- **WHEN** a developer runs `webcompy lock --install` without an existing lock file
- **THEN** an error SHALL be reported indicating that the lock file must be generated first

### Requirement: Project root discovery shall use pyproject.toml as boundary
The lock file sync commands SHALL discover the project root by walking up from `app_package_path` until a directory containing `pyproject.toml` is found. This directory is the project root. If `pyproject.toml` is not found, an error SHALL be reported. When `LockfileSyncConfig.requirements_path` is set, auto-discovery SHALL be skipped and the explicit path SHALL be used.

#### Scenario: Project root found via pyproject.toml
- **WHEN** `app_package_path` is `/home/user/project/my_app/`
- **AND** `/home/user/project/pyproject.toml` exists
- **THEN** the project root SHALL be `/home/user/project/`
- **AND** `requirements.txt` and `pyproject.toml` SHALL be searched in that directory

#### Scenario: Project root not found
- **WHEN** no `pyproject.toml` is found above `app_package_path`
- **THEN** an error SHALL be reported instructing the developer to set `LockfileSyncConfig.requirements_path`

#### Scenario: Explicit path overrides auto-discovery
- **WHEN** `LockfileSyncConfig(requirements_path="../requirements.txt")` is set
- **THEN** the path SHALL be resolved relative to `app_package_path`
- **AND** no upward directory walk SHALL be performed

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig
When auto-discovery finds a project root, the discovered `requirements_path` SHALL be written to `LockfileSyncConfig` in `webcompy_server_config.py` so that subsequent invocations skip the discovery step.

#### Scenario: Recording discovered path
- **WHEN** a developer runs `webcompy lock --export` for the first time
- **AND** `LockfileSyncConfig.requirements_path` is not set
- **AND** auto-discovery finds `pyproject.toml` at `/home/user/project/`
- **THEN** `LockfileSyncConfig.requirements_path` SHALL be set to a relative path from `app_package_path` to the discovered `requirements.txt` location
- **AND** the value SHALL be written to `webcompy_server_config.py`

#### Scenario: Using recorded path on subsequent runs
- **WHEN** a developer runs `webcompy lock --export` again
- **AND** `LockfileSyncConfig.requirements_path` is already set
- **THEN** the recorded path SHALL be used without re-running discovery

### Requirement: The lock file shall record the WASM serving mode and local asset metadata
`webcompy-lock.json` SHALL include a `wasm_serving` field indicating whether WASM packages are served from CDN or locally. When `wasm_serving="local"`, WASM package entries in `wasm_packages` SHALL include their Pyodide CDN download URL and SHA256 hash for build-time verification.

#### Scenario: Lock file with local WASM serving
- **WHEN** a lock file is generated with `wasm_serving="local"`
- **THEN** the lock file SHALL contain `"wasm_serving": "local"`
- **AND** each entry in `wasm_packages` SHALL include `file_name` and `sha256` fields for download verification

#### Scenario: Lock file with CDN WASM serving (default)
- **WHEN** a lock file is generated with `wasm_serving="cdn"` (default)
- **THEN** the lock file SHALL contain `"wasm_serving": "cdn"`
- **AND** WASM package entries SHALL include `file_name` for reference but download verification is not required at build time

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

### Requirement: The lock file shall record the standalone flag
When `standalone=True` is set, `webcompy-lock.json` SHALL include a `"standalone": true` field for informational purposes. The actual asset metadata is recorded in the `runtime_assets` section (from `feat-pyscript-local-serving`) and `wasm_packages` entries. No separate `standalone_assets` section is needed.

#### Scenario: Lock file with standalone mode
- **WHEN** a lock file is generated with `standalone=True`
- **THEN** the lock file SHALL contain `"standalone": true`
- **AND** `wasm_serving` SHALL be `"local"`
- **AND** `runtime_serving` SHALL be `"local"`
- **AND** the `runtime_assets` section SHALL be populated (as defined by `feat-pyscript-local-serving`)

#### Scenario: Lock file without standalone mode
- **WHEN** a lock file is generated without standalone mode
- **THEN** the `standalone` field SHALL be `false`

### Requirement: The lock file shall reflect the current standalone mode when regenerated
When switching between standalone and non-standalone modes, regenerating the lock file SHALL update all relevant fields to reflect the new configuration. The lock file is not automatically regenerated; the developer must run `webcompy lock` (or a generate/start command) to update it.

#### Scenario: Regenerating lock file after switching from standalone to non-standalone
- **WHEN** a lock file was generated with `standalone=True` and is regenerated with `standalone=False`
- **THEN** `standalone` SHALL be `false`
- **AND** `wasm_serving` SHALL be `"cdn"`
- **AND** `runtime_serving` SHALL be `"cdn"`
- **AND** the `runtime_assets` section SHALL be omitted (no longer needed in CDN mode)

#### Scenario: Regenerating lock file after switching from non-standalone to standalone
- **WHEN** a lock file was generated with `standalone=False` and is regenerated with `standalone=True`
- **THEN** `standalone` SHALL be `true`
- **AND** `wasm_serving` SHALL be `"local"`
- **AND** `runtime_serving` SHALL be `"local"`
- **AND** the `runtime_assets` section SHALL be populated with URLs for all runtime assets

### Requirement: Local environment validation shall differentiate missing worker CDN pure-Python packages
For packages appearing only in `lockfile.workers` (absent from top-level main packages), `validate_local_environment()` SHALL treat a missing local `LOCAL_PURE_PYTHON` package (`in_pyodide_cdn=False`) as an error, and SHALL emit a warning instead of an error when a worker-only `CDN_PURE_PYTHON` package (`in_pyodide_cdn=True`) is absent from the local Python environment.

#### Scenario: Missing worker-only LOCAL_PURE_PYTHON package fails validation
- **WHEN** a worker lock entry includes a `LOCAL_PURE_PYTHON` package not installed in the active environment
- **THEN** `validate_local_environment()` SHALL report a fatal validation error because local bundling is impossible

#### Scenario: Missing worker-only CDN_PURE_PYTHON package warns instead of failing
- **WHEN** a worker-only `CDN_PURE_PYTHON` package is not installed in the server/build environment
- **THEN** `validate_local_environment()` SHALL log a warning noting that SSR workers are no-ops and `InProcessWorkerPort` tests require local installation, while allowing build/lock to continue

### Requirement: Lockfile resolution and sync shall support external worker package manifests
`resolve_lockfile()` SHALL persist third-party dependencies resolved from an external worker package under `workers.<name>` while omitting empty entries when no third-party dependencies exist. `webcompy lock --sync` SHALL compare an external worker's locked dependencies against the worker package's own `pyproject.toml` (`[project.dependencies]` or `[project.optional-dependencies.<group>]`), ignoring filtered framework, main, and self package names.

#### Scenario: Omitting empty worker section when external worker has no third-party dependencies
- **WHEN** `WorkerBuildConfig(package_path="../workers/pure_ext")` declares only `webcompy` (or zero dependencies) in `pyproject.toml`
- **THEN** `save_lockfile()` SHALL omit `"pure_ext"` from `"workers"` (and omit `"workers"` if empty) while build packaging still bundles the external package archive

#### Scenario: Syncing lockfile entries against external worker pyproject.toml
- **WHEN** `webcompy lock --sync` runs for an app configuring an external worker with `package_path`
- **THEN** `sync()` SHALL compare `lockfile.workers[worker_name]` against that worker's `pyproject.toml` (`[project.dependencies]` or `dependencies_from` optional group) instead of the main app `pyproject.toml`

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
