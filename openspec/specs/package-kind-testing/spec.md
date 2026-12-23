# package-kind-testing Specification

## Purpose

Verification specification for `package-kind`: each requirement traces exactly one `REQ-PKGKIND-*` requirement to deterministic, environment-independent pass criteria exercisable with CPython unit tests using fixture Pyodide lock mappings and temporary local package directories, without a browser. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: PackageKind three-member classification verification [TEST-PKGKIND-001]

- **Traces**: `REQ-PKGKIND-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; exact member set and string values, member count three
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the member set equals `{WASM, CDN_PURE_PYTHON, LOCAL_PURE_PYTHON}` with values `"wasm"`, `"cdn_pure_python"`, and `"local_pure_python"`, and its size equals `3`.

#### Scenario: Traced requirement 001 holds

- **WHEN** the `PackageKind` members and values are enumerated
- **THEN** the member set and values SHALL equal the stated values exactly

### Requirement: WASM filename classification and local-package verification [TEST-PKGKIND-002]

- **Traces**: `REQ-PKGKIND-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; wasm32 filename across package_type values, non-wasm32 filename CDN pure-Python, lock-absent local pure-Python, lock-absent native-extension error count
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `wasm32` lock `file_name` classifies as `WASM` for every `package_type` value including absent, a non-`wasm32` lock `file_name` classifies as `CDN_PURE_PYTHON`, a lock-absent pure-Python local package classifies as `LOCAL_PURE_PYTHON`, and a lock-absent explicit local package with a `.so` file yields one error containing `C extension`.

#### Scenario: Traced requirement 002 holds

- **WHEN** classification runs on the lock fixtures and on temporary local pure-Python and `.so`-containing packages
- **THEN** the three kinds SHALL equal the stated values and the error count SHALL equal `1`

### Requirement: ClassifiedDependency kind-field categorization verification [TEST-PKGKIND-003]

- **Traces**: `REQ-PKGKIND-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; three fixture kinds mapping, exact field-name set, boolean categorization field absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: classified results for `numpy`, `packaging`, and `flask` fixtures carry kinds `WASM`, `CDN_PURE_PYTHON`, and `LOCAL_PURE_PYTHON` respectively, and the field set equals `{name, version, source, kind, pyodide_file_name, pyodide_sha256, pkg_dir}` with no boolean categorization field.

#### Scenario: Traced requirement 003 holds

- **WHEN** the three fixtures are classified and the resulting field set is inspected
- **THEN** the three kinds and the field set SHALL equal the stated values exactly

### Requirement: ClassifiedDependency source and Pyodide metadata verification [TEST-PKGKIND-004]

- **Traces**: `REQ-PKGKIND-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; WASM lock filename sha256 and absent pkg_dir, local pure-Python pkg_dir and absent Pyodide metadata
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `WASM` entry equals its fixture `name`, `version`, `source`, lock `file_name`, and lock `sha256` with `pkg_dir` equal to `None`, and a `LOCAL_PURE_PYTHON` entry equals its fixture `name`, `version`, and `source` with `pkg_dir` equal to the temporary local path and both Pyodide fields equal to `None`.

#### Scenario: Traced requirement 004 holds

- **WHEN** the WASM lock fixture and a temporary local pure-Python package are classified
- **THEN** every stated field value SHALL equal the fixture value exactly
