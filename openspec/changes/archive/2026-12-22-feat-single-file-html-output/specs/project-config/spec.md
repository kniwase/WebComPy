# Delta Specification: project-config

## ADDED Requirements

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
