## MODIFIED Requirements

### Requirement: Seed reset and failure dump verification [TEST-DATASYNC-004]

- **Traces**: `REQ-DATASYNC-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; `SqliteTestHarness` and `build_seed_bytes()` from `webcompy.data.testing`, seed build, exact reset, default non-persisting reset, invalid seed rejection, failure dump openable as SQLite
- **Pass-Criteria**: The traced behavior SHALL hold exactly: seed reset restores deterministic state without persisting by default, and failed dumps leave the store unchanged.

#### Scenario: Traced requirement 004 holds

- **WHEN** a test builds seed bytes via `build_seed_bytes()`, mutates rows, dumps via `SqliteTestHarness.dump_to`, resets by default, and attempts reset with invalid seed bytes
- **THEN** dumped rows, post-reset rows, persisted bytes, and the raised error SHALL equal the exact pass criteria
