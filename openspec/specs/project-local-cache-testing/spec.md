# project-local-cache-testing Specification

## Purpose

Verification specification for `project-local-cache`: each requirement traces exactly one `REQ-CACHE-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using temporary directories and fake transports, without network access.

## Requirements

### Requirement: project-local cache directory creation verification [TEST-CACHE-001]

- **Traces**: `REQ-CACHE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; first creation gitignore and file set, second creation path content invariance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: for app package `<tmp>/myapp`, creation yields `<tmp>/myapp/.webcompy_modules/.gitignore` with content `*` and no other file, and a second creation leaves both paths and contents unchanged.

#### Scenario: Traced requirement 001 holds

- **WHEN** cache creation runs twice for `<tmp>/myapp` in a temporary directory
- **THEN** the `.webcompy_modules` file set and `.gitignore` content SHALL equal the stated values exactly

### Requirement: downloaded wheel cache storage verification [TEST-CACHE-002]

- **Traces**: `REQ-CACHE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; hash-matching seeded wheel zero download reuse, missing seeded wheel single download write
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a seeded `<tmp>/myapp/.webcompy_modules/pyodide-packages/314.0.3/<file_name>` with matching SHA-256 gives download count `0` and that path, and with no seeded file gives download count `1` and the same path written.

#### Scenario: Traced requirement 002 holds

- **WHEN** wheel download runs in a temporary app package with a hash-matching seeded wheel and again with no seeded wheel
- **THEN** the download counts SHALL be `0` and `1` and both returned paths SHALL equal the stated path

### Requirement: runtime asset cache storage verification [TEST-CACHE-003]

- **Traces**: `REQ-CACHE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; empty cache five runtime downloads paths, fully seeded cache zero downloads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an empty `<tmp>/myapp/.webcompy_modules` gives download count `5` and the five files `pyodide.mjs`, `pyodide.asm.wasm`, `pyodide.asm.mjs`, `python_stdlib.zip`, `pyodide-lock.json` under `runtime-assets/314.0.3/pyodide/`, and a seeded set gives count `0`.

#### Scenario: Traced requirement 003 holds

- **WHEN** runtime download runs for version `314.0.3` in an empty temporary cache and again with all five files seeded
- **THEN** the download counts SHALL be `5` and `0` and the five paths SHALL equal the stated paths

### Requirement: dev server disk serving verification [TEST-CACHE-004]

- **Traces**: `REQ-CACHE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; seeded runtime and wheel 200 byte bodies, unseeded filename 404 boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with seeded cache bytes, `GET /_webcompy-assets/314.0.3/pyodide/pyodide.mjs` and `GET /_webcompy-assets/packages/<file_name>` return status `200` with bodies equal to the seeded bytes, and an unseeded filename returns status `404`.

#### Scenario: Traced requirement 004 holds

- **WHEN** the dev server test client requests the seeded runtime asset, the seeded wheel, and an unseeded filename
- **THEN** the statuses SHALL be `200`, `200`, and `404` and the `200` bodies SHALL equal the seeded bytes exactly

### Requirement: static generation cache copy verification [TEST-CACHE-005]

- **Traces**: `REQ-CACHE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; seeded runtime and wheel dist byte copies, zero download count, only dist new top-level entry
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with seeded cache bytes and download count `0`, `<tmp>/dist/_webcompy-assets/314.0.3/pyodide/pyodide.mjs` and `<tmp>/dist/_webcompy-assets/packages/<file_name>` exist with bytes equal to the seeded bytes, and the only new top-level entry in `<tmp>` is `dist`.

#### Scenario: Traced requirement 005 holds

- **WHEN** static generation with local serving runs for a temporary app package with seeded cache bytes
- **THEN** both `dist` paths SHALL exist with the seeded bytes, the download count SHALL be `0`, and the only new `<tmp>` top-level entry SHALL be `dist`

### Requirement: global home cache exclusion verification [TEST-CACHE-006]

- **Traces**: `REQ-CACHE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; seeded global cache unchanged with five local downloads, absent global directory stays absent with five local downloads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `HOME` set to `<tmp>/home` containing one seeded file under `.cache/webcompy/`, a local-serving run gives download count `5`, leaves that seeded file set unchanged, and writes the five runtime files under `<tmp>/myapp/.webcompy_modules/runtime-assets/314.0.3/pyodide/`; with no seeded directory it remains absent.

#### Scenario: Traced requirement 006 holds

- **WHEN** a local-serving run executes with a seeded global cache and again with no global cache directory
- **THEN** the download counts SHALL be `5` and `5`, the seeded set SHALL be unchanged or absent, and the five project-local paths SHALL exist
