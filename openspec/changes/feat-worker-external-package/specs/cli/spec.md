# Spec Delta: cli

## ADDED Requirements

### Requirement: External worker packages shall be bundled into worker archives without polluting main bundles
`resolve_build_artifacts()` SHALL bundle each resolved `(worker_pkg_name, worker_package_dir)` into `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` even when the worker declares zero third-party dependencies. External worker sources SHALL stay excluded from main archives, `extra_wheel_filenames`, and main `<link rel="preload">` tags, preserving main zero-`micropip` startup across SSR, `generate`, `prebuild`, and PWA precache deferral.

#### Scenario: Bundling zero-dependency external worker package into worker archive
- **WHEN** `WebComPyBuildConfig` configures `workers={"calc": WorkerBuildConfig(package_path="../ext_calc")}` with empty third-party dependencies and empty main `dependencies`
- **THEN** `resolve_build_artifacts()` SHALL emit `worker_calc_deps-0+sha.{hash8}.zip` containing `ext_calc/` into `app_package_files` and `worker_dep_archives["calc"]`
- **THEN** main `app-*.zip` SHALL exclude `ext_calc/` and retain zero-`micropip` startup without `"packages"`

#### Scenario: External worker archive flows through prebuild and PWA precache deferral cleanly
- **WHEN** `prebuild_app()` or `generate_static_site()` builds an app using an external worker package alongside `worker_dep_archives`
- **THEN** `PrebuildManifest` (`schema_version = 1`), `--emit-python`, `<meta name="webcompy-worker-configs">`, and PWA `precache="auto"` gating SHALL handle the archive cleanly without schema changes

### Requirement: External worker entrypoints shall be statically validated via AST without importing the module
When `WorkerBuildConfig.package_path` is set, `resolve_worker_scripts()` SHALL validate that `worker.entrypoint` references the external top-level package and an existing source module under `worker_package_dir`, parse the file with `ast.parse()` without importing or executing it on CPython, verify static attribute export presence, and reject unguarded top-level `run_worker()` calls.

#### Scenario: Validating external entrypoint source without executing CPython imports
- **WHEN** an external worker entrypoint exports `worker = WebWorker(...)` and imports browser-only packages at top level
- **THEN** `resolve_worker_scripts()` SHALL verify syntax and attribute export via `ast.parse()` without importing the module during CLI build

#### Scenario: Rejecting missing attribute, syntax error, package mismatch, or unguarded run_worker call
- **WHEN** an external worker module fails to export the entrypoint attribute, contains invalid Python syntax, uses a mismatched package prefix, or calls `run_worker(...)` unguarded at module top level
- **THEN** `resolve_worker_scripts()` SHALL raise `WebComPyException` before emitting worker bootstrap scripts

### Requirement: Dev server file watching shall include external worker package directories
When `run_server()` runs with reload enabled (`dev=True` for importable apps), `uvicorn` `reload_dirs` SHALL include each resolved external worker package directory alongside `build_config.app_package_path` in deduplicated deterministic order so edits in external worker packages trigger live reload.

#### Scenario: Adding external worker package directories to uvicorn reload_dirs
- **WHEN** `run_server()` launches the dev reloader for an app configuring external worker `package_path` directories
- **THEN** `reload_dirs` passed to `uvicorn.run()` SHALL contain both `app_package_path` and each resolved external worker package directory without duplicates
