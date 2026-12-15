# Wheel Builder

## Purpose

The wheel builder produces PEP 427-compliant Python wheels for browser deployment without depending on setuptools or wheel. It supports bundling the webcompy framework and user application into a single wheel. Resource files are handled by the `ResourcePort` mechanism instead of being bundled into wheels. This eliminates the `SetuptoolsDeprecationWarning` and reduces browser load overhead.

In the refactored package structure, the wheel builder moves to `webcompy_cli._wheel_builder` (formerly `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py`). The browser wheel now contains only the `webcompy` core package — `webcompy_cli`, `webcompy_server`, and `webcompy_testing` are separate packages and do not need explicit exclusion. The `_BROWSER_ONLY_EXCLUDE` mechanism is no longer necessary.

## Requirements

### Requirement: The wheel builder shall produce PEP 427-compliant wheels without setuptools
All wheels produced by the builder SHALL be valid PEP 427 `.whl` files. The builder SHALL NOT depend on `setuptools`, `distutils`, or `wheel`. The builder module SHALL live at `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py` (formerly `webcompy/cli/_wheel_builder.py`). Each wheel SHALL contain a `.dist-info/` directory with `METADATA`, `WHEEL`, `top_level.txt`, and `RECORD` files. The `RECORD` file SHALL list every file with its `sha256` hash (URL-safe base64, no padding) and size. The `.dist-info/WHEEL` SHALL include `Wheel-Version: 1.0`, `Root-Is-Purelib: true`, and `Tag: py3-none-any`.

#### Scenario: Building a wheel with no setuptools dependency
- **WHEN** the wheel builder module is imported
- **THEN** it SHALL NOT import `setuptools`, `distutils`, or `wheel`
- **AND** it SHALL only use Python standard library modules (`zipfile`, `hashlib`, `pathlib`, `os`, `re`)

#### Scenario: Wheel RECORD and METADATA compliance
- **WHEN** the CLI builds any wheel
- **THEN** the `.dist-info/METADATA` SHALL include `Metadata-Version`, `Name`, and `Version`
- **AND** the `.dist-info/RECORD` SHALL list every file with its `sha256` hash and size
- **AND** the `.dist-info/top_level.txt` SHALL list the top-level package name(s)

### Requirement: The app wheel shall bundle webcompy core and bundled dependencies (bundled mode)
When `wheel_mode="bundled"` (default), `make_webcompy_app_package()` SHALL produce a single PEP 427 wheel containing the `webcompy` core package (not `webcompy_cli`, `webcompy_server`, or `webcompy_testing`), the application package, and appropriate pure-Python dependencies based on `serve_all_deps`. The `_BROWSER_ONLY_EXCLUDE` mechanism is no longer needed because the packages are physically separate. The wheel filename SHALL include a content-derived hash for cache busting (see Content-hash wheel filename requirement).

#### Scenario: Building an app wheel with webcompy bundled (bundled mode)
- **WHEN** `make_webcompy_app_package()` is called with `wheel_mode="bundled"`
- **THEN** the resulting wheel SHALL contain `webcompy/app/`, `webcompy/elements/`, `webcompy/reactive/`, etc.
- **AND** the wheel SHALL NOT contain `webcompy_cli/`, `webcompy_server/`, or `webcompy_testing/`
- **AND** `top_level.txt` SHALL list `webcompy` and the app name
- **AND** the wheel filename SHALL follow the content-hash pattern `{app_name}-0+sha.{hash8}-py3-none-any.whl`

#### Scenario: Building an app wheel without bundled dependencies (bundled mode)
- **WHEN** `make_webcompy_app_package(..., bundled_deps=None)` is called with `wheel_mode="bundled"`
- **THEN** the resulting wheel SHALL contain `webcompy` core and the app package only
- **AND** the wheel filename SHALL follow the content-hash pattern

#### Scenario: Building an app wheel with a single-file module dependency
- **WHEN** a bundled dependency extracted from a CDN wheel is a single `.py` file module (no `__init__.py`, just a top-level `.py` file, e.g., `six.py`)
- **THEN** the wheel SHALL include that `.py` file at the wheel root level (e.g., `six.py`, not `six/six.py`)
- **AND** `top_level.txt` SHALL list the module name alongside other top-level packages
- **AND** importing that module SHALL work after PyScript loads the wheel

