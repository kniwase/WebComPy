# Spec Delta: config-separation

## REMOVED Requirements

### Requirement: WorkerBuildConfig shall declare per-worker build dependencies in webcompy_cli.config
**Reason**: Replaced by the active `WorkerBuildConfig` requirement supporting `package_path` layout resolution, overlap/name-clash checks, and pure-Python enforcement.
**Migration**: All existing `WorkerBuildConfig(dependencies=...)` and `WorkerBuildConfig(dependencies_from=...)` usages continue to work identically.

## ADDED Requirements

### Requirement: WorkerBuildConfig shall configure per-worker dependencies and external packages in webcompy_cli.config
`webcompy_cli.config` SHALL export `WorkerBuildConfig` with `dependencies: list[str] | None = None`, `dependencies_from: str | None = None`, and `package_path: str | Path | None = None`, keeping it absent from `webcompy.app`. Specifying both `dependencies` and `dependencies_from`, unknown worker keys, invalid or overlapping `package_path` paths, package-name clashes (`webcompy` or app name), or native binaries inside `package_path` SHALL raise `WebComPyCliException`.

#### Scenario: Declaring explicit dependencies for a registered worker
- **WHEN** `WorkerBuildConfig(dependencies=["numpy", "matplotlib"])` is assigned in `WebComPyBuildConfig.workers` for a registered worker name
- **THEN** `WorkerBuildConfig` SHALL be importable from `webcompy_cli.config`
- **THEN** the worker's dependency list SHALL remain scoped strictly to that worker

#### Scenario: Declaring an optional dependency group for a worker
- **WHEN** `WorkerBuildConfig(dependencies_from="worker-chart")` is configured
- **THEN** the resolver SHALL read dependencies from `[project.optional-dependencies.worker-chart]` in `pyproject.toml`

#### Scenario: Rejecting mutually exclusive dependencies and dependencies_from
- **WHEN** both `dependencies` and `dependencies_from` are provided on the same `WorkerBuildConfig`
- **THEN** dependency resolution or build SHALL raise `WebComPyCliException` immediately

#### Scenario: Resolving external worker package layouts via package_path
- **WHEN** `WorkerBuildConfig(package_path=...)` points (directly or relative to `app_package_path`) to a package directory (`__init__.py`), a `src/<pkg>/` layout, or a flat `<pkg>/` layout with optional `pyproject.toml`
- **THEN** build and lock resolution SHALL discover `(package_name, package_dir)` cleanly without copying worker code into the main app

#### Scenario: Rejecting invalid, overlapping, clashing, or native package_path targets
- **WHEN** `package_path` does not exist, contains multiple ambiguous packages, overlaps `app_package_path` as parent/child/same dir, resolves to `"webcompy"` or `app_package_path.name`, or contains `.so`/`.pyd`/`.dylib` files
- **THEN** resolution SHALL fail fast with `WebComPyCliException` explaining the path or purity violation

#### Scenario: Rejecting unknown worker names in WebComPyBuildConfig.workers
- **WHEN** `WebComPyBuildConfig.workers` contains a key not present in `app._worker_registry`
- **THEN** build resolution (`resolve_build_artifacts()` / `lock_command()`) SHALL fail fast with `WebComPyCliException` naming the unknown worker
