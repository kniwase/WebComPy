# Delta Specification: inspect-cli

## REMOVED Requirements

### Requirement: The inspect serve command shall launch a WebComPy app server as a subprocess on an auto-detected port
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: The inspect serve command shall launch a WebComPy app server subprocess on an auto-detected port
The `webcompy inspect serve` command SHALL start a WebComPy application server by launching `webcompy start` as a background subprocess. When `--port 0` is specified (the default), `serve` SHALL find a free port before starting the subprocess and pass it to `webcompy start --port N`. The PID file SHALL use this pre-detected port. The command SHALL output JSON containing the `port`, `url`, and `pid` of the server process. The `--config` flag SHALL accept an import path to a `WebComPyBuildConfig` instance, following the same discovery rules as `webcompy start` (i.e., `discover_config()`). The `--dev` flag SHALL enable hot-reload mode. The `--runtime-serving` flag SHALL accept `"cdn"` or `"local"` and override `WebComPyBuildConfig.runtime_serving`.

#### Scenario: Starting a server with auto-detected port
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config`
- **THEN** the server SHALL start on an OS-assigned free port
- **AND** JSON output SHALL include `{"port": N, "url": "http://localhost:N/", "pid": P}`

#### Scenario: Starting a server with a specific port
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --port 8080`
- **THEN** the server SHALL start on port 8080
- **AND** JSON output SHALL include `{"port": 8080, "url": "http://localhost:8080/", "pid": P}`

#### Scenario: Starting a server in dev mode
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --dev`
- **THEN** the server SHALL start with hot-reload enabled
- **AND** `WebComPyServerConfig.dev` SHALL be `True`

#### Scenario: Starting a server with runtime-serving override
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

#### Scenario: Starting a server using default config discovery
- **WHEN** a developer runs `webcompy inspect serve` without `--config`
- **AND** `webcompy_config.py` exists at the project root
- **THEN** the CLI SHALL discover the config using the same rules as `webcompy start`
