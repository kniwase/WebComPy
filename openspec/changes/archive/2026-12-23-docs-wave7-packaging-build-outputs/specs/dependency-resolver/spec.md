# Spec Delta

## ADDED Requirements

### Requirement: Dependencies shall be classified using Pyodide lock data with delivery-mode-aware PackageKind [REQ-DEPRES-001]

- **Boundary**: `contract`

Classification SHALL consult the Pyodide lock and assign exactly one `PackageKind`. A `wasm32` wheel filename yields `WASM` and a wheel filename without it yields `CDN_PURE_PYTHON`; a lock-absent package is `LOCAL_PURE_PYTHON` unless it contains native extension files, which SHALL be rejected. CDN availability is `kind` not equal to `LOCAL_PURE_PYTHON`.

#### Scenario: [Contract] WASM package classification

- **WHEN** dependency `numpy` is in the Pyodide lock with a wheel filename containing `wasm32`
- **THEN** `numpy` SHALL be classified with `kind=PackageKind.WASM`

#### Scenario: [Contract] CDN pure-Python package classification

- **WHEN** dependency `httpx` is in the Pyodide lock with a wheel filename not containing `wasm32`
- **THEN** `httpx` SHALL be classified with `kind=PackageKind.CDN_PURE_PYTHON`

#### Scenario: [Contract] Local pure-Python package classification

- **WHEN** dependency `flask` is absent from the Pyodide lock and its local package directory contains no `.so`, `.pyd`, or `.dylib` files
- **THEN** `flask` SHALL be classified with `kind=PackageKind.LOCAL_PURE_PYTHON`

#### Scenario: [Contract] C extension package not in Pyodide CDN

- **WHEN** a dependency is absent from the Pyodide lock and its local package directory contains `.so`, `.pyd`, or `.dylib` files
- **THEN** an error SHALL report that the package cannot be used in the browser and the build SHALL fail

### Requirement: WASM detection shall use wheel filename platform tag [REQ-DEPRES-002]

- **Boundary**: `contract`

`WASM` detection SHALL inspect the lock entry `file_name` platform tag for `wasm32`. The lock `package_type` field SHALL NOT be used for detection.

#### Scenario: [Contract] Classification delegates to PackageKind-based detection

- **WHEN** a package in the Pyodide lock is classified
- **THEN** the `PackageKind` SHALL be determined from the `file_name` platform tag
- **AND** the lock `package_type` field SHALL NOT be consulted

### Requirement: ClassifiedDependency shall use PackageKind enum [REQ-DEPRES-003]

- **Boundary**: `api`

A classified dependency SHALL expose exactly `name`, `version`, `source`, `kind`, `pyodide_file_name`, `pyodide_sha256`, and `pkg_dir`, with `kind` as the single classification field. The lock filename and SHA-256 fields SHALL be `None` only when `kind` is `LOCAL_PURE_PYTHON`.

#### Scenario: [API] Explicit WASM dependency

- **WHEN** a developer lists `numpy` in `WebComPyBuildConfig.dependencies` and `numpy` is a `WASM` lock package
- **THEN** the result SHALL have `source="explicit"`, `kind=PackageKind.WASM`, and populated `pyodide_file_name` and `pyodide_sha256`

#### Scenario: [API] Explicit CDN pure-Python dependency

- **WHEN** a developer lists `httpx` in `WebComPyBuildConfig.dependencies` and `httpx` is a `CDN_PURE_PYTHON` lock package
- **THEN** the result SHALL have `source="explicit"`, `kind=PackageKind.CDN_PURE_PYTHON`, and populated `pyodide_file_name` and `pyodide_sha256`

#### Scenario: [API] Transitive local-only dependency

- **WHEN** `flask` is auto-discovered as a transitive dependency absent from the Pyodide lock
- **THEN** the result SHALL have `source="transitive"`, `kind=PackageKind.LOCAL_PURE_PYTHON`, `pyodide_file_name=None`, and `pyodide_sha256=None`

### Requirement: Transitive dependencies shall be resolved via Pyodide lock with local metadata fallback [REQ-DEPRES-004]

- **Boundary**: `contract`

Transitive dependencies SHALL be discovered by recursively walking the lock `depends` field. For a `LOCAL_PURE_PYTHON` dependency, local package metadata SHALL supplement lock data. An undiscoverable transitive dependency SHALL produce a warning, not an error.

#### Scenario: [Contract] Transitive dependency in Pyodide lock

- **WHEN** `httpx` depends on `httpcore` and `h2`, both in the Pyodide lock
- **THEN** `httpcore` and `h2` SHALL be discovered by recursively walking `depends` and classified against the lock

#### Scenario: [Contract] Transitive dependency not in Pyodide lock but installed locally

- **WHEN** `flask` is local-only, depends on `click`, `click` is absent from the lock, and `click` is installed locally
- **THEN** `click` SHALL be discovered via local package metadata and classified with `kind=PackageKind.LOCAL_PURE_PYTHON`

