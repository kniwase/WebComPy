# wheel-builder-testing Specification

## Purpose

Verification specification for `wheel-builder` requirements: each requirement traces exactly one `REQ-WHEEL-*` requirement to deterministic, environment-independent pass criteria using temporary package trees and exact archive member lists, hashes, and bytes, without wall-clock thresholds.

## Requirements

### Requirement: PEP 427 wheel format verification [TEST-WHEEL-001]

- **Traces**: `REQ-WHEEL-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; no `setuptools`/`distutils`/`wheel` import; exact `.dist-info` members; `RECORD` hashes/sizes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: namelist equals sorted payload plus `METADATA`, `WHEEL`, `top_level.txt`, `RECORD`; `WHEEL` states `Wheel-Version: 1.0`, `Root-Is-Purelib: true`, `Tag: py3-none-any`; each `RECORD` hash equals the URL-safe-base64 SHA-256 of its member bytes.

#### Scenario: Traced requirement 001 holds

- **WHEN** a minimal package is built and the builder module imports are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Bundled app wheel contents verification [TEST-WHEEL-002]

- **Traces**: `REQ-WHEEL-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; bundled build; `bundled_deps=None`; single-file `six.py` at root; exact members/`top_level.txt`; hash filename
- **Pass-Criteria**: The traced behavior SHALL hold exactly: members equal sorted `webcompy/`+app+dependency payloads; `six.py` case yields exactly `six.py` at root; `top_level.txt` equals sorted top-level names; filename matches `{name}-0+sha.{hash8}-py3-none-any.whl` (8 lowercase hex).

#### Scenario: Traced requirement 002 holds

- **WHEN** bundled, no-deps, and single-file-module app builds run on temporary package trees
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Bundled dependencies in app wheel verification [TEST-WHEEL-003]

- **Traces**: `REQ-WHEEL-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `bundled_deps` name/path pairs, dependency members present, `top_level.txt` includes each dependency name
- **Pass-Criteria**: The traced behavior SHALL hold exactly: namelist contains `click/__init__.py` and `click/core.py` for the `click` fixture, and `top_level.txt` lines equal `click`, the app name, and `webcompy` in sorted order.

#### Scenario: Traced requirement 003 holds

- **WHEN** `make_webcompy_app_package()` runs with `bundled_deps=[("click", click_dir)]`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Content-hash filename verification [TEST-WHEEL-004]

- **Traces**: `REQ-WHEEL-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; filename/`METADATA` version; hash change on edit; stability on rebuild/reorder; manifest uses returned filename
- **Pass-Criteria**: The traced behavior SHALL hold exactly: filename equals `{normalized_name}-0+sha.{hash8}-py3-none-any.whl`; `METADATA` contains `Version: 0+sha.{hash8}` (same `{hash8}`); edited source changes `{hash8}`; identical source under any ordering yields identical filename and bytes.

#### Scenario: Traced requirement 004 holds

- **WHEN** identical and edited sources are built repeatedly under reordered traversal and dependency lists
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Multi-package bundled wheel verification [TEST-WHEEL-005]

- **Traces**: `REQ-WHEEL-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; one `.whl` for `webcompy`+`myapp`; `top_level.txt`; imports after load; `get_wheel_filename` exact string
- **Pass-Criteria**: The traced behavior SHALL hold exactly: exactly one `.whl`; `top_level.txt` contains `webcompy` and `myapp`; both imports succeed; `get_wheel_filename("docs_app", "1.0.0")` equals `docs_app-1.0.0-py3-none-any.whl`.

#### Scenario: Traced requirement 005 holds

- **WHEN** a bundled wheel with `webcompy` and `myapp` is built, loaded, and named via `get_wheel_filename`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Split framework wheel verification [TEST-WHEEL-006]

- **Traces**: `REQ-WHEEL-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; framework-only members; no server-package members; `top_level.txt`=`webcompy`; hash filename changes on edit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: members equal sorted `webcompy/` payload plus four `.dist-info` files; zero members start with `webcompy_cli/`, `webcompy_server/`, `webcompy_testing/`; filename matches `webcompy-0+sha.{hash8}-py3-none-any.whl` and changes after an edit.

#### Scenario: Traced requirement 006 holds

