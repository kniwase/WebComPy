# Spec Delta

## MODIFIED Requirements

### Requirement: BuildArtifacts SHALL carry generated worker scripts across dev, prod, SSG, and prebuild

`BuildArtifacts` SHALL carry `runtime_mode`, `mpy_wheel_filename`, `app_worker_script`, `worker_script_files` (filename to UTF-8 script bytes, including `app_worker_script` when `runtime_mode == "micropython-worker"`), and `worker_script_map` (user-registered worker name to filename) resolved once inside `resolve_build_artifacts()`. `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()` SHALL consume these fields consistently so dev SSR, prod SSR, SSG, and prebuilt apps share identical HTML bootstrapping, MicroPython main-thread archives, and worker script outputs across both runtime modes.

#### Scenario: Shared artifact consumption produces identical worker outputs across serving modes
- **WHEN** an app registering an `entrypoint` worker runs under `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()`
- **THEN** all modes SHALL obtain the identical generated bootstrap filename and script payload from `BuildArtifacts` without recomputing codegen downstream

#### Scenario: Shared artifact consumption produces identical hybrid runtime outputs across serving modes
- **WHEN** an app runs under `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()` in `runtime_mode="micropython-worker"` (with or without registered `entrypoint` workers)
- **THEN** all modes SHALL obtain identical `mpy_wheel_filename`, `app_worker_script`, and generated compute-worker bootstrap filenames and payloads from `BuildArtifacts` without recomputing codegen downstream