#### Scenario: [Contract] Transitive dependency not in lock and not installed locally

- **WHEN** a transitive dependency is absent from the lock and not installed locally
- **THEN** a warning SHALL instruct the developer to add the dependency to `WebComPyBuildConfig.dependencies`, and no error SHALL be reported

### Requirement: Locally bundled packages shall be verified at build time [REQ-DEPRES-005]

- **Boundary**: `api`

At build time, each local-only package expected to be bundled SHALL be verified in the local environment by import discovery and lock-version equality. A missing package or version mismatch SHALL fail the build with an error naming the package and the lock version.

#### Scenario: [API] Package found locally and version matches lock file

- **WHEN** a bundled package with lock version `2.1.5` is found locally at version `2.1.5`
- **THEN** the package directory SHALL be included in the bundled deps list

#### Scenario: [API] Local-only package not found locally

- **WHEN** a local-only package with lock version `2.1.5` is not found locally
- **THEN** an error SHALL name the package and lock version, SHALL include `pip install <package>==2.1.5`, and the build SHALL fail

#### Scenario: [API] Package found locally but version differs from lock file

- **WHEN** a bundled package with lock version `2.1.5` is found locally at version `3.0.2`
- **THEN** an error SHALL state both versions, SHALL include `pip install <package>==2.1.5`, and the build SHALL fail

#### Scenario: [API] CDN pure-Python package version mismatch

- **WHEN** a `CDN_PURE_PYTHON` package has a local version differing from the lock version
- **THEN** a warning SHALL be reported, the local version SHALL be used for SSR/SSG, and the build SHALL continue

### Requirement: Local environment validation SHALL consider serve_all_deps and CDN availability [REQ-DEPRES-006]

- **Boundary**: `api`

`validate_local_environment` SHALL warn for a missing or version-mismatched `CDN_PURE_PYTHON` package under either `serve_all_deps` value. It SHALL error for a missing or version-mismatched `LOCAL_PURE_PYTHON` package under either value.

#### Scenario: [API] CDN-available package missing locally with serve_all_deps=True

- **WHEN** a `CDN_PURE_PYTHON` package is not installed locally and `serve_all_deps=True`
- **THEN** a warning SHALL be reported, no error SHALL be reported, and the build SHALL continue

#### Scenario: [API] CDN-available package missing locally with serve_all_deps=False

- **WHEN** a `CDN_PURE_PYTHON` package is not installed locally and `serve_all_deps=False`
- **THEN** a warning SHALL be reported, no error SHALL be reported, and the build SHALL continue

#### Scenario: [API] Local-only package missing locally

- **WHEN** a `LOCAL_PURE_PYTHON` package is not installed locally under either `serve_all_deps` value
- **THEN** an error SHALL be reported and the build SHALL fail

### Requirement: The Pyodide lock shall be fetched from CDN with local caching [REQ-DEPRES-007]

- **Boundary**: `contract`

The Pyodide lock SHALL be fetched from `https://cdn.jsdelivr.net/pyodide/v{version}/full/pyodide-lock.json` and cached as `pyodide-lock-{version}.json` in the app module cache. A valid cache SHALL be used with zero network requests. Fetch or parse failure without a cache SHALL raise `PyodideLockFetchError`.

#### Scenario: [Contract] Fetching Pyodide lock for the first time

- **WHEN** no lock cache exists for the required version
- **THEN** the lock SHALL be fetched from the CDN URL and saved to the cache file for that version

#### Scenario: [Contract] Using cached Pyodide lock

- **WHEN** a valid lock cache exists for the required version
- **THEN** the cached file SHALL be used and zero network requests SHALL be made

#### Scenario: [Contract] Network failure with no cache

- **WHEN** the CDN is unreachable and no cache exists
- **THEN** `PyodideLockFetchError` SHALL be raised with a message stating that network access is required

#### Scenario: [Contract] Invalid response from CDN

- **WHEN** the CDN response cannot be parsed as JSON and no cache exists
- **THEN** `PyodideLockFetchError` SHALL be raised

### Requirement: The pinned PYODIDE_VERSION shall determine the Pyodide lock version [REQ-DEPRES-008]

- **Boundary**: `api`

Lock resolution SHALL use the pinned `PYODIDE_VERSION` (`314.0.3`) directly, with no mapping table consulted. An explicitly supplied version SHALL be used exactly as supplied for fetch and cache naming.

#### Scenario: [API] Pinned version resolution

- **WHEN** lock resolution runs without an explicitly supplied version
- **THEN** the lock version SHALL equal `314.0.3`

#### Scenario: [API] Explicitly supplied version resolution

- **WHEN** a candidate Pyodide version string is explicitly supplied
- **THEN** lock fetch URL and cache filename SHALL use that exact supplied version

### Requirement: Per-worker dependencies shall be classified independently using the shared Pyodide lock [REQ-DEPRES-009]

- **Boundary**: `contract`

