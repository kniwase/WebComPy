# Spec Delta

## MODIFIED Requirements

### Requirement: App wheel filenames shall include a content-hash for cache busting

The app wheel filename SHALL embed a SHA-256 hash derived canonically from the sorted, uncompressed package contents and deterministic wheel metadata, enabling automatic cache busting when application code changes. The filename SHALL follow the PEP 440 local version identifier pattern: `{normalized_name}-0+sha.{hash8}-py3-none-any.whl`, where `{hash8}` is the first 8 lowercase hexadecimal characters of the SHA-256 digest computed in a single pass from canonical inputs (`normalized_name`, canonical `WHEEL` metadata bytes, sorted `top_level.txt` bytes, and lexicographically sorted `(arc_path, file_bytes)` entries), without rewriting the archive in two passes. The `{hash8}` digest SHALL be identical across filesystems, operating systems, compression library implementations, caller-supplied `package_dirs` / `bundled_deps` ordering, and unused intermediate `app_version` arguments whenever the package contents are identical.

#### Scenario: Content-hash in app wheel filename
- **WHEN** `make_webcompy_app_package()` builds an app wheel for an app named `myapp`
- **THEN** the wheel filename SHALL match the pattern `myapp-0+sha.{hash8}-py3-none-any.whl`
- **AND** the filename SHALL be PEP 427-compliant (5 dash-separated parts before `.whl`)
- **AND** the METADATA SHALL contain `Version: 0+sha.{hash8}`

#### Scenario: Content hash changes when code changes
- **WHEN** the same app is built twice with different source code
- **THEN** the two wheel filenames SHALL differ in the `{hash8}` component
- **AND** the same source code built repeatedly SHALL produce the same `{hash8}`

#### Scenario: Repeated builds across filesystem or dependency ordering stay byte-identical
- **WHEN** the same source code is built repeatedly across different directory traversal orders or `bundled_deps` ordering
- **THEN** every build SHALL produce the exact same `{hash8}` filename and byte-identical wheel archive

#### Scenario: Content-hash filename propagated to HTML
- **WHEN** the dev server or static generator produces HTML
- **THEN** the `py-config.packages` URL SHALL reference the content-hashed wheel filename
- **AND** no consumer SHALL compute the wheel filename independently — it SHALL use the filename returned by `make_webcompy_app_package()`

## ADDED Requirements

### Requirement: Content-hashed wheels shall compute hashes in a single pass independent of compression and unused version inputs

Both `make_webcompy_app_package()` and `make_browser_webcompy_wheel()` SHALL compute `{hash8}` in a single pass from canonical uncompressed inputs before writing the wheel archive once, rather than building an intermediate ZIP file and hashing compressed archive bytes. Passing different `version` or `app_version` values to `make_browser_webcompy_wheel()` or `make_webcompy_app_package()` SHALL NOT alter the resulting `{hash8}` or archive bytes when package contents are unchanged.

#### Scenario: Framework wheel hash is invariant to caller version parameter
- **WHEN** `make_browser_webcompy_wheel()` is called on identical `webcompy` package contents with `"0.1.0"` and then with `"2.0.0"`
- **THEN** both calls SHALL produce the exact same filename `webcompy-0+sha.{hash8}-py3-none-any.whl`
- **AND** the resulting `.whl` files SHALL be byte-identical

#### Scenario: App wheel hash is invariant to unused app_version and bundled dependency order
- **WHEN** `make_webcompy_app_package()` is called on identical app and dependency contents with differing `app_version` values or differing `bundled_deps` ordering (for disjoint packages)
- **THEN** all calls SHALL produce the exact same `{normalized_name}-0+sha.{hash8}-py3-none-any.whl` filename and byte-identical wheel archives

### Requirement: Wheel archives shall be emitted deterministically across filesystems and platforms

All wheels produced by `make_wheel()`, `make_bundled_wheel()`, `make_browser_webcompy_wheel()`, and `make_webcompy_app_package()` SHALL discover packages and collect files in deterministic sorted order, sort all archive payload entries (and optional extra files) lexicographically by POSIX archive path before `.dist-info/` metadata (`METADATA`, `WHEEL`, `top_level.txt`, `RECORD`), and normalize ZIP entry metadata to `date_time=(1980, 1, 1, 0, 0, 0)`, `compress_type=ZIP_DEFLATED`, `create_system=3`, and `external_attr=0o100644 << 16`. `RECORD` entries SHALL preserve that exact archive emission order.

#### Scenario: Archive entries and RECORD order are independent of filesystem traversal order
- **WHEN** a package containing multiple nested subpackages and modules is built under reversed or arbitrary filesystem directory iteration order
- **THEN** the emitted ZIP archive entries and `.dist-info/RECORD` lines SHALL be ordered lexicographically by POSIX archive path before `.dist-info/` files
- **AND** every archive entry SHALL report `date_time == (1980, 1, 1, 0, 0, 0)`, `create_system == 3`, and `external_attr == (0o100644 << 16)`

### Requirement: Package discovery and file collection shall exclude virtual environment directories

During package discovery and file collection across all wheel builders, `.venv` and `venv` directories SHALL always be pruned alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*` directories so local virtual environments placed inside an application or package directory are never bundled into wheels.

#### Scenario: Virtual environment directories inside a package tree are excluded from wheels
- **WHEN** a package directory contains `.venv/` or `venv/` subdirectories containing `.py` files
- **THEN** no files under `.venv/` or `venv/` SHALL be discovered as packages or included in the generated wheel
- **AND** `.venv` and `venv` SHALL NOT appear in `.dist-info/top_level.txt` or `.dist-info/RECORD`
