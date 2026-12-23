# Delta for cli-testing

## MODIFIED Requirements

### Requirement: The init command shall scaffold a new project verification [TEST-CLI-003]

- **Traces**: `REQ-CLI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `webcompy init` exits `0` and creates `app/app.py`, `app/static/`, `app/__init__.py`, and `webcompy_config.py` containing `from webcompy_cli.config import WebComPyBuildConfig` and `config = WebComPyBuildConfig(app, ...)`; `bootstrap.py` SHALL NOT exist.

#### Scenario: Traced requirement 003 holds

- **WHEN** `webcompy init` runs in an empty temporary directory
- **THEN** exit code SHALL be `0` and every listed path and content assertion SHALL hold exactly

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode verification [TEST-CLI-019]

- **Traces**: `REQ-CLI-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--wheel-mode split` sets session `wheel_mode` to `"split"` across `start`, `generate`, and `prebuild`, and `--wheel-mode bundled` sets it to `"bundled"`.

#### Scenario: Traced requirement 019 holds

- **WHEN** `start`, `generate`, and `prebuild` arguments are parsed with `--wheel-mode split` and `--wheel-mode bundled` against opposite configured values
- **THEN** session `wheel_mode` SHALL equal the flag value in all cases

### Requirement: The CLI shall accept --runtime-serving value flag verification [TEST-CLI-020]

- **Traces**: `REQ-CLI-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--runtime-serving local` sets session `runtime_serving` to `"local"` for `start`, `generate`, `prebuild`, and `inspect serve` argument parsing.

#### Scenario: Traced requirement 020 holds

- **WHEN** `start`, `generate`, `prebuild`, and `inspect serve` are parsed with `--runtime-serving local`
- **THEN** session `runtime_serving` SHALL equal `"local"` in all cases

### Requirement: CLI flags shall override supported build config values verification [TEST-CLI-049]

- **Traces**: `REQ-CLI-049`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each flag in the decision table, when present on its listed command, sets the session field to the flag value and leaves unflagged fields at configured values; `--no-serve-all-deps` sets `serve_all_deps` `False`, `--standalone` sets `True` on non-single-file runs, `--single-file` sets `single_file` `True`, and `--standalone --single-file` raises `WebComPyException`.

#### Scenario: Traced requirement 049 holds

- **WHEN** each subcommand is parsed with its table flags against opposite configured values
- **THEN** session fields SHALL equal the flag values exactly and no other session field SHALL change