### Requirement: The wheel builder shall support bundled dependencies in the app wheel
`make_webcompy_app_package()` SHALL accept an optional `bundled_deps` parameter of type `list[tuple[str, pathlib.Path]]`. When provided, each tuple represents a package name and its installed directory path. These directories SHALL be included in the app wheel alongside the app package, and their top-level names SHALL appear in `top_level.txt`.

#### Scenario: Building an app wheel with bundled dependencies
- **WHEN** `make_webcompy_app_package(..., bundled_deps=[("click", Path("/site-packages/click"))])` is called
- **THEN** the resulting wheel SHALL contain webcompy, the app package, and `click/` directory
- **AND** `top_level.txt` SHALL list `webcompy`, the app name, and `click`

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

### Requirement: The wheel builder shall support bundling multiple packages into a single wheel
The wheel builder SHALL be able to bundle multiple top-level packages (e.g., the webcompy framework and a user application) into a single wheel. The bundled wheel SHALL list all top-level packages in `top_level.txt`. Both packages SHALL be importable after PyScript loads the wheel. The wheel filename SHALL be derived from the app package name using PEP 427 normalization (underscores, not hyphens, in the distribution name component), and a helper function SHALL compute this filename for use by all consumers.

#### Scenario: Bundling framework and application
- **WHEN** the CLI builds a bundled wheel containing `webcompy` and `myapp` packages
- **THEN** the `.dist-info/top_level.txt` SHALL contain both `webcompy` and `myapp`
- **AND** `import webcompy` SHALL work after the wheel is installed
- **AND** `import myapp` SHALL work after the wheel is installed
- **AND** only a single `.whl` file SHALL be produced

#### Scenario: Bundled wheel naming (non-app wheels)
- **WHEN** the CLI builds a bundled wheel for an app package named `docs_app` with version `25.107.43200`
- **THEN** the wheel file name SHALL be `docs_app-25.107.43200-py3-none-any.whl`
- **AND** `get_wheel_filename("docs_app", "25.107.43200")` SHALL return `"docs_app-25.107.43200-py3-none-any.whl"`
- **AND** the filename SHALL match the URL referenced in the generated HTML

#### Scenario: Wheel filename consistency across all consumers
- **WHEN** the HTML template, dev server, and static generator each need the wheel filename
- **THEN** the app wheel filename SHALL come from the return value of `make_webcompy_app_package()`
- **AND** non-app wheels SHALL use `get_wheel_filename(name, version)` from the wheel builder module
- **AND** no consumer SHALL hardcode the wheel filename pattern

### Requirement: The wheel builder shall produce a framework wheel in split mode
When `wheel_mode="split"`, `make_browser_webcompy_wheel()` SHALL produce a PEP 427 wheel containing the `webcompy` core package only (not `webcompy_cli`, `webcompy_server`, or `webcompy_testing`). `_BROWSER_ONLY_EXCLUDE` is no longer needed. The wheel filename SHALL use a content-derived hash: `webcompy-0+sha.{hash8}-py3-none-any.whl`.

#### Scenario: Building a framework wheel in split mode
- **WHEN** `make_browser_webcompy_wheel()` is called
- **THEN** the resulting wheel SHALL contain `webcompy/app/`, `webcompy/elements/`, `webcompy/reactive/`, etc.
- **AND** the wheel SHALL NOT contain `webcompy_cli/`, `webcompy_server/`, or `webcompy_testing/`
- **AND** `top_level.txt` SHALL list `webcompy`
- **AND** the wheel filename SHALL follow the content-hash pattern `webcompy-0+sha.{hash8}-py3-none-any.whl`

#### Scenario: Framework wheel hash changes on version upgrade
- **WHEN** a new version of webcompy is released and `make_browser_webcompy_wheel()` is called again
- **THEN** the wheel filename SHALL change, invalidating browser caches for all users

### Requirement: The app wheel in split mode shall bundle the app and all dependencies
When `wheel_mode="split"`, `make_webcompy_app_package()` SHALL produce a wheel containing the app package, its assets, and ALL pure-Python dependencies (both locally-installed and CDN-downloaded). The wheel filename SHALL use content-hash: `{app_name}-0+sha.{hash8}-py3-none-any.whl`. Dependencies are NOT split into individual wheels.

