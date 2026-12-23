# dependency-resolver-testing Specification

## Purpose

Verification specification for `dependency-resolver`: each requirement traces exactly one `REQ-DEPRES-*` requirement to deterministic, environment-independent pass criteria exercisable with CPython unit tests using in-memory Pyodide lock mappings, temporary directories, and stubbed fetchers, without a browser or network socket. No pass criterion uses a wall-clock threshold or a coverage percentage. All traced requirements are tier-1.

## Requirements

### Requirement: Dependencies shall be classified using Pyodide lock data with delivery-mode-aware PackageKind verification [TEST-DEPRES-001]

- **Traces**: `REQ-DEPRES-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; wasm32 plain-wheel lock-absent pure kinds, native-extension error with zero classified entries, no-network classification
- **Pass-Criteria**: The traced behavior SHALL hold exactly: wasm32, plain-wheel, and lock-absent pure fixtures classify as stated kinds, and a native-file lock-absent package errors with zero classified entries, without network.

#### Scenario: Traced requirement 001 holds

- **WHEN** classification runs over the fixture lock mapping and local directories with no network stub installed
- **THEN** the three kinds SHALL equal the stated values exactly and the native-extension error count SHALL equal `1`

### Requirement: WASM detection shall use wheel filename platform tag verification [TEST-DEPRES-002]

- **Traces**: `REQ-DEPRES-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; wasm32 filename contradicts non-WASM package_type, non-wasm32 filename contradicts WASM package_type
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a lock entry whose `file_name` contains `wasm32` but whose `package_type` states a non-WASM value classifies as `WASM`, and a lock entry whose `file_name` lacks `wasm32` but whose `package_type` states a WASM value classifies as `CDN_PURE_PYTHON`.

#### Scenario: Traced requirement 002 holds

- **WHEN** classification runs over the two contradictory lock-entry fixtures
- **THEN** both kinds SHALL follow the `file_name` platform tag exactly, ignoring `package_type`

### Requirement: ClassifiedDependency shall use PackageKind enum verification [TEST-DEPRES-003]

- **Traces**: `REQ-DEPRES-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; explicit CDN kind source lock metadata, transitive local kind source none metadata, exact field-name set
- **Pass-Criteria**: The traced behavior SHALL hold exactly: explicit, CDN, and transitive fixtures expose the stated source, kind, lock fields, and exact field-name set.

#### Scenario: Traced requirement 003 holds

- **WHEN** classification runs over the explicit and transitive fixtures against the in-memory lock
- **THEN** every stated field value and the exact field-name set SHALL match

### Requirement: Transitive dependencies shall be resolved via Pyodide lock with local metadata fallback verification [TEST-DEPRES-004]

- **Traces**: `REQ-DEPRES-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lock depends recursive discovery kinds, local metadata fallback discovery, undiscoverable warning and zero errors
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `httpx` with lock `depends` on `httpcore` and `h2` discovers exactly those two transitive names with lock kinds; local-only `flask` depending on lock-absent locally installed `click` discovers `click` with `kind=LOCAL_PURE_PYTHON`; an undiscoverable transitive name produces exactly one warning containing that name and zero errors.

#### Scenario: Traced requirement 004 holds

- **WHEN** classification runs over the lock-`depends`, local-fallback, and undiscoverable fixtures
- **THEN** the discovered name sets, kinds, warning count `1`, and error count `0` SHALL match exactly

### Requirement: Locally bundled packages shall be verified at build time verification [TEST-DEPRES-005]

- **Traces**: `REQ-DEPRES-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; matching local version pass, missing and mismatched local error with install command, CDN mismatch warning only
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matching local versions pass, missing/mismatched locals error once with the install command, and CDN mismatches warn only.

#### Scenario: Traced requirement 005 holds

- **WHEN** local-environment validation runs over the matching, missing, mismatched, and CDN-mismatch fixtures in temporary directories
- **THEN** the bundled inclusion, error counts, warning count, and stated text fragments SHALL match exactly

### Requirement: Local environment validation SHALL consider serve_all_deps and CDN availability verification [TEST-DEPRES-006]

- **Traces**: `REQ-DEPRES-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; missing CDN pure-Python zero errors one warning both flags, missing local pure-Python one error zero warnings both flags
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a missing `CDN_PURE_PYTHON` package yields zero errors and exactly one warning under both `serve_all_deps=True` and `serve_all_deps=False`, and a missing `LOCAL_PURE_PYTHON` package yields exactly one error and zero warnings under both values.