- **WHEN** `make_browser_webcompy_wheel()` runs before and after a framework source edit
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Split app wheel verification [TEST-WHEEL-007]

- **Traces**: `REQ-WHEEL-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `skip_webcompy=True` app members, bundled dependency members, absence of `webcompy/` members and `top_level.txt` entry, content-hash filename
- **Pass-Criteria**: The traced behavior SHALL hold exactly: namelist contains the app and dependency payloads and zero members starting with `webcompy/`; `top_level.txt` excludes `webcompy`; filename matches `{app_name}-0+sha.{hash8}-py3-none-any.whl`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `make_webcompy_app_package()` runs with `skip_webcompy=True` and bundled dependencies
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Package-structure-determined contents verification [TEST-WHEEL-008]

- **Traces**: `REQ-WHEEL-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `.py`/`.pyi`/`.css`/`py.typed` collection from the given package root, exact member list equality, no exclusion configuration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: member payload equals the exact sorted list of `.py`, `.pyi`, `.css`, and `py.typed` files under the fixture `webcompy/` root, with zero members outside that tree.

#### Scenario: Traced requirement 008 holds

- **WHEN** a browser wheel is built from a fixture root holding `.py`, `.pyi`, `.css`, and `py.typed` files
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Single-pass content hash verification [TEST-WHEEL-009]

- **Traces**: `REQ-WHEEL-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; versions `"0.1.0"`/`"2.0.0"`; differing `app_version`; reversed disjoint `bundled_deps`; byte equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: every version/order variant yields the identical filename and byte-identical archive; one edited byte changes `{hash8}`.

#### Scenario: Traced requirement 009 holds

- **WHEN** content-hashed wheel builders run under differing caller versions and dependency orders on identical trees
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Deterministic archive emission verification [TEST-WHEEL-010]

- **Traces**: `REQ-WHEEL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; reversed/shuffled traversal; exact namelist/`RECORD` order; normalized entry metadata; byte equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: namelist equals sorted payload then `METADATA`, `WHEEL`, `top_level.txt`, `RECORD`; `RECORD` paths equal namelist; every entry reports `(1980,1,1,0,0,0)`, `ZIP_DEFLATED`, `3`, `0o100644<<16`; all variants byte-identical.

#### Scenario: Traced requirement 010 holds

- **WHEN** wheels are built under forward, reversed, and shuffled directory traversal
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Virtual-environment exclusion verification [TEST-WHEEL-011]

- **Traces**: `REQ-WHEEL-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `.venv` and `venv` fixtures inside the package tree, discovery exclusion, collection exclusion including `package_data` globs, absence from `top_level.txt` and `RECORD`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: zero members contain a `.venv` or `venv` path segment; `top_level.txt` and `RECORD` contain neither name; collected payload equals the non-venv fixture file list exactly.

#### Scenario: Traced requirement 011 holds

- **WHEN** a package tree with `.venv/` and `venv/` subdirectories is discovered, collected, and built
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Deterministic zip archives verification [TEST-WHEEL-012]

- **Traces**: `REQ-WHEEL-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; zip members, no `.dist-info/`; invariance; edit sensitivity; worker `None`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: namelists equal sorted payloads, zero `.dist-info/`; variants identical filename/bytes; entries report `(1980,1,1,0,0,0)`, `ZIP_DEFLATED`, `3`, `0o100644<<16`; worker archive matches `worker_{slug}_deps-0+sha.{hash8}.zip`; empty deps yield `None`, no file.

#### Scenario: Traced requirement 012 holds

- **WHEN** framework, app, and worker zip builders run repeatedly under differing versions and dependency orders, plus an empty worker call
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Forbidden secret path rejection verification [TEST-WHEEL-013]

- **Traces**: `REQ-WHEEL-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `connections.toml`/`private.p8` via wheel/zip/worker builders; raise + no file; exact allow match emits
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each builder raises `WebComPyException` and destination gains zero files; exact allow-list match emits the archive containing that member.

#### Scenario: Traced requirement 013 holds

- **WHEN** wheel, zip, and worker builders run on secret-pattern fixtures without and with an exact allow-list match
- **THEN** every stated pass criterion SHALL hold with exact value equality
