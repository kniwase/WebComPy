## MODIFIED Requirements

### Requirement: WebComPyBuildConfig shall contain all build-time settings

`WebComPyBuildConfig` in `webcompy_cli.config` (legacy shim `webcompy.cli.config`) SHALL hold build, wheel, `prebuild_dir`, `prerender`, `runtime_mode` (`"pyodide"|"micropython-worker"`), `allow_secret_like_files: tuple[str, ...] = ()` (coercing sequences and rejecting bare `str` with `WebComPyException`), `dependencies`, `workers`, and `server` settings, deriving `app` and `app_package_path = Path(app_module.__file__).parent` in `__post_init__`.

#### Scenario: Creating a minimal WebComPyBuildConfig

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where `app_module` is the `my_app.app` module object
- **AND** `app_module.__file__` is `/path/to/my_app/app.py`
- **THEN** `config.app_package_path` SHALL be `/path/to/my_app/` (computed from `Path(app_module.__file__).parent`)
- **AND** `config.app` SHALL be the `WebComPyApp` instance from `getattr(app_module, "app")` (default `app_var`)
- **AND** default values SHALL be `dependencies=None`, `dependencies_from=None`, `workers=None`, `resources=None`, `resource_exclude=None`, `version=None`, `serve_all_deps=True`, `wasm_serving=None`, `runtime_serving=None`, `standalone=False`, `wheel_mode="bundled"`, `runtime_mode="pyodide"`, `allow_secret_like_files=()`, `dist="dist"`, `static_files_dir="static"`, `prebuild_dir=".webcompy-build"`, `prerender="none"`, `lockfile_sync_config=None`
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

#### Scenario: Configuring allow_secret_like_files normalizes sequences and rejects bare strings

- **WHEN** `WebComPyBuildConfig(my_app_module, allow_secret_like_files=["fixtures/mock_credentials.json"])` is constructed
- **THEN** `config.allow_secret_like_files` SHALL be `("fixtures/mock_credentials.json",)` and `WebComPyAppConfig` SHALL expose no `allow_secret_like_files` field
- **WHEN** `WebComPyBuildConfig(my_app_module, allow_secret_like_files=".env.example")` (a bare `str`) is constructed
- **THEN** `WebComPyException` SHALL be raised immediately

### Requirement: WebComPyServerConfig shall contain ASGI server settings

`WebComPyServerConfig` SHALL be a lightweight dataclass with `port: int = 8080`, `dev: bool = False`, optional `mounts`, and `plugins: Sequence[ServerPlugin] | Callable[[], Sequence[ServerPlugin]] = ()`. It SHALL be importable from `webcompy_cli.config` (with legacy shim at `webcompy.cli.config`), SHALL remain absent from `webcompy.app`, and SHALL be a nested field of `WebComPyBuildConfig` via the `server` attribute.

#### Scenario: Creating a default WebComPyServerConfig

- **WHEN** a developer creates `WebComPyServerConfig()`
- **THEN** `port` SHALL be `8080`, `dev` SHALL be `False`, and `plugins` SHALL be `()`

#### Scenario: WebComPyServerConfig is not importable from webcompy.app

- **WHEN** a developer attempts `from webcompy.app import WebComPyServerConfig`
- **THEN** an `ImportError` SHALL be raised

#### Scenario: WebComPyServerConfig is importable from webcompy_cli.config

- **WHEN** a developer writes `from webcompy_cli.config import WebComPyServerConfig`
- **THEN** the import SHALL succeed

#### Scenario: Declaring server-only plugins on WebComPyServerConfig

- **WHEN** a developer configures `WebComPyServerConfig(plugins=lambda: [MyDataServerPlugin()])`
- **THEN** `WebComPyServerConfig` SHALL store the lazy `ServerPlugin` factory without adding server plugins to `WebComPyAppConfig.plugins` or browser wheels
