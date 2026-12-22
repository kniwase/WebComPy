# webcompy-data-server-core-testing Specification

## Purpose

Verification specification for `webcompy-data-server-core`: each requirement traces exactly one `REQ-DATASRV-*` requirement to deterministic, environment-independent pass criteria using injected environment/files, fake entry points, fake connections, and in-memory SQLite, with no wall-clock thresholds.

## Requirements

### Requirement: connections.toml loader verification [TEST-DATASRV-001]

- **Traces**: `REQ-DATASRV-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; precedence, fileless default, empty env path, `${ENV}`/`${ENV:-default}`, unknown key, missing variable
- **Pass-Criteria**: The traced behavior SHALL hold exactly: env `15` overrides TOML `30` unless kwargs apply; env-only `local` type is `sqlite`; absent file and empty env path load zero connections; unknown key/unset `${ENV}` raise `ConnectionConfigError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** loader cases run with injected mappings and temporary TOML files
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SecretValue masking and POSIX secret-file verification [TEST-DATASRV-002]

- **Traces**: `REQ-DATASRV-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `str`/`repr`/`format`, `json.dumps`, `redact_dsn`, `*_file` `0o644`/`0o600`, strict/non-strict
- **Pass-Criteria**: The traced behavior SHALL hold exactly: outputs SHALL NOT contain `s3cr3t`; `json.dumps` raises `TypeError`; strict `0o644` raises `ConnectionConfigError`, non-strict warns, `0o600` loads exact secret via `get_secret_value()`.

#### Scenario: Traced requirement 002 holds

- **WHEN** secret files at `0o644`/`0o600` are rendered, redacted, serialized, and loaded
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ConnectorRegistry and contract binding verification [TEST-DATASRV-003]

- **Traces**: `REQ-DATASRV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; builtins, `register_connector()`, fake entry point, singleton/request, query/mutation/streaming
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each builtin resolves to its class; registered/fake entry-point types instantiate; all three contracts register procedures; request scope with `cache_scope="global"` raises `ConnectionConfigError`.

#### Scenario: Traced requirement 003 holds

- **WHEN** builtins and fake registered/entry-point connectors are resolved and bound
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ServerCacheStore principal isolation verification [TEST-DATASRV-004]

- **Traces**: `REQ-DATASRV-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; alice/bob isolation, `None`/empty bypass, singleflight, injected-clock TTL, tag invalidation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: alice/bob execute once each and receive only own rows on repeats; concurrent same-key calls execute once; `None`/empty execute every call; clock expiry and tag invalidation force re-execution.

#### Scenario: Traced requirement 004 holds

- **WHEN** principal, concurrent, expiry, and invalidation cases run with a counting fetcher and injected clock
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: plugin lifecycle verification [TEST-DATASRV-005]

- **Traces**: `REQ-DATASRV-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; order, teardown, sanitization, doubles, ticket
- **Pass-Criteria**: The traced behavior SHALL hold exactly: open/close order exact reverse once each; `-32603` output SHALL NOT contain `topsecret`, `10.0.0.5`, `salaries`; test plugin ignores ambient file/env; fake records calls; `:memory:` queries; ticket expiry equals injected `now+ttl_seconds`, `ttl_seconds=0` raises `ValueError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** plugin lifecycle, driver error, test doubles, and ticket cases run with fake connections
- **THEN** every stated pass criterion SHALL hold with exact value equality
