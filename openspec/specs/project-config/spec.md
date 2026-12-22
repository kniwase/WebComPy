# Project Configuration

## Purpose

Project configuration uses a single configuration file (`webcompy_config.py`) containing a `WebComPyBuildConfig` instance that holds all build-time and server settings. This consolidates the former two-file pattern (`webcompy_config.py` and `webcompy_server_config.py`) into one file, and replaces the `app_import_path` string with a direct module import pattern. The app entry point file is named `app.py` (formerly `bootstrap.py`).

In the refactored package structure, `webcompy_config.py` imports from `webcompy_cli.config` (the canonical import path) instead of `webcompy.cli.config`. Legacy import shims exist for backward compatibility during the transition period.

## Requirements

### Requirement: WebComPyBuildConfig shall configure prebuild output directory and prerender depth

`WebComPyBuildConfig` SHALL provide `prebuild_dir: str = ".webcompy-build"` and `prerender: Literal["none", "static", "all"] = "none"`. Relative `prebuild_dir` paths SHALL resolve relative to `app_package_path` (matching `dist` and `static_files_dir`), while absolute paths SHALL be used as-is. `WebComPyBuildConfig.__post_init__` SHALL validate that `prerender` is one of `"none"`, `"static"`, or `"all"`, raising `WebComPyException` otherwise.

#### Scenario: Default prebuild configuration values
- **WHEN** `WebComPyBuildConfig(app_module)` is created without `prebuild_dir` or `prerender`
- **THEN** `config.prebuild_dir` SHALL equal `".webcompy-build"` and `config.prerender` SHALL equal `"none"`

#### Scenario: Invalid prerender value raises at config construction
- **WHEN** `WebComPyBuildConfig(app_module, prerender="invalid")` is constructed
- **THEN** `WebComPyException` SHALL be raised naming valid options `"none"`, `"static"`, and `"all"`

### Requirement: Single main-thread runtime configuration
`WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) and CLI parsers SHALL support only the main-thread Pyodide runtime and SHALL NOT provide a `runtime_mode` field or `--runtime-mode` CLI flag.

#### Scenario: Legacy runtime_mode argument or CLI flag fails with standard errors
- **WHEN** a project passes an unexpected `runtime_mode` keyword argument to `WebComPyBuildConfig` or passes `--runtime-mode` on the CLI
- **THEN** Python dataclass construction raises `TypeError` for the unexpected keyword argument and CLI parsing fails with an `argparse` unrecognized-argument error

### Requirement: Single-file build option and mutual-exclusion validation
`WebComPyBuildConfig` (`_build_config.py`) and `webcompy_config.py` SHALL accept `single_file: bool = False` (for `webcompy generate` with routerless apps or `hash` routing), always rejecting `single_file=True` with `standalone=True`, local `wasm_serving` or `runtime_serving`, `pwa.enabled=True`, or a configured `"history"` router. `webcompy start` and `webcompy prebuild` SHALL warn and ignore `single_file=True`.

#### Scenario: Incompatible option with single_file is rejected
- **WHEN** a project sets `single_file=True` together with `standalone=True`, `wasm_serving="local"`, `runtime_serving="local"`, `pwa.enabled=True`, or a `"history"` router (`self.app.router is not None and self.app.router_mode == "history"`)
- **THEN** configuration validation fails with an actionable error identifying the incompatible option

#### Scenario: Routerless single-page app builds with single_file
- **WHEN** a project defines `WebComPyApp(root_component=Demo)` with `router=None` and `single_file=True`
- **THEN** configuration validation succeeds even though `WebComPyApp.router_mode` defaults to `"history"` when `router is None`

#### Scenario: Non-SSG commands warn and ignore single_file
- **WHEN** `webcompy start` or `webcompy prebuild` loads a valid `WebComPyBuildConfig(single_file=True)`
- **THEN** the CLI logs a warning noting that `single_file` applies only to `webcompy generate` and continues in standard serving or prebuild mode
