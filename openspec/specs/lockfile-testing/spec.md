# lockfile-testing Specification

## Purpose

Verification specification for `lockfile`: each requirement traces exactly one `REQ-LOCK-*` requirement to deterministic, environment-independent pass criteria exercisable with CPython unit tests using temporary directories and fixture lock-file mappings, without a browser. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: pure_python_packages shall contain all pure-Python packages with CDN metadata verification [TEST-LOCK-001]

- **Traces**: `REQ-LOCK-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; CDN available entry key set, local-only entry key omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON for `httpx` equals keys `version`, `source`, `in_pyodide_cdn: true`, `pyodide_file_name`, and `pyodide_sha256` with no extra keys, and for `flask` equals `version`, `source`, and `in_pyodide_cdn: false` with no `pyodide_file_name` or `pyodide_sha256` key.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture lock file with `httpx` CDN-available and `flask` local-only is saved and reloaded as JSON
- **THEN** the two `pure_python_packages` entries SHALL equal the stated key sets exactly

### Requirement: The lock file shall be version-controlled for reproducibility verification [TEST-LOCK-002]

- **Traces**: `REQ-LOCK-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; saved lock reload mapping equality, matching resolution zero fetch reuse
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a lock file saved in a temporary repository directory reloads with identical `wasm_packages` and `pure_python_packages` mappings, and resolution with unchanged dependencies and `pyodide_version` returns that lock file without invoking the Pyodide lock fetch.

#### Scenario: Traced requirement 002 holds

- **WHEN** a fixture lock file is saved under a temporary directory and resolved again with matching dependencies and `pyodide_version`
- **THEN** the returned mappings SHALL equal the saved mappings exactly and the fetch count SHALL be `0`

### Requirement: The lock file position shall be in the app package directory alongside webcompy_config.py verification [TEST-LOCK-003]

- **Traces**: `REQ-LOCK-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; app package lock path derivation, single file creation boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: for app package directory `<tmp>/myapp`, the lock file path equals `<tmp>/myapp/webcompy-lock.json`, and saving there creates exactly that file.

#### Scenario: Traced requirement 003 holds

- **WHEN** a lock file is saved for app package directory `<tmp>/myapp` containing `webcompy_config.py`
- **THEN** `<tmp>/myapp/webcompy-lock.json` SHALL exist and no other lock file SHALL be created in `<tmp>`

### Requirement: The lock file shall support querying CDN-available pure-Python package names verification [TEST-LOCK-004]

- **Traces**: `REQ-LOCK-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; CDN true name inclusion, CDN false exclusion, missing lock empty list
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the CDN-name query on a fixture with `httpx` true and `flask` false returns the list `["httpx"]`, and on a missing lock file returns `[]`.

#### Scenario: Traced requirement 004 holds

- **WHEN** the query runs on the two-entry fixture and on a missing lock file
- **THEN** the results SHALL equal `["httpx"]` and `[]` respectively

### Requirement: get_bundled_deps shall consider serve_all_deps verification [TEST-LOCK-005]

- **Traces**: `REQ-LOCK-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; serve_all_deps true local-only result, serve_all_deps false local-only result, CDN WASM exclusion, missing lock empty list
- **Pass-Criteria**: The traced behavior SHALL hold exactly: for both `serve_all_deps=True` and `False`, the bundled result contains only the local-only entry name with its local directory, excludes CDN-available and WASM names, and a missing lock file returns `[]`.

#### Scenario: Traced requirement 005 holds

- **WHEN** the bundled-deps query runs under both flag values on the fixture and with no lock file
- **THEN** both results SHALL contain only the local-only entry and the missing-lock result SHALL equal `[]`

### Requirement: The lock file shall support comparison with external dependency specifications verification [TEST-LOCK-006]

- **Traces**: `REQ-LOCK-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; matching and mismatched pin report lines, extra and unpinned entry reporting, both-source separate sections, sync_group browser scoped comparison, lock file byte preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: lines contain `(matches)` for equal pins, a mismatch line with `lock=2.1.5`, `requirements.txt=3.0.2`, and `pip install markupsafe==2.1.5`, a `not in lock file` line, a `not pinned` line for `requests>=2.31`, separate source sections when both files exist, and with `sync_group="browser"` only `[project.optional-dependencies.browser]` is compared.

