## MODIFIED Requirements

### Requirement: Discovered paths shall be recorded in LockfileSyncConfig verification [TEST-LOCK-009]

- **Traces**: `REQ-LOCK-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; recorded line, merge when unset, explicit precedence, invalid-type error, second-export reuse
- **Pass-Criteria**: SHALL hold: export records `lockfile_sync_config`; discovery merges unset, keeps explicit, rejects invalid types, and reuses the path.

#### Scenario: Traced requirement 009 holds

- **WHEN** `--export` records a path and config discovery loads unset, explicit, and invalid module-level `lockfile_sync_config` values
- **THEN** the recorded line, merged `requirements_path`, explicit precedence, error, and second-export reuse SHALL hold exactly
