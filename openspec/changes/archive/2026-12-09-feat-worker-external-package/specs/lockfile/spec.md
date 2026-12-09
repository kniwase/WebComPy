# Spec Delta: lockfile

## ADDED Requirements

### Requirement: Lockfile resolution and sync shall support external worker package manifests
`resolve_lockfile()` SHALL persist third-party dependencies resolved from an external worker package under `workers.<name>` while omitting empty entries when no third-party dependencies exist. `webcompy lock --sync` SHALL compare an external worker's locked dependencies against the worker package's own `pyproject.toml` (`[project.dependencies]` or `[project.optional-dependencies.<group>]`), ignoring filtered framework, main, and self package names.

#### Scenario: Omitting empty worker section when external worker has no third-party dependencies
- **WHEN** `WorkerBuildConfig(package_path="../workers/pure_ext")` declares only `webcompy` (or zero dependencies) in `pyproject.toml`
- **THEN** `save_lockfile()` SHALL omit `"pure_ext"` from `"workers"` (and omit `"workers"` if empty) while build packaging still bundles the external package archive

#### Scenario: Syncing lockfile entries against external worker pyproject.toml
- **WHEN** `webcompy lock --sync` runs for an app configuring an external worker with `package_path`
- **THEN** `sync()` SHALL compare `lockfile.workers[worker_name]` against that worker's `pyproject.toml` (`[project.dependencies]` or `dependencies_from` optional group) instead of the main app `pyproject.toml`
