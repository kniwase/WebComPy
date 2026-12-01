# Spec Delta

## MODIFIED Requirements

### Requirement: Shared setup logic shall be extracted into _resolve_build_artifacts()
Dependency resolution, lockfile handling, WASM/runtime asset management, and wheel building logic SHALL be consolidated in `resolve_build_artifacts()` (`webcompy_cli._build`). In live-build mode (`prebuilt_dir=None`), `create_asgi_app()` SHALL invoke `resolve_build_artifacts()` and manage `cdn_temp_dir_obj` lifecycle around route construction, while delegating downstream ASGI route construction to the shared assembler in `webcompy_server`. When `prebuilt_dir` is provided to `create_asgi_app()`, or when `create_prebuilt_asgi_app()` is used, `resolve_build_artifacts()` SHALL NOT be invoked; the server SHALL instead load `PrebuildManifest` directly. Both `prebuild_app()` and `generate_static_site()` SHALL share asset materialization, static-route export, HTML output writing, and PWA precache generation logic while keeping `generate_static_site()` reading `BuildArtifacts` from `create_asgi_app(mode="prod").artifacts`.

#### Scenario: Dev/prod server uses shared setup
- **WHEN** `create_asgi_app(app, build_config)` is called with `prebuilt_dir=None`
- **THEN** it SHALL call `resolve_build_artifacts()` to obtain build artifacts
- **AND** use those artifacts to assemble the ASGI app routes via `webcompy_server`

#### Scenario: Prebuilt server startup skips resolve_build_artifacts
- **WHEN** `create_asgi_app(app, build_config, prebuilt_dir=...)` or `create_prebuilt_asgi_app(app, ...)` is called
- **THEN** `resolve_build_artifacts()` SHALL NOT be called
- **AND** prebuilt manifest metadata and `public/` assets SHALL be used instead

#### Scenario: SSG uses shared setup
- **WHEN** `generate_static_site()` is called
- **THEN** it SHALL call `create_asgi_app()` to obtain a `_ServingApp` wrapper
- **AND** read `_ServingApp.artifacts` to access `BuildArtifacts`
- **AND** SHALL NOT call `resolve_build_artifacts()` directly
- **AND** SHALL NOT manage `cdn_temp_dir_obj` lifecycle (handled by `create_asgi_app()`)

#### Scenario: Build artifacts dataclass contains all resolved data
- **THEN** `BuildArtifacts` SHALL include `app_version`, `wheel_filename`, `extra_wheel_filenames`, `pyodide_package_names`, `wasm_local_urls`, `lockfile_url`, `runtime_serving`, `resource_version`, and mode-specific fields (in-memory file maps for dev/prod, dist directory for SSG)