#### Scenario: Traced requirement 006 holds

- **WHEN** sync runs over temporary fixtures covering matches, mismatch, extra, range, both sources, and `sync_group="browser"`
- **THEN** every stated report fragment SHALL appear exactly and the lock file bytes SHALL be unchanged

### Requirement: The lock file shall support installing dependencies from the lock file verification [TEST-LOCK-007]

- **Traces**: `REQ-LOCK-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; uv argv selection, pip fallback argv selection, installer exit code propagation, missing lock stderr and exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a fake `uv` executable the invoked argv equals `uv pip install -r <path>`, without `uv` it equals `<interpreter> -m pip install -r <path>`, a fake installer exit code of `7` propagates as exit code `7`, and a missing lock file prints `Lock file not found` to stderr and exits `1`.

#### Scenario: Traced requirement 007 holds

- **WHEN** install runs with fake `uv`, with fake `pip` only, and with no lock file
- **THEN** the argv, exit code `7`, and missing-lock exit code `1` SHALL match the stated values exactly

### Requirement: Project root discovery shall use pyproject.toml as boundary verification [TEST-LOCK-008]

- **Traces**: `REQ-LOCK-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pyproject upward root discovery, rootless error fragments, explicit relative path resolution without upward walk
- **Pass-Criteria**: The traced behavior SHALL hold exactly: discovery from `<tmp>/project/my_app` returns `<tmp>/project` when only `<tmp>/project/pyproject.toml` exists, raises an error containing `requirements_path` and `webcompy_config.py` when no `pyproject.toml` exists at or above, and an explicit relative `requirements_path` resolves against the app package directory with no upward walk result.

#### Scenario: Traced requirement 008 holds

- **WHEN** discovery runs on the nested fixture, on a rootless fixture, and with an explicit relative path
- **THEN** the returned root, the error text fragments, and the resolved explicit path SHALL equal the stated values

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig verification [TEST-LOCK-009]

- **Traces**: `REQ-LOCK-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; first export recorded lockfile sync config line, second export recorded path reuse
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after a first `--export` with discovery, `webcompy_config.py` in the fixture contains the line `lockfile_sync_config = LockfileSyncConfig(requirements_path='<relative path>')`, and a second export uses that recorded path while the fixture discovery marker stays unchanged.

#### Scenario: Traced requirement 009 holds

- **WHEN** `--export` runs twice on the temporary fixture with `requirements_path` initially unset
- **THEN** the config file SHALL contain the exact recorded line and both exports SHALL write the same `requirements.txt` path

### Requirement: The lock file shall record the WASM serving mode and local asset metadata verification [TEST-LOCK-010]

- **Traces**: `REQ-LOCK-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default cdn serving field, local serving field, known hash entry key set, unknown hash sha256 omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON contains `"wasm_serving": "cdn"` by default and `"local"` when configured, a WASM entry with a known hash equals keys `version`, `file_name`, `source`, and `sha256`, and a WASM entry with no known hash omits the `sha256` key.

#### Scenario: Traced requirement 010 holds

- **WHEN** lock files are saved with default serving, with `"local"` serving, and entries with and without a known `sha256`
- **THEN** the JSON fields and key sets SHALL equal the stated values in each case

### Requirement: The lock file shall record the runtime serving mode verification [TEST-LOCK-011]

