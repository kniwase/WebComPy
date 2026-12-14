# Config Separation

## Purpose

WebComPy configuration is cleanly separated into browser-relevant settings (`WebComPyAppConfig` in `webcompy.app`) and server-only build settings (`WebComPyBuildConfig`/`WebComPyServerConfig` in `webcompy_cli.config`). This enables library usage of WebComPy in PyScript without importing any server-only modules. In the refactored package structure, the separation is structurally enforced by physically separate packages — `webcompy` (core) vs `webcompy_cli` (CLI tools and build config). The `_BROWSER_ONLY_EXCLUDE` mechanism is no longer necessary because the packages are physically separate and browser wheels naturally contain only the `webcompy` core package.

## Requirements

### Requirement: WebComPyAppConfig shall contain only browser-relevant settings
`WebComPyAppConfig` SHALL be a lightweight dataclass containing only settings relevant to both browser and server environments: `base_url`, `selector`, `profile`, `hydrate`, `scripts`, and `plugins`. It SHALL be importable from `webcompy.app` without importing any server-only modules. `WebComPyAppConfig` SHALL NOT contain any fields related to build configuration, dependency management, or wheel packaging. The separation is now structurally enforced — `webcompy.app` lives in the `webcompy` core package, while `webcompy_cli.config` is a separate package.

#### Scenario: Creating a minimal WebComPyAppConfig
- **WHEN** a developer creates `WebComPyAppConfig()`
- **THEN** default values SHALL be `base_url="/"`, `selector="#webcompy-app"`, `profile=False`, `hydrate=True`, `scripts=[]`, `plugins=[]`

#### Scenario: Creating a WebComPyAppConfig with custom selector
- **WHEN** a developer creates `WebComPyAppConfig(selector="#my-widget")`
- **THEN** `selector` SHALL be `"#my-widget"`

#### Scenario: WebComPyAppConfig is importable in browser environment
- **WHEN** a developer writes `from webcompy.app import WebComPyAppConfig` in PyScript
- **THEN** the import SHALL succeed without importing any CLI or server modules
- **AND** `sys.modules` SHALL NOT contain `webcompy_cli` or `webcompy_server`

#### Scenario: WebComPyAppConfig base_url normalization
- **WHEN** a developer creates `WebComPyAppConfig(base_url="myapp")`
- **THEN** `base_url` SHALL be normalized to `"/myapp/"`
- **WHEN** a developer creates `WebComPyAppConfig(base_url="/myapp")`
- **THEN** `base_url` SHALL be normalized to `"/myapp/"`
- **WHEN** a developer creates `WebComPyAppConfig(base_url="")`
- **THEN** `base_url` SHALL be normalized to `"/"`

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

### Requirement: WebComPyApp.run shall use selector from config
`WebComPyApp.run()` SHALL mount the app using `self.config.selector` (defaulting to `"#webcompy-app"`) instead of accepting a `selector` parameter. The `selector` parameter SHALL be removed from `run()`.

#### Scenario: Running app with default selector
- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the app SHALL mount at the `#webcompy-app` element

#### Scenario: Running app with custom selector
- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the app SHALL mount at the `#my-widget` element

### Requirement: WebComPyApp.__init__ shall not accept profile or hydrate parameters
`WebComPyApp.__init__` SHALL NOT accept `profile` or `hydrate` keyword arguments. These settings SHALL only be set via `WebComPyAppConfig`.

#### Scenario: Creating app with profile via config
- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(profile=True))`
- **THEN** the app SHALL have profiling enabled

#### Scenario: Creating app with hydrate via config
- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(hydrate=False))`
- **THEN** the app SHALL have hydration disabled

#### Scenario: Passing profile or hydrate to __init__ raises TypeError
- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(), profile=True)`
- **THEN** a `TypeError` SHALL be raised

### Requirement: SSR/SSG generated HTML shall use selector from config
The SSR and SSG HTML generators SHALL use `app.config.selector` to determine the mount div ID. The generated `<div>` element SHALL use the ID from the selector (without the `#` prefix).

