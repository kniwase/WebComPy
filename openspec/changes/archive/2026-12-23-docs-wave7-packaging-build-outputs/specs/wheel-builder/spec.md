# Spec Delta

## ADDED Requirements

### Requirement: The wheel builder shall produce PEP 427-compliant wheels without setuptools [REQ-WHEEL-001]

- **Boundary**: `contract`

Every wheel SHALL be a valid PEP 427 `.whl` built without `setuptools`, `distutils`, or `wheel`. Each wheel SHALL contain `.dist-info/METADATA`, `WHEEL`, `top_level.txt`, and `RECORD`; `RECORD` SHALL list each file with its URL-safe-base64 SHA-256 hash and size; `WHEEL` SHALL state `Wheel-Version: 1.0`, `Root-Is-Purelib: true`, and `Tag: py3-none-any`.

#### Scenario: [Contract] Building a wheel with no setuptools dependency

- **WHEN** the wheel builder module is imported
- **THEN** it SHALL NOT import `setuptools`, `distutils`, or `wheel`
- **AND** it SHALL use only standard library modules for archive writing, metadata, and hashing

#### Scenario: [Contract] Wheel RECORD and METADATA compliance

- **WHEN** the CLI builds any wheel
- **THEN** `.dist-info/METADATA` SHALL include `Metadata-Version`, `Name`, and `Version`
- **AND** `.dist-info/RECORD` SHALL list every file with its `sha256` hash and size
- **AND** `.dist-info/top_level.txt` SHALL list the top-level package names

### Requirement: The app wheel shall bundle webcompy core and bundled dependencies (bundled mode) [REQ-WHEEL-002]

- **Boundary**: `api`

With `skip_webcompy=False` (default), `make_webcompy_app_package()` SHALL produce one PEP 427 wheel containing the `webcompy` core package, the application package, and the pure-Python dependencies in `bundled_deps`. The filename SHALL embed a content-derived hash.

#### Scenario: [API] Building an app wheel with webcompy bundled (bundled mode)

- **WHEN** `make_webcompy_app_package()` is called without `skip_webcompy`
- **THEN** the wheel SHALL contain `webcompy/app/`, `webcompy/elements/`, and `webcompy/signal/`
- **AND** the wheel SHALL NOT contain `webcompy_cli/`, `webcompy_server/`, or `webcompy_testing/`
- **AND** `top_level.txt` SHALL list `webcompy` and the app name
- **AND** the filename SHALL match `{app_name}-0+sha.{hash8}-py3-none-any.whl`

#### Scenario: [API] Building an app wheel without bundled dependencies (bundled mode)

- **WHEN** `make_webcompy_app_package(..., bundled_deps=None)` is called without `skip_webcompy`
- **THEN** the wheel SHALL contain only the `webcompy` core package and the app package
- **AND** the filename SHALL follow the content-hash pattern

#### Scenario: [API] Building an app wheel with a single-file module dependency

- **WHEN** a bundled dependency is a single `.py` module with no `__init__.py`, e.g. `six.py`
- **THEN** the wheel SHALL include `six.py` at the archive root, not `six/six.py`
- **AND** `top_level.txt` SHALL list `six` alongside the other top-level packages
- **AND** importing `six` SHALL succeed after the browser runtime loads the wheel

### Requirement: The wheel builder shall support bundled dependencies in the app wheel [REQ-WHEEL-003]

- **Boundary**: `api`

`make_webcompy_app_package()` SHALL accept `bundled_deps` as `list[tuple[str, Path]]` pairs of package name and installed directory. Each directory SHALL be included in the app wheel, and each top-level name SHALL appear in `top_level.txt`.

#### Scenario: [API] Building an app wheel with bundled dependencies

- **WHEN** `make_webcompy_app_package(..., bundled_deps=[("click", click_dir)])` is called
- **THEN** the wheel SHALL contain `webcompy`, the app package, and the `click/` directory
- **AND** `top_level.txt` SHALL list `webcompy`, the app name, and `click`

### Requirement: App wheel filenames shall include a content-hash for cache busting [REQ-WHEEL-004]

- **Boundary**: `contract`

App wheel filenames SHALL be `{normalized_name}-0+sha.{hash8}-py3-none-any.whl`, where `{hash8}` is the first 8 lowercase hex chars of a SHA-256 over canonical inputs: normalized name, canonical `WHEEL` bytes, sorted `top_level.txt` bytes, and sorted `(arc_path, bytes)` payload entries.

#### Scenario: [Contract] Content-hash in app wheel filename

