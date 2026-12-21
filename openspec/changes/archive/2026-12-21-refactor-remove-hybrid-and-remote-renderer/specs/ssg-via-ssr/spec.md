# Delta Specification: ssg-via-ssr

## REMOVED Requirements

### Requirement: BuildArtifacts SHALL carry generated worker scripts across dev, prod, SSG, and prebuild
**Reason**: Superseded to remove retired `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` fields along with hybrid `micropython-worker` artifact scenarios.
**Migration**: Carry only compute-worker script fields (`worker_script_files` and `worker_script_map`) on `BuildArtifacts`.

## ADDED Requirements

### Requirement: BuildArtifacts SHALL carry generated compute-worker scripts across dev, prod, SSG, and prebuild
`BuildArtifacts` SHALL carry `worker_script_files` (filename to UTF-8 script bytes) and `worker_script_map` (user-registered worker name to filename) resolved once inside `resolve_build_artifacts()`. `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()` SHALL consume these fields consistently so dev SSR, prod SSR, SSG, and prebuilt apps share identical compute-worker script outputs without `runtime_mode`, `mpy_wheel_filename`, or `app_worker_script`.

#### Scenario: Shared artifact consumption produces identical worker outputs across serving modes
- **WHEN** an app registering an `entrypoint` worker runs under `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()`
- **THEN** all modes SHALL obtain the identical generated bootstrap filename and script payload from `BuildArtifacts` without recomputing codegen downstream