#### Scenario: Generating HTML with default selector
- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the generated HTML SHALL contain `<div id="webcompy-app">`

#### Scenario: Generating HTML with custom selector
- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`

### Requirement: Library usage shall not require server-only imports
When using WebComPy as a library in PyScript (importing via CDN or direct wheel), a developer SHALL only need to import from `webcompy.app`. No import from `webcompy_cli.config` or `webcompy_server` SHALL be required for library usage. The structural separation between `webcompy` (core) and `webcompy_cli` (CLI) packages makes this enforcement natural — `webcompy_cli` is simply not present in the browser wheel.

#### Scenario: Library usage with minimal imports
- **WHEN** a developer writes in PyScript:
  ```python
  from webcompy.app import WebComPyApp, WebComPyAppConfig
  from my_component import MyComponent

  app = WebComPyApp(root_component=MyComponent, config=WebComPyAppConfig())
  app.run()
  ```
- **THEN** no server-only modules SHALL be imported
- **AND** the app SHALL mount and render correctly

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

### Requirement: WorkerBuildConfig shall configure per-worker dependencies and external packages in webcompy_cli.config
`webcompy_cli.config` SHALL export `WorkerBuildConfig` with `dependencies: list[str] | None = None`, `dependencies_from: str | None = None`, and `package_path: str | Path | None = None`, keeping it absent from `webcompy.app`. Specifying both `dependencies` and `dependencies_from`, unknown worker keys, invalid or overlapping `package_path` paths, package-name clashes (`webcompy` or app name), or native binaries inside `package_path` SHALL raise `WebComPyCliException`.

#### Scenario: Declaring explicit dependencies for a registered worker
- **WHEN** `WorkerBuildConfig(dependencies=["numpy", "matplotlib"])` is assigned in `WebComPyBuildConfig.workers` for a registered worker name
- **THEN** `WorkerBuildConfig` SHALL be importable from `webcompy_cli.config`
- **THEN** the worker's dependency list SHALL remain scoped strictly to that worker

#### Scenario: Declaring an optional dependency group for a worker
- **WHEN** `WorkerBuildConfig(dependencies_from="worker-chart")` is configured
- **THEN** the resolver SHALL read dependencies from `[project.optional-dependencies.worker-chart]` in `pyproject.toml`

#### Scenario: Rejecting mutually exclusive dependencies and dependencies_from
- **WHEN** both `dependencies` and `dependencies_from` are provided on the same `WorkerBuildConfig`
- **THEN** dependency resolution or build SHALL raise `WebComPyCliException` immediately

#### Scenario: Resolving external worker package layouts via package_path
- **WHEN** `WorkerBuildConfig(package_path=...)` points (directly or relative to `app_package_path`) to a package directory (`__init__.py`), a `src/<pkg>/` layout, or a flat `<pkg>/` layout with optional `pyproject.toml`
- **THEN** build and lock resolution SHALL discover `(package_name, package_dir)` cleanly without copying worker code into the main app

#### Scenario: Rejecting invalid, overlapping, clashing, or native package_path targets
- **WHEN** `package_path` does not exist, contains multiple ambiguous packages, overlaps `app_package_path` as parent/child/same dir, resolves to `"webcompy"` or `app_package_path.name`, or contains `.so`/`.pyd`/`.dylib` files
- **THEN** resolution SHALL fail fast with `WebComPyCliException` explaining the path or purity violation

#### Scenario: Rejecting unknown worker names in WebComPyBuildConfig.workers
- **WHEN** `WebComPyBuildConfig.workers` contains a key not present in `app._worker_registry`
- **THEN** build resolution (`resolve_build_artifacts()` / `lock_command()`) SHALL fail fast with `WebComPyCliException` naming the unknown worker