## MODIFIED Requirements

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig [REQ-LOCK-009]

- **Boundary**: `api`

When auto-discovery finds the project root during `--export` and no `requirements_path` is configured, the relative `requirements_path` SHALL be recorded as `lockfile_sync_config` in `webcompy_config.py`. Configuration discovery SHALL merge a module-level `lockfile_sync_config` when `config.lockfile_sync_config` is unset, rejecting non-`LockfileSyncConfig` values with an error so later runs use the recorded path without re-discovery.

#### Scenario: [API] Recording discovered path

- **WHEN** `webcompy lock --export` runs first with `requirements_path` unset and discovery finds the project root
- **THEN** `LockfileSyncConfig(requirements_path='<relative path>')` SHALL be written to `webcompy_config.py` as `lockfile_sync_config`

#### Scenario: [API] Using recorded path on subsequent runs

- **WHEN** `webcompy lock --export` or config discovery runs again with a module-level `lockfile_sync_config` recorded and `config.lockfile_sync_config` unset
- **THEN** the discovered config SHALL expose the recorded `requirements_path` and reuse it without re-running discovery

#### Scenario: [API] Explicit config field overrides module-level variable

- **WHEN** both `config.lockfile_sync_config` and a module-level `lockfile_sync_config` are defined
- **THEN** config discovery SHALL preserve `config.lockfile_sync_config` unchanged

#### Scenario: [API] Invalid module-level lockfile_sync_config fails

- **WHEN** `config.lockfile_sync_config` is unset and module-level `lockfile_sync_config` is not a `LockfileSyncConfig` instance
- **THEN** config discovery SHALL raise a CLI configuration error
