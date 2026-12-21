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
`WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) and CLI parsers SHALL remove `runtime_mode` and `--runtime-mode` completely without compatibility shims, supporting only the default main-thread Pyodide runtime.

#### Scenario: Legacy runtime_mode argument or CLI flag fails with standard errors
- **WHEN** a project passes `runtime_mode="micropython-worker"` to `WebComPyBuildConfig` or passes `--runtime-mode` on the CLI
- **THEN** Python dataclass construction raises `TypeError` for the unexpected keyword argument and CLI parsing fails with an `argparse` unrecognized-argument error
