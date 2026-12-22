# webcompy-data-local-sync-testing Specification

## Purpose

Verification specification for `webcompy-data-local-sync`: each requirement traces exactly one `REQ-DATASYNC-*` requirement to deterministic `tier-2` SQLite serialization and guard checks with exact row, cursor, error, and persisted-byte equality, without wall-clock thresholds.

## Requirements

### Requirement: Worker isolation and read-only guard verification [TEST-DATASYNC-001]

- **Traces**: `REQ-DATASYNC-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; lazy worker import, restored persisted bytes, typed handlers only, nested worker-pool rejection, read-only denial, authorizer restoration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: worker-isolated stores stay separate, read-only guards reject writes, and raw-SQL statement validation matches the stated allowlist.

#### Scenario: Traced requirement 001 holds

- **WHEN** denied statements are attempted through a bound query handler, a mutation follows, and nested worker-pool work is attempted inside a handler
- **THEN** error types, row sets, mutation result, and nested-task count SHALL equal the exact pass criteria

### Requirement: Serialized durability, flush, quota, and import verification [TEST-DATASYNC-002]

- **Traces**: `REQ-DATASYNC-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; concurrent serialized commits, COMMIT-turn snapshots, immediate and debounced persistence, flush barrier, quota retry, validated import, corrupt import rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: serialized commits are durable, flush persists debounced writes, quota failures keep committed rows queryable, and invalid imports leave state unchanged.

#### Scenario: Traced requirement 002 holds

- **WHEN** concurrent debounced writers commit, a quota failure is injected then cleared before `flush()`, and valid plus corrupt `.db` images are imported
- **THEN** persisted row sets, error and warning counts, imported rows, and unchanged-state row sets SHALL equal the exact pass criteria

### Requirement: Atomic table sync, conflict, rollback, and partial-failure verification [TEST-DATASYNC-003]

- **Traces**: `REQ-DATASYNC-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; replace swap, watermark upsert, tombstones, repeated primary key, failed-batch rollback, later streaming batch failure, tag invalidation after flush
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync batches apply atomically with stated conflict and rollback outcomes, and earlier committed batches survive later failures.

#### Scenario: Traced requirement 003 holds

- **WHEN** replace and upsert syncs run through `c1` and `c2` with tombstones and a repeated key, then a failing batch and a failing later streaming batch are supplied
- **THEN** row sets, cursor sequence, invalidation counts, and raised errors SHALL equal the exact pass criteria

### Requirement: Seed reset and failure dump verification [TEST-DATASYNC-004]

- **Traces**: `REQ-DATASYNC-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; seed build, exact reset, default non-persisting reset, invalid seed rejection, failure dump openable as SQLite
- **Pass-Criteria**: The traced behavior SHALL hold exactly: seed reset restores deterministic state without persisting by default, and failed dumps leave the store unchanged.

#### Scenario: Traced requirement 004 holds

- **WHEN** a test mutates rows, dumps to a temporary `.db` path, resets by default, and attempts reset with invalid seed bytes
- **THEN** dumped rows, post-reset rows, persisted bytes, and the raised error SHALL equal the exact pass criteria
