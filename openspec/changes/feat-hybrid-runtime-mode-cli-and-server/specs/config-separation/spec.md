# Spec Delta

## MODIFIED Requirements

### Requirement: WebComPyBuildConfig shall contain all build-time settings
`WebComPyBuildConfig` SHALL be a dataclass containing all settings needed for SSR/SSG/prebuild compilation, wheel packaging, client runtime topology selection (`runtime_mode`), and dependency resolution. It SHALL accept `app_module` (`app_var: str = "app"`), compute `app` and `app_package_path = Path(app_module.__file__).parent` in `__post_init__`, live in `webcompy_cli.config` (with legacy shim `webcompy.cli.config`), and consolidate server (`server`), generation, `prebuild_dir`, `prerender`, `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"`, `dependencies`, and optional `workers: dict[str, WorkerBuildConfig] | None = None`.

#### Scenario: Creating a minimal WebComPyBuildConfig
- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where `app_module` is the `my_app.app` module object
- **AND** `app_module.__file__` is `/path/to/my_app/app.py`
- **THEN** `config.app_package_path` SHALL be `/path/to/my_app/` (computed from `Path(app_module.__file__).parent`)
- **AND** `config.app` SHALL be the `WebComPyApp` instance from `getattr(app_module, "app")` (default `app_var`)
- **AND** default values SHALL be `dependencies=None`, `dependencies_from=None`, `workers=None`, `resources=None`, `resource_exclude=None`, `version=None`, `serve_all_deps=True`, `wasm_serving=None`, `runtime_serving=None`, `standalone=False`, `wheel_mode="bundled"`, `runtime_mode="pyodide"`, `dist="dist"`, `static_files_dir="static"`, `prebuild_dir=".webcompy-build"`, `prerender="none"`, `lockfile_sync_config=None`
- **AND** `server` SHALL default to `WebComPyServerConfig()`

#### Scenario: Creating a WebComPyBuildConfig with custom app_var
- **WHEN** a developer creates `WebComPyBuildConfig(app_module, app_var="my_app_instance")`
- **THEN** `config.app` SHALL be `getattr(app_module, "my_app_instance")`

#### Scenario: app_package_path derivation from app_module.__file__
- **WHEN** `import my_app.app as app_module` and `app_module.__file__` is `/home/project/my_app/app.py`
- **THEN** `config.app_package_path` SHALL be `/home/project/my_app/`
- **AND** `config.app_package_path.name` SHALL be `"my_app"`

#### Scenario: Creating a WebComPyBuildConfig with nested server config
- **WHEN** a developer creates `WebComPyBuildConfig(app_module, server=WebComPyServerConfig(port=3000, dev=True))`
- **THEN** `server.port` SHALL be `3000`
- **AND** `server.dev` SHALL be `True`

#### Scenario: Configuring per-worker build configs via WebComPyBuildConfig.workers
- **WHEN** `WebComPyBuildConfig(my_app_module, workers={"chart": WorkerBuildConfig(dependencies=["numpy"])})` is constructed
- **THEN** `config.workers` SHALL retain the `"chart"` `WorkerBuildConfig` mapping without storing worker dependencies in `WebComPyAppConfig` or `config.dependencies`

#### Scenario: runtime_mode remains confined to WebComPyBuildConfig and absent from WebComPyAppConfig
- **WHEN** `WebComPyBuildConfig(my_app_module, runtime_mode="micropython-worker")` is constructed
- **THEN** `config.runtime_mode` SHALL be `"micropython-worker"` while `WebComPyAppConfig` exposes no `runtime_mode` field