#### Scenario: Building app wheel in split mode
- **WHEN** `make_webcompy_app_package()` is called with `wheel_mode="split"`
- **THEN** the resulting wheel SHALL contain the app package, its assets, and all bundled dependencies
- **AND** the wheel SHALL NOT contain `webcompy/` (framework is a separate wheel)
- **AND** the filename SHALL follow the content-hash pattern

### Requirement: Browser wheel contents shall be determined by package structure, not exclusion list

With the package split, the browser wheel SHALL contain only the `webcompy` core package. Because `webcompy_cli`, `webcompy_server`, and `webcompy_testing` are physically separate packages, they SHALL NOT appear in the browser wheel without needing any explicit `_BROWSER_ONLY_EXCLUDE` mechanism. The wheel builder SHALL discover `webcompy` package files from its package root and include all `.py`, `.pyi`, and `py.typed` files.

#### Scenario: No _BROWSER_ONLY_EXCLUDE needed
- **WHEN** the wheel builder builds a browser wheel
- **THEN** the `_BROWSER_ONLY_EXCLUDE` list SHALL be empty or removed
- **AND** the wheel SHALL naturally contain only files under the `webcompy/` directory tree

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

### Requirement: The wheel builder shall produce an isolated MicroPython renderer zip archive for hybrid main-thread boot

`webcompy_cli._wheel_builder` SHALL expose `make_mpy_renderer_zip(webcompy_package_dir: pathlib.Path, dest: pathlib.Path) -> pathlib.Path` emitting a deterministic content-hashed `webcompy_mpy-0+sha.{hash8}.zip` archive for `<script type="mpy">` `files` extraction. The archive SHALL contain exclusively a MicroPython-compatible `webcompy/__init__.py` namespace stub (free of `__future__`, `importlib`, and `typing` imports) and the `.py` modules under `webcompy/_mpy_renderer/`, sorted lexicographically by POSIX archive path with normalized ZIP entry metadata (`date_time == (1980, 1, 1, 0, 0, 0)`, `compress_type == ZIP_DEFLATED`, `create_system == 3`, `external_attr == (0o100644 << 16)`) and single-pass canonical SHA-256 hashing. Zero user-application modules, zero third-party dependencies, zero `.dist-info/` files, and zero CPython-only `webcompy` subpackages SHALL be included in `webcompy_mpy-0+sha.{hash8}.zip`.

#### Scenario: Building deterministic isolated MicroPython renderer archive
- **WHEN** `make_mpy_renderer_zip(webcompy_package_dir, dest)` is invoked
- **THEN** it SHALL write `webcompy_mpy-0+sha.{hash8}.zip` containing only `webcompy/__init__.py` (MicroPython-safe stub) and `webcompy/_mpy_renderer/*.py`
- **AND** importing `webcompy._mpy_renderer.boot` from the extracted archive SHALL NOT execute the full CPython `packages/webcompy/src/webcompy/__init__.py`
- **AND** repeated builds on identical `_mpy_renderer` contents SHALL produce byte-identical archives and identical `{hash8}` digests while edits outside `_mpy_renderer/` leave `{hash8}` unchanged

### Requirement: Wheel and zip payload collection SHALL reject forbidden secret archive paths unless explicitly allow-listed

`_collect_package_files` and `_collect_multi_package_payload` (used by `make_webcompy_app_package`, `make_webcompy_app_zip`, `make_worker_deps_zip`, `make_wheel`, and `make_bundled_wheel`) SHALL check every collected archive path against default forbidden secret patterns (`connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*credentials*.json`) and raise `WebComPyException` before writing any archive unless matched by `allow_secret_like_files`.

#### Scenario: Direct wheel or zip builder invocation rejects package_data or extra_files matching secret patterns

- **WHEN** `make_webcompy_app_package`, `make_webcompy_app_zip`, or `make_worker_deps_zip` is invoked on a package whose collected entries include `my_app/connections.toml` or `my_app/keys/private.p8` without an explicit `allow_secret_like_files` match
- **THEN** the builder SHALL raise `WebComPyException` and SHALL NOT emit the `.whl` or `.zip` file on disk