#### Scenario: Traced requirement 006 holds

- **WHEN** validation runs over the missing-CDN and missing-local fixtures under both flag values
- **THEN** the error and warning counts SHALL equal the stated values in all four runs

### Requirement: The Pyodide lock shall be fetched from CDN with local caching verification [TEST-DEPRES-007]

- **Traces**: `REQ-DEPRES-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; cache miss single fetch and pinned file, cache hit zero fetches, network failure and invalid JSON error types
- **Pass-Criteria**: The traced behavior SHALL hold exactly: cache miss fetches once and writes the pinned file, cache hits fetch zero times, and fetch/invalid failures raise the stated errors.

#### Scenario: Traced requirement 007 holds

- **WHEN** lock fetching runs against the stubbed fetcher over cache-miss, cached, network-failure, and invalid-JSON cases in a temporary directory
- **THEN** the fetch counts, requested URL, cache filename, and raised error type SHALL match exactly

### Requirement: The pinned PYODIDE_VERSION shall determine the Pyodide lock version verification [TEST-DEPRES-008]

- **Traces**: `REQ-DEPRES-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default pinned version URL and cache filename, explicit candidate version exact substitution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default lock resolution uses version `314.0.3` in both the fetch URL and the cache filename, and resolution with an explicitly supplied candidate version uses that exact string in both places with no substituted value.

#### Scenario: Traced requirement 008 holds

- **WHEN** resolution runs with the default version and with an explicitly supplied candidate version against a stubbed fetcher
- **THEN** the URL and cache filename version segments SHALL equal `314.0.3` and the supplied string respectively

### Requirement: Per-worker dependencies shall be classified independently using the shared Pyodide lock verification [TEST-DEPRES-009]

- **Traces**: `REQ-DEPRES-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; empty main worker-only classification isolation, worker CDN or local pure helper kinds, missing dependencies_from group exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with empty main dependencies and worker `chart` dependencies `["numpy", "custom_pure_helper"]`, the main classified list equals `[]`, worker `chart` kinds equal exactly `WASM` for `numpy` and `LOCAL_PURE_PYTHON` or `CDN_PURE_PYTHON` for `custom_pure_helper` per the fixture lock, and a missing `dependencies_from` group raises `WebComPyCliException`.

#### Scenario: Traced requirement 009 holds

- **WHEN** classification runs over the empty-main chart fixture and the missing-group fixture against one shared in-memory lock
- **THEN** the main list, per-worker kinds, and raised exception type SHALL match exactly

### Requirement: External worker packages shall resolve dependencies from their own pyproject.toml verification [TEST-DEPRES-010]

- **Traces**: `REQ-DEPRES-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default project dependencies filtered name list, optional group resolution, explicit dependency override, missing manifest or group exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default, group, and explicit worker dependencies resolve to the stated name lists, and missing manifest/group raises the stated exception.

#### Scenario: Traced requirement 010 holds

- **WHEN** worker resolution runs over the default, group, explicit-override, and missing-manifest fixtures in temporary directories
- **THEN** the resolved name lists SHALL equal the stated values exactly and the missing case SHALL raise `WebComPyCliException`

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies verification [TEST-DEPRES-011]

- **Traces**: `REQ-DEPRES-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; server-only spellings in main and worker scope, transitive server-only rejection, normalized separator variants, zero classified entries per rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each server-only spelling in main, worker, or transitive dependencies produces exactly one stated rejection with zero classified entries.

#### Scenario: Traced requirement 011 holds

- **WHEN** classification runs over the eight spelling-and-scope fixtures and the transitive fixture against an empty lock mapping
- **THEN** each run SHALL yield exactly one stated error and zero classified entries for the rejected name