- **Traces**: `REQ-LOCK-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default cdn runtime serving and runtime_assets omission, local runtime serving and runtime_assets presence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON contains `"runtime_serving": "cdn"` with no `runtime_assets` key by default, and `"runtime_serving": "local"` with a `runtime_assets` object when configured local.

#### Scenario: Traced requirement 011 holds

- **WHEN** lock files are saved with default and with `"local"` runtime serving
- **THEN** the `runtime_serving` values and `runtime_assets` key presence SHALL match the stated outcomes

### Requirement: The lockfile shall record all runtime assets verification [TEST-LOCK-012]

- **Traces**: `REQ-LOCK-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; local generation five key URL shape and null hash, hash update computed values and stale key removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: local generation for `pyodide_version` `314.0.3` yields exactly the 5 keys `pyodide.mjs`, `pyodide.asm.wasm`, `pyodide.asm.mjs`, `python_stdlib.zip`, `pyodide-lock.json` with templated `url` and `"sha256": null`; after update each `sha256` equals its computed hash and stale keys are absent.

#### Scenario: Traced requirement 012 holds

- **WHEN** local generation and the computed-hash update run on temporary fixtures for `pyodide_version` `314.0.3`
- **THEN** the saved `runtime_assets` keys, URLs, and hashes SHALL equal the stated values exactly

### Requirement: The lock file shall record the standalone flag verification [TEST-LOCK-013]

- **Traces**: `REQ-LOCK-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; standalone true fields and runtime_assets presence, standalone unset false field
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON with `standalone=True` contains `"standalone": true`, `"wasm_serving": "local"`, `"runtime_serving": "local"`, and a `runtime_assets` object with no `standalone_assets` key, and with standalone unset contains `"standalone": false`.

#### Scenario: Traced requirement 013 holds

- **WHEN** lock files are saved with `standalone=True` and with standalone unset
- **THEN** the JSON fields and key presence SHALL equal the stated values in each case

### Requirement: The lock file shall reflect the current standalone mode when regenerated verification [TEST-LOCK-014]

- **Traces**: `REQ-LOCK-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; standalone false regeneration cdn cdn omission, standalone true regeneration local local and five URLs, mode-only switch saved JSON invariance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: regeneration with `standalone=False` yields `false`, `"cdn"`, `"cdn"`, and no `runtime_assets` key; with `True` yields `true`, `"local"`, `"local"`, and 5 asset URLs; a mode-only switch on a matching lock file leaves saved JSON unchanged.

#### Scenario: Traced requirement 014 holds

- **WHEN** regeneration runs in both directions and resolution runs after a mode-only switch on matching fixtures
- **THEN** the JSON fields, asset counts, and unchanged saved values SHALL match the stated outcomes exactly

### Requirement: Local environment validation shall differentiate missing worker CDN pure-Python packages verification [TEST-LOCK-015]

- **Traces**: `REQ-LOCK-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; worker-only local-only missing error text, worker-only CDN missing warning text and zero errors
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a worker-only local-only package absent locally produces one error naming the package and `pip install <package>==<version>`, and a worker-only CDN-available package absent locally produces zero errors and one warning containing the worker name and `SSR workers are no-ops`.

#### Scenario: Traced requirement 015 holds

- **WHEN** local-environment validation runs on fixtures with each worker-only entry absent and with the main packages installed or empty
- **THEN** the error and warning counts and stated text fragments SHALL match exactly

### Requirement: Lockfile resolution and sync shall support external worker package manifests verification [TEST-LOCK-016]

- **Traces**: `REQ-LOCK-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; zero dependency worker key omission, third-party worker entries, worker sync pyproject lines with framework main app and self omitted
- **Pass-Criteria**: The traced behavior SHALL hold exactly: zero-dependency external workers produce no `workers` key, third-party workers produce `workers.<name>` entries, and sync lines reference the worker `pyproject.toml` with no lines for `webcompy`, the main app package, or the worker itself.

#### Scenario: Traced requirement 016 holds

- **WHEN** resolution and sync run on temporary external worker fixtures with zero and with third-party dependencies
- **THEN** the saved `workers` presence, per-worker entries, and sync section lines SHALL match the stated values

### Requirement: The lock file shall use v3 schema with wasm_packages and pure_python_packages verification [TEST-LOCK-017]

