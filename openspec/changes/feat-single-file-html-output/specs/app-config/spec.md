# Delta Specification: app-config

## ADDED Requirements

### Requirement: Single-file CLI flag overrides WebComPyBuildConfig
`webcompy generate` SHALL support `--single-file` to override `WebComPyBuildConfig.single_file` to `True` for the build session.

#### Scenario: Overriding with --single-file
- **WHEN** a developer runs `python -m webcompy generate --single-file`
- **THEN** `WebComPyBuildConfig.single_file` SHALL be `True` for the session
