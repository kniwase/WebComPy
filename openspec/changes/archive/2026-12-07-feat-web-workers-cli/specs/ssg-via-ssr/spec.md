# Spec Delta

## ADDED Requirements

### Requirement: BuildArtifacts SHALL carry generated worker scripts across dev, prod, SSG, and prebuild

`BuildArtifacts` SHALL carry `worker_script_files` (filename to UTF-8 script bytes) and `worker_script_map` (worker name to filename) resolved once inside `resolve_build_artifacts()`. `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()` SHALL consume these fields consistently so dev SSR, prod SSR, SSG, and prebuilt apps share identical worker script outputs.

#### Scenario: Shared artifact consumption produces identical worker outputs across serving modes

- **WHEN** an app registering an `entrypoint` worker runs under `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()`
- **THEN** all modes SHALL obtain the identical generated bootstrap filename and script payload from `BuildArtifacts` without recomputing codegen downstream