- **WHEN** `make_webcompy_app_package()` builds a wheel for an app named `myapp`
- **THEN** the filename SHALL match `myapp-0+sha.{hash8}-py3-none-any.whl`
- **AND** the filename SHALL have 5 dash-separated components before `.whl`
- **AND** `METADATA` SHALL contain `Version: 0+sha.{hash8}`

#### Scenario: [Contract] Content hash changes when code changes

- **WHEN** the same app is built with different source code
- **THEN** the `{hash8}` component SHALL differ between the two filenames
- **AND** identical source rebuilt repeatedly SHALL produce the same `{hash8}`

#### Scenario: [Contract] Repeated builds across filesystem or dependency ordering stay byte-identical

- **WHEN** identical source is built under different traversal or `bundled_deps` orderings
- **THEN** every build SHALL produce the exact same `{hash8}` filename and byte-identical archive

#### Scenario: [Contract] Content-hash filename propagated to HTML

- **WHEN** the dev server or static generator emits HTML
- **THEN** the generated files manifest SHALL reference the filename returned by `make_webcompy_app_package()`
- **AND** no consumer SHALL compute the wheel filename independently

### Requirement: The wheel builder shall support bundling multiple packages into a single wheel [REQ-WHEEL-005]

- **Boundary**: `api`

`make_bundled_wheel()` SHALL bundle multiple top-level packages into one wheel, list every top-level package in `top_level.txt`, and make each package importable after the browser runtime loads the wheel. Filenames SHALL use PEP 427 normalization via `get_wheel_filename(name, version)`.

#### Scenario: [API] Bundling framework and application

- **WHEN** the CLI builds a bundled wheel containing `webcompy` and `myapp`
- **THEN** `.dist-info/top_level.txt` SHALL contain both `webcompy` and `myapp`
- **AND** `import webcompy` and `import myapp` SHALL succeed after the wheel is loaded
- **AND** exactly one `.whl` file SHALL be produced

#### Scenario: [API] Bundled wheel naming (non-app wheels)

- **WHEN** the CLI builds a bundled wheel for `docs_app` with version `1.0.0`
- **THEN** the filename SHALL be `docs_app-1.0.0-py3-none-any.whl`
- **AND** `get_wheel_filename("docs_app", "1.0.0")` SHALL return `docs_app-1.0.0-py3-none-any.whl`
- **AND** the filename SHALL match the URL referenced in the generated HTML

#### Scenario: [API] Wheel filename consistency across all consumers

- **WHEN** the HTML template, dev server, and static generator each need the wheel filename
- **THEN** the app wheel filename SHALL come from the return value of `make_webcompy_app_package()`
- **AND** non-app wheels SHALL use `get_wheel_filename(name, version)`
- **AND** no consumer SHALL hardcode the wheel filename pattern

### Requirement: The wheel builder shall produce a framework wheel in split mode [REQ-WHEEL-006]

- **Boundary**: `api`

In split mode, `make_browser_webcompy_wheel()` SHALL produce a PEP 427 wheel containing only the `webcompy` core package; `webcompy_cli`, `webcompy_server`, and `webcompy_testing` SHALL NOT appear. The filename SHALL be `webcompy-0+sha.{hash8}-py3-none-any.whl`.

#### Scenario: [API] Building a framework wheel in split mode

- **WHEN** `make_browser_webcompy_wheel()` is called
- **THEN** the wheel SHALL contain `webcompy/app/`, `webcompy/elements/`, and `webcompy/signal/`
- **AND** the wheel SHALL NOT contain `webcompy_cli/`, `webcompy_server/`, or `webcompy_testing/`
- **AND** `top_level.txt` SHALL list only `webcompy`
- **AND** the filename SHALL match `webcompy-0+sha.{hash8}-py3-none-any.whl`

#### Scenario: [API] Framework wheel hash changes when framework contents change

- **WHEN** the `webcompy` package contents change and `make_browser_webcompy_wheel()` is called again
- **THEN** the wheel filename SHALL change

### Requirement: The app wheel in split mode shall bundle the app and all dependencies [REQ-WHEEL-007]

- **Boundary**: `api`

In split mode (`skip_webcompy=True`), `make_webcompy_app_package()` SHALL produce one wheel containing the app package and every bundled pure-Python dependency, named `{app_name}-0+sha.{hash8}-py3-none-any.whl`, without any `webcompy/` entries.

#### Scenario: [API] Building app wheel in split mode

- **WHEN** `make_webcompy_app_package()` is called with `skip_webcompy=True`
- **THEN** the wheel SHALL contain the app package and all bundled dependencies
- **AND** the wheel SHALL NOT contain `webcompy/`
- **AND** the filename SHALL follow the content-hash pattern

