# Spec Delta

## MODIFIED Requirements

### Requirement: WebComPyBuildConfig shall contain all build-time settings
`WebComPyBuildConfig` SHALL be a dataclass containing all settings needed for SSR/SSG/prebuild compilation, wheel packaging, and dependency resolution. It SHALL accept the app's Python module object (`app_module`) as its first required positional argument and `app_var: str = "app"` as an optional keyword argument for the instance variable name. In `__post_init__`, it SHALL compute `app = getattr(app_module, app_var)` and `app_package_path = Path(app_module.__file__).parent`. It SHALL be importable from `webcompy_cli.config` (with legacy shim at `webcompy.cli.config`). `WebComPyBuildConfig` SHALL include fields from the former `AppConfig` (server-only fields), `GenerateConfig`, and `ServerConfig` (as a nested `server` field), as well as `prebuild_dir` and `prerender`.

#### Scenario: Creating a minimal WebComPyBuildConfig
- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where `app_module` is the `my_app.app` module object
- **AND** `app_module.__file__` is `/path/to/my_app/app.py`
- **THEN** `config.app_package_path` SHALL be `/path/to/my_app/` (computed from `Path(app_module.__file__).parent`)
- **AND** `config.app` SHALL be the `WebComPyApp` instance from `getattr(app_module, "app")` (default `app_var`)
- **AND** default values SHALL be `dependencies=None`, `dependencies_from=None`, `resources=None`, `resource_exclude=None`, `version=None`, `serve_all_deps=True`, `wasm_serving=None`, `runtime_serving=None`, `standalone=False`, `wheel_mode="bundled"`, `dist="dist"`, `static_files_dir="static"`, `prebuild_dir=".webcompy-build"`, `prerender="none"`, `lockfile_sync_config=None`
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

### Requirement: Config separation is structurally enforced by separate packages

The separation between browser and server/build configuration SHALL be structurally enforced by the three-package topology. `WebComPyAppConfig` SHALL live in `webcompy.app` (core package, included in browser wheels). `PrebuildManifest`, `StaticRoute`, and `create_prebuilt_asgi_app()` SHALL live in `webcompy_server` (lightweight server runtime with Starlette and zero dependency on `webcompy_cli`, `uvicorn`, `sse-starlette`, or `aiofiles`). `WebComPyBuildConfig` and `WebComPyServerConfig` SHALL live in `webcompy_cli.config` (CLI build toolchain, re-exporting `StaticRoute`, never included in browser wheels). This SHALL eliminate the need for `_BROWSER_ONLY_EXCLUDE` to keep server-only code out of browser wheels — physical package boundaries provide natural exclusion.

#### Scenario: Browser wheel contains only webcompy.app config
- **WHEN** a browser wheel is built
- **THEN** no files from `webcompy_cli` or `webcompy_server` SHALL be present
- **AND** `WebComPyAppConfig` SHALL be available from `webcompy.app`
- **AND** `WebComPyBuildConfig` and `WebComPyServerConfig` SHALL NOT be available in the browser environment

#### Scenario: Importing webcompy_server prebuilt runtime does not pull webcompy_cli
- **WHEN** a server or FaaS runtime imports `create_prebuilt_asgi_app` or `PrebuildManifest` from `webcompy_server`
- **THEN** `webcompy_cli` SHALL NOT be imported into `sys.modules`

#### Scenario: Legacy shim supports old import path during transition
- **WHEN** a developer writes `from webcompy.cli.config import WebComPyBuildConfig`
- **THEN** the import SHALL succeed via the legacy shim
- **AND** the object SHALL be the same as `webcompy_cli.config.WebComPyBuildConfig`
