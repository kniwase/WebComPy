# resource-port-testing Specification

## Purpose

Verification specification for `resource-port`: each requirement traces exactly one `REQ-RESPORT-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using temporary package directories, constructed DI scopes, embedded mappings, and fake fetch ports with a controlled live-client flag and no network access.

## Requirements

### Requirement: ResourcePort ABC verification [TEST-RESPORT-001]

- **Traces**: `REQ-RESPORT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; direct ResourcePort instantiation TypeError, complete subclass UTF-8 text and raw bytes loads, missing/invalid-path ResourceNotFoundError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: direct instantiation raises `TypeError`, a complete subclass instantiates, text loads return the exact UTF-8 decoded string, bytes loads return the exact raw bytes, and missing or invalid paths raise `ResourceNotFoundError` with the requested path in the message.

#### Scenario: Traced requirement 001 holds

- **WHEN** the abstract class and a complete subclass are constructed and text, bytes, missing, and invalid-path loads run
- **THEN** every stated pass criterion SHALL hold with exact value equality and exact exception types

### Requirement: RESOURCE_PORT_KEY lookup verification [TEST-RESPORT-002]

- **Traces**: `REQ-RESPORT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; RESOURCE_PORT_KEY webcompy.ports import, distinct identity from other port keys, scope provide/inject identity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `RESOURCE_PORT_KEY` is importable from `webcompy.ports`, is not identical to any other port key, and `inject(RESOURCE_PORT_KEY)` returns the identical instance provided in the scope.

#### Scenario: Traced requirement 002 holds

- **WHEN** the key is imported with the other port keys and provided in a constructed scope
- **THEN** every stated pass criterion SHALL hold with exact object identity

### Requirement: ServerResourcePort disk loading verification [TEST-RESPORT-003]

- **Traces**: `REQ-RESPORT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; allow-listed disk read, non-allow-listed/escaping path ResourceNotFoundError, cache=False reread vs cache=True fresh() clone isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: allowed reads match file bytes; invalid or escaping paths raise `ResourceNotFoundError`; uncached reads see modifications; cached clones serve cached bytes.

#### Scenario: Traced requirement 003 holds

- **WHEN** cached and uncached server ports load, reject, reread, and clone over changing files
- **THEN** every stated pass criterion SHALL hold with exact contents, recording mappings, and exception types

### Requirement: load_text and load_bytes helper verification [TEST-RESPORT-004]

- **Traces**: `REQ-RESPORT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; str and relative Path POSIX normalization, absolute/parent/unsupported-type WebComPyException before port call, missing port WebComPyException, webcompy top-level export
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a string source reaches the fake port unchanged, a relative `Path` source reaches it in POSIX form, an absolute `Path`, a `..` path, and an unsupported type raise `WebComPyException` with zero port calls, a missing port raises `WebComPyException` naming the key, and both helpers import from `webcompy`.

#### Scenario: Traced requirement 004 holds

- **WHEN** both helpers run with string, relative `Path`, absolute `Path`, `..`, unsupported-type, and no-port inputs against a recording fake port
- **THEN** every stated pass criterion SHALL hold with exact delegated paths, zero-call counts, and exact exception types

### Requirement: cross-environment path resolution verification [TEST-RESPORT-005]

- **Traces**: `REQ-RESPORT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; identical POSIX path text and bytes equality across ServerResourcePort and BrowserResourcePort, server backslash ResourceNotFoundError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the same path loaded through a server port and a browser port built from the same bytes returns equal text and equal bytes, and a backslash-separated path raises `ResourceNotFoundError` on the server port.

#### Scenario: Traced requirement 005 holds

- **WHEN** identical fixture bytes are loaded as text and as bytes through both ports and a backslash path is loaded through the server port
- **THEN** every stated pass criterion SHALL hold with exact cross-port equality and exact exception type

### Requirement: ResourcePort preload verification [TEST-RESPORT-006]

- **Traces**: `REQ-RESPORT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; base/server preload zero-IO no-op, browser sequential preload cache hit, concurrent preload+load single-fetch coalescing, non-fatal preload failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: base and server preloads complete with no recordings, a browser preload followed by a load issues one fetch in total, a concurrent preload and load for one path issue one fetch, and a failed browser preload does not raise while the following load raises `ResourceNotFoundError`.

#### Scenario: Traced requirement 006 holds

- **WHEN** preload and load calls run sequentially and concurrently through a counting fake fetch port, and a failing path is preloaded then loaded
- **THEN** every stated pass criterion SHALL hold with exact fetch counts of one or zero and exact exception types

### Requirement: InMemoryServerResourcePort embedded verification [TEST-RESPORT-007]

- **Traces**: `REQ-RESPORT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; embedded allow-listed text/bytes loads without disk I/O, missing/non-allow-listed/invalid-UTF-8 ResourceNotFoundError, fresh() clone recording isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: embedded text and bytes loads return the exact mapped values, missing keys, non-allow-listed paths, and invalid UTF-8 text raise `ResourceNotFoundError`, and two `fresh()` clones record only their own successful loads while sharing the embedded values.

#### Scenario: Traced requirement 007 holds

- **WHEN** two fresh clones load different entries from one embedded mapping and invalid entries are loaded through both methods
- **THEN** every stated pass criterion SHALL hold with exact values, recording mappings, and exception types

### Requirement: BrowserResourcePort payload and fetch verification [TEST-RESPORT-008]

- **Traces**: `REQ-RESPORT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-live construction WebComPyException, invalid path ResourceNotFoundError, base64 payload zero-fetch hit, versioned endpoint fetch/coalesce/failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: non-live construction raises; invalid paths raise `ResourceNotFoundError`; payload hits fetch zero times; misses fetch exact URLs, coalesce, and cache successes.

#### Scenario: Traced requirement 008 holds

- **WHEN** a browser port with a fake fetch loads payload, cached, missing, and failing paths
- **THEN** every stated pass criterion SHALL hold with exact URLs, fetch counts, returned bytes, and exception types

### Requirement: RenderContext resource port provisioning verification [TEST-RESPORT-009]

- **Traces**: `REQ-RESPORT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; per-request isolated server ResourcePort, unconfigured server None, custom port isolation, browser BrowserResourcePort with payload and meta resource version
- **Pass-Criteria**: The traced behavior SHALL hold exactly: contexts resolve distinct isolated ports; unconfigured server resolves `None`; browser context resolves its port, payload mapping, and meta version.

#### Scenario: Traced requirement 009 holds

- **WHEN** server and browser contexts are created with configured, minimal, and absent resource ports
- **THEN** every stated pass criterion SHALL hold with exact resolved types, recording mappings, and fetch URLs
