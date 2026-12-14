## ADDED Requirements

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies

`classify_dependencies()` and `classify_worker_dependencies()` SHALL reject server-only WebComPy workspace distributions (`webcompy-data-server`, `webcompy-server`, `webcompy-cli`, and `webcompy-testing`, normalized across `-` and `_`) if listed in `WebComPyBuildConfig.dependencies` or `WorkerBuildConfig.dependencies`, reporting an actionable error directing browser and worker code to `webcompy-data`.

#### Scenario: Rejecting webcompy-data-server from browser or worker dependency lists

- **WHEN** `WebComPyBuildConfig(dependencies=["webcompy-data-server"])` or `WorkerBuildConfig(dependencies=["webcompy_data_server"])` is evaluated during build or dev startup
- **THEN** dependency classification SHALL report a build error stating that `webcompy-data-server` is a server-only CPython package and instructing the developer to use `webcompy-data` in browser/worker dependencies instead
