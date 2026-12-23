# Delta for architecture-invariants

## REMOVED Requirements

### Requirement: Project structure discoverable by convention [INV-ARCH-006]
**Reason**: Referenced a non-existent explicit `--app` flag and separate server config file discovery not present in `v0.0.20`.
**Migration**: Replaced by `Configuration discovered from webcompy_config or --config [INV-ARCH-006]`.

## ADDED Requirements

### Requirement: Configuration discovered from webcompy_config or --config [INV-ARCH-006]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-cli/src/webcompy_cli/_utils.py` (`discover_config`), `packages/webcompy-cli/src/webcompy_cli/_argparser.py` (`--config`)

The CLI SHALL discover the application and server configuration from the conventional `webcompy_config` module or an explicit `--config` module path exposing a `config` `WebComPyBuildConfig` instance. Server and generation settings SHALL reside on that configuration object without separate server-file discovery or an app-import flag.

#### Scenario: [Contract] CLI discovers default configuration module

- **WHEN** a developer runs a CLI command without `--config` and `webcompy_config` is importable with a `config` `WebComPyBuildConfig` attribute
- **THEN** the CLI SHALL import `webcompy_config` and read application, build, and server settings from `config`

#### Scenario: [Contract] Explicit --config overrides default discovery

- **WHEN** a developer runs a CLI command with `--config my_pkg.webcompy_config`
- **THEN** the CLI SHALL import that module and resolve `config.app` and `config.server` without consulting a separate server config file
