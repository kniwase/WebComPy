# Spec Delta

## ADDED Requirements

### Requirement: The wheel builder shall produce deterministic content-hashed zip archives for files-mode browser boot

`webcompy_cli._wheel_builder` SHALL expose `get_zip_filename()`, `make_browser_webcompy_zip()`, and `make_webcompy_app_zip()` alongside `.whl` builders to emit `{normalized_name}-0+sha.{hash8}.zip` archives for PyScript `files` extraction. Archives SHALL omit `.dist-info/`, exclude server-only packages and virtualenvs, compute `{hash8}` in one canonical pass independent of traversal/dependency order or caller versions, and normalize ZIP entry metadata.

#### Scenario: Building deterministic framework and app zip archives in split mode
- **WHEN** `make_browser_webcompy_zip()` and `make_webcompy_app_zip(..., skip_webcompy=True)` are called for an app named `myapp`
- **THEN** `make_browser_webcompy_zip()` SHALL emit `webcompy-0+sha.{hash8}.zip` containing `webcompy/` files and no `.dist-info/` entries
- **AND** `make_webcompy_app_zip(..., skip_webcompy=True)` SHALL emit `myapp-0+sha.{hash8}.zip` containing `myapp/` (and any bundled pure-Python dependencies) without `webcompy/` or `.dist-info/` entries
- **AND** no `webcompy_cli/`, `webcompy_server/`, `webcompy_testing/`, `.venv/`, or `venv/` entries SHALL be included

#### Scenario: Zip archive hash and bytes remain deterministic and version-invariant
- **WHEN** `make_browser_webcompy_zip()` or `make_webcompy_app_zip()` is called repeatedly on identical package contents across differing caller version arguments or `bundled_deps` ordering
- **THEN** every call SHALL produce the exact same `{normalized_name}-0+sha.{hash8}.zip` filename and byte-identical archive contents
- **AND** every archive entry SHALL use `date_time == (1980, 1, 1, 0, 0, 0)`, `compress_type == ZIP_DEFLATED`, `create_system == 3`, and `external_attr == (0o100644 << 16)`
- **AND** modifying any source file SHALL change `{hash8}` in the emitted filename
