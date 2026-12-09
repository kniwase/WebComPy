# Spec Delta: dependency-resolver

## ADDED Requirements

### Requirement: External worker packages shall resolve dependencies from their own pyproject.toml
When `WorkerBuildConfig.package_path` is set, dependency resolution SHALL inspect the external package root's `pyproject.toml` unless `dependencies` is explicitly set. With `dependencies_from` set, it SHALL read `[project.optional-dependencies.<group>]` from the worker `pyproject.toml`; otherwise it SHALL read `[project.dependencies]` (defaulting to `[]` if absent) and filter `webcompy`, the main app name, and the worker package's own name.

#### Scenario: Resolving default project.dependencies from external worker pyproject.toml
- **WHEN** `WorkerBuildConfig(package_path="../workers/chart")` has `dependencies=None` and `dependencies_from=None`, and `pyproject.toml` lists `["webcompy", "my-app", "numpy>=2.0"]`
- **THEN** worker resolution SHALL filter framework/main/self names and resolve `["numpy"]` cleanly against `pyodide-lock-{version}.json`

#### Scenario: Resolving external worker optional dependency group from worker pyproject.toml
- **WHEN** `WorkerBuildConfig(package_path="../workers/chart", dependencies_from="browser")` is configured
- **THEN** resolver SHALL read `[project.optional-dependencies.browser]` from the worker's `pyproject.toml` (and fail fast with `WebComPyCliException` if the worker `pyproject.toml` or group is missing)

#### Scenario: Explicit dependencies override external worker pyproject.toml
- **WHEN** `WorkerBuildConfig(package_path="../workers/chart", dependencies=["scipy"])` is configured alongside a worker `pyproject.toml` listing `["numpy"]`
- **THEN** resolver SHALL use explicit `["scipy"]` instead of `[project.dependencies]` from `pyproject.toml`