### Requirement: Browser wheel contents shall be determined by package structure, not exclusion list [REQ-WHEEL-008]

- **Boundary**: `contract`

Browser wheel contents SHALL be determined by the `webcompy` package root passed to the builder: every `.py`, `.pyi`, `.css`, and `py.typed` file under that root SHALL be included, with no exclusion list.

#### Scenario: [Contract] Contents follow the package root with no exclusion list

- **WHEN** the builder builds a browser wheel from a `webcompy` package root
- **THEN** the wheel SHALL contain only files under the `webcompy/` tree
- **AND** no exclusion-list entry SHALL be required to omit server-only packages

### Requirement: Content-hashed wheels shall compute hashes in a single pass independent of compression and unused version inputs [REQ-WHEEL-009]

- **Boundary**: `contract`

Content-hashed wheel builders SHALL compute `{hash8}` in one pass over canonical uncompressed inputs and write the archive once, never hashing an intermediate compressed ZIP. Caller `version` or `app_version` values SHALL NOT change `{hash8}` or archive bytes when contents are unchanged.

#### Scenario: [Contract] Framework wheel hash is invariant to caller version parameter

- **WHEN** `make_browser_webcompy_wheel()` runs on identical contents with `"0.1.0"` and then `"2.0.0"`
- **THEN** both calls SHALL produce the same `webcompy-0+sha.{hash8}-py3-none-any.whl` filename
- **AND** the two `.whl` files SHALL be byte-identical

#### Scenario: [Contract] App wheel hash is invariant to unused app_version and bundled dependency order

- **WHEN** `make_webcompy_app_package()` runs on identical contents with differing `app_version` values or reordered disjoint `bundled_deps`
- **THEN** every call SHALL produce the same `{normalized_name}-0+sha.{hash8}-py3-none-any.whl` filename and byte-identical archives

### Requirement: Wheel archives shall be emitted deterministically across filesystems and platforms [REQ-WHEEL-010]

- **Boundary**: `contract`

All wheel builders SHALL sort payload entries lexicographically by POSIX archive path before `.dist-info/` files, preserve that order in `RECORD`, and set every entry to `date_time=(1980,1,1,0,0,0)`, `ZIP_DEFLATED`, `create_system=3`, and `external_attr=0o100644<<16`.

#### Scenario: [Contract] Archive entries and RECORD order are independent of filesystem traversal order

- **WHEN** a multi-package tree is built under reversed filesystem traversal order
- **THEN** payload entries SHALL be in lexicographic POSIX-path order followed by `METADATA`, `WHEEL`, `top_level.txt`, `RECORD`
- **AND** `RECORD` first-column order SHALL equal the archive member order
- **AND** every entry SHALL report `date_time=(1980,1,1,0,0,0)`, `create_system=3`, and `external_attr=0o100644<<16`

### Requirement: Package discovery and file collection shall exclude virtual environment directories [REQ-WHEEL-011]

- **Boundary**: `contract`

Package discovery and file collection SHALL always prune `.venv`, `venv`, `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*` directories, so files under them SHALL NOT appear in any wheel or zip archive.

#### Scenario: [Contract] Virtual environment directories inside a package tree are excluded from wheels

- **WHEN** a package directory contains `.venv/` or `venv/` subdirectories holding `.py` files
- **THEN** no file under `.venv/` or `venv/` SHALL be collected into the wheel
- **AND** neither name SHALL appear in `.dist-info/top_level.txt` or `.dist-info/RECORD`

### Requirement: The wheel builder shall produce deterministic content-hashed zip archives for files-mode browser boot [REQ-WHEEL-012]

- **Boundary**: `contract`

`make_browser_webcompy_zip()` and `make_webcompy_app_zip()` SHALL emit `{normalized_name}-0+sha.{hash8}.zip` archives with no `.dist-info/` entries for browser `files` boot. `make_worker_deps_zip()` SHALL emit `worker_{slug}_deps-0+sha.{hash8}.zip` per worker, or `None` when no payload files exist.

#### Scenario: [Contract] Building deterministic framework and app zip archives in split mode

- **WHEN** `make_browser_webcompy_zip()` and `make_webcompy_app_zip(..., skip_webcompy=True)` run for app `myapp`
- **THEN** the framework zip SHALL be `webcompy-0+sha.{hash8}.zip` with only `webcompy/` files and no `.dist-info/` entries
- **AND** the app zip SHALL be `myapp-0+sha.{hash8}.zip` with `myapp/` and bundled deps, without `webcompy/` or `.dist-info/`
- **AND** no `webcompy_cli/`, `webcompy_server/`, `webcompy_testing/`, `.venv/`, or `venv/` entries SHALL appear

