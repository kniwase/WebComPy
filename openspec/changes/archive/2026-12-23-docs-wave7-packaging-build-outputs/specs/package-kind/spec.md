# Spec Delta

## ADDED Requirements

### Requirement: PackageKind shall classify packages into three mutually exclusive categories [REQ-PKGKIND-001]

- **Boundary**: `contract`

`PackageKind` SHALL define exactly three members: `WASM` for Pyodide-lock packages whose wheel filename contains `wasm32`, `CDN_PURE_PYTHON` for Pyodide-lock packages whose wheel filename does not contain `wasm32`, and `LOCAL_PURE_PYTHON` for pure-Python packages absent from the Pyodide lock. Each package SHALL have exactly one member.

#### Scenario: [Contract] PackageKind enum values

- **WHEN** code references `PackageKind`
- **THEN** `PackageKind.WASM` (`"wasm"`), `PackageKind.CDN_PURE_PYTHON` (`"cdn_pure_python"`), and `PackageKind.LOCAL_PURE_PYTHON` (`"local_pure_python"`) SHALL be the only members
- **AND** each package SHALL belong to exactly one member

### Requirement: WASM packages shall be identified by wheel filename platform tag [REQ-PKGKIND-002]

- **Boundary**: `api`

Classification SHALL use the Pyodide lock `file_name`: containing `wasm32` SHALL classify as `WASM`; without `wasm32` SHALL classify as `CDN_PURE_PYTHON`. The lock `package_type` field SHALL NOT determine the kind. Absent from the lock, a package SHALL classify as `LOCAL_PURE_PYTHON` only when its local package contains no `.so`, `.pyd`, or `.dylib` file.

#### Scenario: [API] WASM package detection via filename

- **WHEN** a Pyodide lock entry has `file_name` containing `"wasm32"`
- **THEN** the package SHALL classify as `PackageKind.WASM`

#### Scenario: [API] Pure-Python CDN package detection via filename

- **WHEN** a Pyodide lock entry has `file_name` without `"wasm32"` (e.g., `packaging-24.2-py3-none-any.whl`)
- **THEN** the package SHALL classify as `PackageKind.CDN_PURE_PYTHON`

#### Scenario: [API] Package not in Pyodide lock

- **WHEN** a dependency is absent from the Pyodide lock
- **AND** its local package contains no `.so`, `.pyd`, or `.dylib` file
- **THEN** the package SHALL classify as `PackageKind.LOCAL_PURE_PYTHON`

#### Scenario: [API] Local C-extension package not in Pyodide lock

- **WHEN** an explicit dependency is absent from the Pyodide lock
- **AND** its local package contains a `.so`, `.pyd`, or `.dylib` file
- **THEN** an error SHALL state the package is a C extension not available in Pyodide

### Requirement: ClassifiedDependency shall use PackageKind instead of overlapping booleans [REQ-PKGKIND-003]

- **Boundary**: `contract`

`ClassifiedDependency` SHALL carry categorization only in its `kind: PackageKind` field. Separate boolean categorization fields SHALL NOT exist on `ClassifiedDependency`, and `kind` SHALL be the sole categorization value for every classified package.

#### Scenario: [Contract] WASM package classification

- **WHEN** `numpy` is classified from a Pyodide lock entry with a `wasm32` filename
- **THEN** `ClassifiedDependency.kind` SHALL be `PackageKind.WASM`
- **AND** no separate boolean categorization field SHALL exist

#### Scenario: [Contract] CDN pure-Python package classification

- **WHEN** `packaging` is classified from a Pyodide lock entry with a `py3-none-any` filename
- **THEN** `ClassifiedDependency.kind` SHALL be `PackageKind.CDN_PURE_PYTHON`

#### Scenario: [Contract] Local pure-Python package classification

- **WHEN** `flask` is absent from the Pyodide lock and is a locally installed pure-Python package
- **THEN** `ClassifiedDependency.kind` SHALL be `PackageKind.LOCAL_PURE_PYTHON`

### Requirement: ClassifiedDependency shall retain source, version, and Pyodide metadata fields [REQ-PKGKIND-004]

- **Boundary**: `contract`

`ClassifiedDependency` SHALL retain `name`, `version`, `source` (`"explicit"`/`"transitive"`), `kind`, `pyodide_file_name`, `pyodide_sha256`, `pkg_dir`. Lock kinds SHALL carry lock `file_name`/`sha256`; `LOCAL_PURE_PYTHON` SHALL have `None` Pyodide fields and local `pkg_dir`. `WASM` `pkg_dir` SHALL be `None`; `CDN_PURE_PYTHON` `pkg_dir` SHALL be local path when found, else `None`.

#### Scenario: [Contract] WASM package metadata

- **WHEN** `numpy` classifies as `PackageKind.WASM`
- **THEN** `pyodide_file_name` SHALL equal the Pyodide lock wheel filename
- **AND** `pyodide_sha256` SHALL equal the Pyodide lock SHA-256 value
- **AND** `pkg_dir` SHALL be `None`

#### Scenario: [Contract] Local pure-Python package metadata

- **WHEN** `flask` classifies as `PackageKind.LOCAL_PURE_PYTHON`
- **THEN** `pkg_dir` SHALL equal the local package path
- **AND** `pyodide_file_name` and `pyodide_sha256` SHALL be `None`

## REMOVED Requirements

### Requirement: PackageKind shall classify packages into three mutually exclusive categories
**Reason**: Replaced by refreshed `REQ-PKGKIND-001` with a Boundary declaration, prefixed scenarios, and a body under 400 chars.
**Migration**: See `REQ-PKGKIND-001` in ADDED Requirements above.

### Requirement: WASM packages shall be identified by wheel filename platform tag
**Reason**: Replaced by refreshed `REQ-PKGKIND-002` with a Boundary declaration, prefixed scenarios, and a body under 400 chars.
**Migration**: See `REQ-PKGKIND-002` in ADDED Requirements above.

### Requirement: ClassifiedDependency shall use PackageKind instead of overlapping booleans
**Reason**: Replaced by refreshed `REQ-PKGKIND-003` with a Boundary declaration, prefixed scenarios, and a body under 400 chars.
**Migration**: See `REQ-PKGKIND-003` in ADDED Requirements above.

### Requirement: ClassifiedDependency shall retain source, version, and Pyodide metadata fields
**Reason**: Replaced by refreshed `REQ-PKGKIND-004` with a Boundary declaration, prefixed scenarios, and a body under 400 chars.
**Migration**: See `REQ-PKGKIND-004` in ADDED Requirements above.
