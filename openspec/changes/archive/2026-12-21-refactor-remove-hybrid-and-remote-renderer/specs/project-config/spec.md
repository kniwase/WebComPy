# Delta Specification: project-config

## REMOVED Requirements

### Requirement: WebComPyBuildConfig in webcompy_config.py shall support opt-in hybrid runtime_mode selection
**Reason**: The experimental `runtime_mode="micropython-worker"` topology and `--runtime-mode` CLI override are retired.
**Migration**: Remove `runtime_mode` from `WebComPyBuildConfig(...)` in `webcompy_config.py` and stop passing `--runtime-mode` on the CLI.

## ADDED Requirements

### Requirement: Single main-thread runtime configuration
`WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) and CLI parsers SHALL remove `runtime_mode` and `--runtime-mode` completely without compatibility shims, supporting only the default main-thread Pyodide runtime.

#### Scenario: Legacy runtime_mode argument or CLI flag fails with standard errors
- **WHEN** a project passes `runtime_mode="micropython-worker"` to `WebComPyBuildConfig` or passes `--runtime-mode` on the CLI
- **THEN** Python dataclass construction raises `TypeError` for the unexpected keyword argument and CLI parsing fails with an `argparse` unrecognized-argument error
