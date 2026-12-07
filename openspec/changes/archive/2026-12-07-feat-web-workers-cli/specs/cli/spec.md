# Spec Delta

## ADDED Requirements

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts from app.workers

When `app._worker_registry` has workers, `resolve_build_artifacts()` SHALL validate each `WebWorker`: reject entries with neither `script` nor `entrypoint`, skip codegen when `script` is explicit, and for `entrypoint` validate `<module>:<attr>` identifiers and source-file presence without importing worker modules. Valid entries emit deterministic `{slug}-{hash8}.py` scripts mirroring split `.zip` `sys.path` before `run_worker(...)`.

#### Scenario: Generating bootstrap scripts for entrypoint workers

- **WHEN** an app registers `WebWorker("math", entrypoint="myapp.workers.math:worker")` with `script=None` and builds with `resolve_build_artifacts()`
- **THEN** a deterministic `{slug}-{hash8}.py` script SHALL be generated that imports `myapp.workers.math`, resolves `worker`, and calls `run_worker(...)`
- **AND** worker modules containing browser-only top-level imports SHALL NOT be executed on CPython during build

#### Scenario: Split files-zip mode includes archive sys.path entries in worker bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives and registers an `entrypoint` worker
- **THEN** the generated bootstrap script SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread bootloader before importing the worker module

#### Scenario: Explicit script skips codegen and missing script/entrypoint fails fast

- **WHEN** a registered worker provides an explicit `script` URL
- **THEN** no bootstrap script SHALL be generated for that worker
- **WHEN** a registered worker omits both `script` and `entrypoint`, or declares an invalid `<module>:<attr>` syntax or non-existent module source path
- **THEN** `resolve_build_artifacts()` SHALL raise `WebComPyException`

#### Scenario: Zero-worker applications pay zero worker overhead

- **WHEN** an application never accesses `app.workers` and `app._worker_registry` is `None` or empty
- **THEN** `resolve_build_artifacts()` SHALL produce empty worker script maps without importing `webcompy.worker`

### Requirement: Server and SSG SHALL serve and materialize generated worker scripts under /_webcompy-worker/

Generated worker scripts SHALL be served at `/_webcompy-worker/{filename}` (and `{base_url_prefix}/_webcompy-worker/{filename}` when non-root) with `text/x-python; charset=utf-8`, `Cache-Control: no-cache` in dev, and `public, max-age=31536000, immutable` in prod. `materialize_build_assets()` SHALL write `{out_dir}/_webcompy-worker/{filename}` only when scripts exist, making them automatically eligible for PWA precaching.

#### Scenario: Serving generated worker scripts in dev and prod modes with non-root base_url

- **WHEN** `create_asgi_app()` serves an app with generated worker scripts and `base_url="/app/"`
- **THEN** `GET /app/_webcompy-worker/{filename}` and `GET /_webcompy-worker/{filename}` SHALL return `200 OK` with `Content-Type: text/x-python; charset=utf-8`
- **AND** `Cache-Control` SHALL be `no-cache` in dev mode and `public, max-age=31536000, immutable` in prod mode

#### Scenario: SSG materializes worker scripts cleanly without creating empty directories

- **WHEN** `generate_static_site()` runs for an app with generated worker scripts
- **THEN** `{dist_dir}/_webcompy-worker/{filename}` SHALL be written and eligible for PWA `sw.js` precaching when PWA is enabled
- **WHEN** `generate_static_site()` runs for an app without generated worker scripts
- **THEN** `{dist_dir}/_webcompy-worker` SHALL NOT be created

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

When generated worker scripts exist, `generate_html()` SHALL emit `<meta name="webcompy-workers" content="...">` containing a JSON object mapping each generated `worker.name` to `{base_url}_webcompy-worker/{filename}`. When no generated worker scripts exist, the meta element SHALL be omitted so HTML output for non-worker applications remains unchanged.

#### Scenario: Worker metadata injected with base_url prefixing

- **WHEN** `generate_html()` renders a page for an app with generated worker `"math"` mapped to `"math-1234abcd.py"` and `base_url="/sub/"`
- **THEN** `<head>` SHALL contain `<meta name="webcompy-workers">` whose decoded `content` JSON equals `{"math": "/sub/_webcompy-worker/math-1234abcd.py"}`

#### Scenario: Non-worker apps omit worker metadata element

- **WHEN** `generate_html()` renders a page with no generated worker scripts
- **THEN** `<meta name="webcompy-workers">` SHALL NOT appear in the generated HTML