Main and per-worker dependencies SHALL be classified independently against the single shared cached Pyodide lock file. Worker-only explicit or transitive dependencies SHALL NOT appear in main-thread results.

#### Scenario: [Contract] Classifying worker dependencies independently from main dependencies

- **WHEN** main `WebComPyBuildConfig.dependencies` is empty and worker `chart` dependencies list `["numpy", "custom_pure_helper"]`
- **THEN** worker `chart` SHALL classify `numpy` as `WASM` and `custom_pure_helper` as `LOCAL_PURE_PYTHON` or `CDN_PURE_PYTHON`
- **AND** main classification SHALL remain empty

#### Scenario: [Contract] Resolving worker optional dependency group from pyproject.toml

- **WHEN** a worker sets `dependencies_from="worker-chart"` with a matching `[project.optional-dependencies]` group
- **THEN** the group entries SHALL be classified against the shared Pyodide lock
- **AND** a missing group or missing `pyproject.toml` SHALL raise `WebComPyCliException`

### Requirement: External worker packages shall resolve dependencies from their own pyproject.toml [REQ-DEPRES-010]

- **Boundary**: `contract`

For a worker with `package_path` and no explicit `dependencies`, resolution SHALL read the worker `pyproject.toml`: the `dependencies_from` group when set, otherwise `[project.dependencies]` defaulting to `[]` when absent. Framework, main-app, and worker-self names SHALL be filtered out.

#### Scenario: [Contract] Resolving default project.dependencies from external worker pyproject.toml

- **WHEN** a worker has `package_path` set, `dependencies=None`, `dependencies_from=None`, and its `pyproject.toml` lists `["webcompy", "my-app", "numpy>=2.0"]`
- **THEN** worker resolution SHALL return exactly `["numpy"]` for classification against the shared lock

#### Scenario: [Contract] Resolving external worker optional dependency group from worker pyproject.toml

- **WHEN** a worker has `package_path` set and `dependencies_from="browser"`
- **THEN** resolution SHALL read `[project.optional-dependencies.browser]` from the worker `pyproject.toml`
- **AND** a missing worker `pyproject.toml` or missing group SHALL raise `WebComPyCliException`

#### Scenario: [Contract] Explicit dependencies override external worker pyproject.toml

- **WHEN** a worker has `package_path` set and `dependencies=["scipy"]` alongside a worker `pyproject.toml` listing `["numpy"]`
- **THEN** resolution SHALL use exactly `["scipy"]` and SHALL NOT read `[project.dependencies]` from the worker `pyproject.toml`

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies [REQ-DEPRES-011]

- **Boundary**: `api`

Server-only distributions `webcompy-data-server`, `webcompy-server`, `webcompy-cli`, and `webcompy-testing`, normalized across `-`, `_`, and `.`, SHALL be rejected when declared in browser or worker dependencies or reached transitively. The error SHALL direct browser and worker code to `webcompy-data`.

#### Scenario: [API] Rejecting webcompy-data-server from browser or worker dependency lists

- **WHEN** `WebComPyBuildConfig(dependencies=["webcompy-data-server"])` or a worker declares `webcompy_data_server`
- **THEN** classification SHALL report an error stating the package is server-only CPython and directing the developer to `webcompy-data`

## REMOVED Requirements

### Requirement: Dependencies shall be classified using Pyodide lock data with delivery-mode-aware PackageKind

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, a decision table, and scenario prefixes; retired boolean field names were removed.
**Migration**: See ADDED `REQ-DEPRES-001` in this delta.

### Requirement: WASM detection shall use wheel filename platform tag

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-002` in this delta.

### Requirement: ClassifiedDependency shall use PackageKind enum

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, a field table, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-003` in this delta.

### Requirement: Transitive dependencies shall be resolved via Pyodide lock with local metadata fallback

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes; the local fallback now states its verified local-only scope.
**Migration**: See ADDED `REQ-DEPRES-004` in this delta.

### Requirement: Locally bundled packages shall be verified at build time

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-005` in this delta.

### Requirement: Local environment validation SHALL consider serve_all_deps and CDN availability

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-006` in this delta.

### Requirement: The Pyodide lock shall be fetched from CDN with local caching

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes; the version source is now the pinned `PYODIDE_VERSION`.
**Migration**: See ADDED `REQ-DEPRES-007` in this delta.

### Requirement: The PyScript version shall map to a Pyodide version

**Reason**: Retired with the Direct Pyodide cutover; lock resolution uses the pinned `PYODIDE_VERSION` directly and consults no mapping table.
**Migration**: See ADDED `REQ-DEPRES-008` in this delta.

### Requirement: Per-worker dependencies shall be classified independently using the shared Pyodide lock

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-009` in this delta.

### Requirement: External worker packages shall resolve dependencies from their own pyproject.toml

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-010` in this delta.

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies

**Reason**: Refreshed in place with a Boundary declaration, a REQ-DEPRES ID, and scenario prefixes.
**Migration**: See ADDED `REQ-DEPRES-011` in this delta.
