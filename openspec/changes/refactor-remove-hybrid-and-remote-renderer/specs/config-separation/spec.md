# Delta Specification: config-separation

## REMOVED Requirements

### Requirement: WebComPyBuildConfig shall contain all build-time settings
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: WebComPyBuildConfig shall contain build-time settings

`WebComPyBuildConfig` in `webcompy_cli.config` (legacy shim `webcompy.cli.config`) SHALL hold build, wheel, `prebuild_dir`, `prerender`, `allow_secret_like_files: tuple[str, ...] = ()` (coercing sequences and rejecting bare `str` with `WebComPyException`), `dependencies`, `workers`, and `server` settings, deriving `app` and `app_package_path = Path(app_module.__file__).parent` in `__post_init__`.

#### Scenario: Creating a minimal WebComPyBuildConfig

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where `app_module` is the `my_app.app` module object
- **AND** `app_module.__file__` is `/path/to/my_app/app.py`
- **THEN** `config.app_package_path` SHALL be `/path/to/my_app/` (computed from `Path(app_module.__file__).parent`)
- **AND** `config.app` SHALL be the `WebComPyApp` instance from `getattr(app_module, "app")` (default `app_var`)
- **AND** default values SHALL be `dependencies=None`, `dependencies_from=None`, `workers=None`, `resources=None`, `resource_exclude=None`, `version=None`, `serve_all_deps=True`, `wasm_serving=None`, `runtime_serving=None`, `standalone=False`, `wheel_mode="bundled"`, `allow_secret_like_files=()`, `dist="dist"`, `static_files_dir="static"`, `prebuild_dir=".webcompy-build"`, `prerender="none"`, `lockfile_sync_config=None`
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

#### Scenario: Configuring allow_secret_like_files normalizes sequences and rejects bare strings

- **WHEN** `WebComPyBuildConfig(my_app_module, allow_secret_like_files=["fixtures/mock_credentials.json"])` is constructed
- **THEN** `config.allow_secret_like_files` SHALL be `("fixtures/mock_credentials.json",)` and `WebComPyAppConfig` SHALL expose no `allow_secret_like_files` field
- **WHEN** `WebComPyBuildConfig(my_app_module, allow_secret_like_files=".env.example")` (a bare `str`) is constructed
- **THEN** `WebComPyException` SHALL be raised immediately
