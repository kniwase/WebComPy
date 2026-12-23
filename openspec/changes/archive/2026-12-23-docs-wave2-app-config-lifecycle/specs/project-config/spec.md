# Spec Delta

## ADDED Requirements

### Requirement: WebComPyBuildConfig shall configure prebuild output directory and prerender depth [REQ-PROJCFG-001]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL provide `prebuild_dir: str = ".webcompy-build"` and `prerender: Literal["none", "static", "all"] = "none"`. A relative `prebuild_dir` SHALL resolve against `app_package_path`; an absolute path SHALL be used as-is. Construction SHALL raise `WebComPyException` for a `prerender` outside those values or a blank `prebuild_dir`.

#### Scenario: [API] Default prebuild configuration values

- **WHEN** `WebComPyBuildConfig(app_module)` is created without `prebuild_dir` or `prerender`
- **THEN** `config.prebuild_dir` SHALL equal `".webcompy-build"` and `config.prerender` SHALL equal `"none"`

#### Scenario: [API] Invalid prerender value raises at construction

- **WHEN** `WebComPyBuildConfig(app_module, prerender="invalid")` is constructed
- **THEN** `WebComPyException` SHALL be raised naming the valid values `"none"`, `"static"`, and `"all"`

#### Scenario: [API] Blank prebuild_dir raises at construction

- **WHEN** `WebComPyBuildConfig(app_module, prebuild_dir=" ")` is constructed
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Single main-thread runtime configuration [REQ-PROJCFG-002]

- **Boundary**: `api`

`WebComPyBuildConfig` and the CLI parsers SHALL support only the main-thread Pyodide runtime. They SHALL NOT provide a `runtime_mode` field, a `runtime_mode` keyword argument, or a `--runtime-mode` CLI flag.

#### Scenario: [API] Unsupported runtime_mode argument or flag fails

- **WHEN** a project passes a `runtime_mode` keyword argument to `WebComPyBuildConfig` or passes `--runtime-mode` on the CLI
- **THEN** construction SHALL raise `TypeError` for the unexpected keyword argument and CLI parsing SHALL fail with an unrecognized-argument error

### Requirement: Single-file build option and mutual-exclusion validation [REQ-PROJCFG-003]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL accept `single_file: bool = False`; a non-boolean value SHALL be rejected. `single_file=True` SHALL be rejected with `standalone=True`, local `wasm_serving` or `runtime_serving`, `pwa.enabled=True`, or a configured router whose mode is not `hash`. `webcompy start` and `webcompy prebuild` SHALL warn and ignore `single_file=True`.

#### Scenario: [API] Incompatible option with single_file is rejected

- **WHEN** a project sets `single_file=True` together with `standalone=True`, `wasm_serving="local"`, `runtime_serving="local"`, `pwa.enabled=True`, or a `"history"` router
- **THEN** construction SHALL raise `WebComPyException` naming the incompatible option

#### Scenario: [API] Routerless app builds with single_file

- **WHEN** a project defines `WebComPyApp(root_component=Demo)` with `router=None` and `single_file=True` in `WebComPyBuildConfig(app_module)`
- **THEN** construction SHALL succeed even though `app.router_mode` defaults to `"history"` when `router` is `None`

#### Scenario: [API] Non-generate commands warn and ignore single_file

- **WHEN** `webcompy start` or `webcompy prebuild` loads `WebComPyBuildConfig(app_module, single_file=True)`
- **THEN** the CLI SHALL log a warning stating that `single_file` applies only to `webcompy generate` and SHALL continue serving or prebuilding without single-file output

### Requirement: Build configuration shall be discovered via --config or the default webcompy_config module [REQ-PROJCFG-004]

- **Boundary**: `api`

Configuration discovery SHALL import the module named by `--config` when that flag is given and SHALL otherwise import the default `webcompy_config` module. The module SHALL expose a `config` attribute holding a `WebComPyBuildConfig` instance. A missing module, a missing `config`, or a `config` of another type SHALL raise `WebComPyCliException`.

#### Scenario: [API] Discovery via explicit --config module path

- **WHEN** a developer runs a CLI command with `--config my_app.webcompy_config`
- **THEN** that module SHALL be imported and its `config` attribute SHALL be returned as the build configuration

#### Scenario: [API] Discovery via the default webcompy_config module

- **WHEN** a developer runs a CLI command without `--config` and the `webcompy_config` module is importable
- **THEN** the `webcompy_config` module SHALL be imported and its `config` attribute SHALL be returned as the build configuration

#### Scenario: [API] Missing or invalid configuration raises

- **WHEN** no config module can be imported, or the imported module has no `config`, or `config` is not a `WebComPyBuildConfig` instance
- **THEN** `WebComPyCliException` SHALL be raised in each case

### Requirement: WebComPyBuildConfig shall derive app and app_package_path from app_module [REQ-PROJCFG-005]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL take a required `app_module` argument and SHALL derive `app_package_path` as the parent directory of the `app_module` file. It SHALL derive `app` from the `app_var` attribute of `app_module`, where `app_var` defaults to `"app"`.

#### Scenario: [API] Default app-module wiring

- **WHEN** `WebComPyBuildConfig(app_module)` is constructed where the `app_module` file lies in the app package directory and the module defines `app`
- **THEN** `config.app_package_path` SHALL equal that directory and `config.app` SHALL be the `app` attribute of `app_module`

#### Scenario: [API] Custom app_var selects the app attribute

- **WHEN** `WebComPyBuildConfig(app_module, app_var="my_app_instance")` is constructed and `app_module` defines `my_app_instance`
- **THEN** `config.app` SHALL be the `my_app_instance` attribute of `app_module`

## REMOVED Requirements

### Requirement: WebComPyBuildConfig shall configure prebuild output directory and prerender depth
**Reason**: Refreshed in place with an ID and `api` boundary; the construction-time validation wording and path resolution are stated without implementation details.
**Migration**: See the ADDED requirement with the same title (`REQ-PROJCFG-001`).

### Requirement: Single main-thread runtime configuration
**Reason**: Refreshed in place with an ID and `api` boundary; source-file paths were removed from the body.
**Migration**: See the ADDED requirement with the same title (`REQ-PROJCFG-002`).

### Requirement: Single-file build option and mutual-exclusion validation
**Reason**: Refreshed in place with an ID and `api` boundary; private symbols and source-file references were removed from the body and scenarios.
**Migration**: See the ADDED requirement with the same title (`REQ-PROJCFG-003`).