#### Scenario: [Contract] Zip archive hash and bytes remain deterministic and version-invariant

- **WHEN** zip builders run repeatedly on identical contents across differing versions or `bundled_deps` orderings
- **THEN** every call SHALL produce the same `{normalized_name}-0+sha.{hash8}.zip` filename and byte-identical contents
- **AND** every entry SHALL use `date_time=(1980,1,1,0,0,0)`, `ZIP_DEFLATED`, `create_system=3`, and `external_attr=0o100644<<16`
- **AND** modifying one source file SHALL change `{hash8}`

#### Scenario: [Contract] Worker dependency zip is content-hashed and empty deps yield None

- **WHEN** `make_worker_deps_zip(dest, "chart", bundled_deps)` runs with a non-empty dependency set
- **THEN** it SHALL emit `worker_chart_deps-0+sha.{hash8}.zip` containing only the worker dependency files
- **AND** an empty dependency set SHALL return `None` and emit no file

### Requirement: Wheel and zip payload collection SHALL reject forbidden secret archive paths unless explicitly allow-listed [REQ-WHEEL-013]

- **Boundary**: `api`

Wheel and zip payload collection SHALL check every archive path against forbidden secret patterns (`connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*credentials*.json`) and raise `WebComPyException` before writing any archive, unless `allow_secret_like_files` matches the path.

#### Scenario: [API] Direct wheel or zip builder invocation rejects secret-pattern paths

- **WHEN** `make_webcompy_app_package`, `make_webcompy_app_zip`, or `make_worker_deps_zip` collects `my_app/connections.toml` or `my_app/keys/private.p8` without an `allow_secret_like_files` match
- **THEN** the builder SHALL raise `WebComPyException`
- **AND** no `.whl` or `.zip` file SHALL be written

## REMOVED Requirements

### Requirement: The wheel builder shall produce PEP 427-compliant wheels without setuptools
**Reason**: Replaced by refreshed `REQ-WHEEL-001` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-001` in ADDED Requirements above.

### Requirement: The app wheel shall bundle webcompy core and bundled dependencies (bundled mode)
**Reason**: Replaced by refreshed `REQ-WHEEL-002` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-002` in ADDED Requirements above.

### Requirement: The wheel builder shall support bundled dependencies in the app wheel
**Reason**: Replaced by refreshed `REQ-WHEEL-003` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-003` in ADDED Requirements above.

### Requirement: App wheel filenames shall include a content-hash for cache busting
**Reason**: Replaced by refreshed `REQ-WHEEL-004` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-004` in ADDED Requirements above.

### Requirement: The wheel builder shall support bundling multiple packages into a single wheel
**Reason**: Replaced by refreshed `REQ-WHEEL-005` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-005` in ADDED Requirements above.

### Requirement: The wheel builder shall produce a framework wheel in split mode
**Reason**: Replaced by refreshed `REQ-WHEEL-006` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-006` in ADDED Requirements above.

### Requirement: The app wheel in split mode shall bundle the app and all dependencies
**Reason**: Replaced by refreshed `REQ-WHEEL-007` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-007` in ADDED Requirements above.

### Requirement: Browser wheel contents shall be determined by package structure, not exclusion list
**Reason**: Replaced by refreshed `REQ-WHEEL-008` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-008` in ADDED Requirements above.

### Requirement: Content-hashed wheels shall compute hashes in a single pass independent of compression and unused version inputs
**Reason**: Replaced by refreshed `REQ-WHEEL-009` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-009` in ADDED Requirements above.

### Requirement: Wheel archives shall be emitted deterministically across filesystems and platforms
**Reason**: Replaced by refreshed `REQ-WHEEL-010` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-010` in ADDED Requirements above.

### Requirement: Package discovery and file collection shall exclude virtual environment directories
**Reason**: Replaced by refreshed `REQ-WHEEL-011` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-011` in ADDED Requirements above.

### Requirement: The wheel builder shall produce deterministic content-hashed zip archives for files-mode browser boot
**Reason**: Replaced by refreshed `REQ-WHEEL-012` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-012` in ADDED Requirements above.

### Requirement: Wheel and zip payload collection SHALL reject forbidden secret archive paths unless explicitly allow-listed
**Reason**: Replaced by refreshed `REQ-WHEEL-013` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-WHEEL-013` in ADDED Requirements above.