- **Traces**: `REQ-LOCK-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; v3 key set and pyscript_version omission, version 1 absent regeneration, version 2 error fragment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated JSON has `"version": 3`, the fixture `pyodide_version`, `wasm_packages`, and `pure_python_packages` keys, and no `pyscript_version` key; a `version: 1` file loads as absent and regenerates to `"version": 3`; a `version: 2` file raises an error containing `Unsupported lockfile schema version 2` and `Regenerate it by running 'webcompy lock'`.

#### Scenario: Traced requirement 017 holds

- **WHEN** generation runs with no lock file and loading runs on `version: 1` and `version: 2` fixtures
- **THEN** the JSON key sets, regenerated version `3`, and error fragments SHALL match the stated values exactly

### Requirement: export_requirements shall include all packages from v3 lock file verification [TEST-LOCK-018]

- **Traces**: `REQ-LOCK-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; three package pinned lines, explicit path override, missing pyproject error fragments, missing lock exit 1
- **Pass-Criteria**: The traced behavior SHALL hold exactly: exporting a fixture with `numpy`, `httpx`, and `flask` writes lines `numpy==<version>`, `httpx==<version>`, and `flask==<version>` to the discovered `requirements.txt`, an explicit `requirements_path` overrides discovery, a missing `pyproject.toml` error contains `requirements_path` and `webcompy_config.py`, and a missing lock file exits `1`.

#### Scenario: Traced requirement 018 holds

- **WHEN** export runs on the three-package fixture, with an explicit path, without `pyproject.toml`, and without a lock file
- **THEN** the written lines, target paths, error fragments, and exit code `1` SHALL match the stated values

### Requirement: Lock file v3 shall support optional per-worker dependency sections verification [TEST-LOCK-019]

- **Traces**: `REQ-LOCK-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; no worker dependencies workers omission, per-worker package maps with empty top-level maps, export union single pin
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON omits `workers` when no worker has dependencies, records `numpy` under `workers["chart"]["wasm_packages"]` and `my-pure-helper` under `workers["chart"]["pure_python_packages"]` with empty top-level maps for the chart fixture, and export writes each union package exactly once.

#### Scenario: Traced requirement 019 holds

- **WHEN** lock files are saved for the no-worker and chart fixtures and export runs on the chart fixture
- **THEN** the `workers` key presence, per-worker JSON entries, and exported pinned lines SHALL match the stated values exactly

### Requirement: The lock file shall be validated against current v3 dependencies and pyodide_version verification [TEST-LOCK-020]

- **Traces**: `REQ-LOCK-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; full match empty issue list, missing and stale issue strings, local-only missing mismatch unknown-version errors, CDN warning only, WASM-only zero issues with regeneration outcomes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: validation returns `[]` only on full main, worker, and `pyodide_version` match, with `missing` or `Stale` issue strings per mismatch; each local-only missing, mismatched, or unknown-version error contains the package name and lock version; CDN packages produce warnings only; WASM-only fixtures produce zero errors and zero warnings.

#### Scenario: Traced requirement 020 holds

- **WHEN** validation runs on matching, stale, version-mismatched, local-environment, and WASM-only fixtures in temporary directories
- **THEN** the issue lists, error counts, warning counts, and regeneration outcomes SHALL match the stated values exactly

### Requirement: wasm_packages shall contain only WASM packages loaded via #wc-manifest verification [TEST-LOCK-021]

- **Traces**: `REQ-LOCK-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; wasm map membership and entry key set, pure-python CDN package exclusion from wasm map
- **Pass-Criteria**: The traced behavior SHALL hold exactly: saved JSON `wasm_packages` keys equal exactly `{"numpy"}` with keys `version`, `file_name`, and `source` (plus `sha256` only when known), and `httpx` appears in `pure_python_packages` and not in `wasm_packages`.

#### Scenario: Traced requirement 021 holds

- **WHEN** a lock file with WASM `numpy` and CDN pure-Python `httpx` is generated from a fixture Pyodide lock and saved
- **THEN** the map membership and entry key sets SHALL equal the stated values exactly
