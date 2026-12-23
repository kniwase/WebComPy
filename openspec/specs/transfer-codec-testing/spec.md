# transfer-codec-testing Specification

## Purpose

Verification specification for `transfer-codec`: each requirement traces exactly one `REQ-CODEC-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython and Pyodide without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: encode/decode round-trip verification [TEST-CODEC-001]

- **Traces**: `REQ-CODEC-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; plain scalar passthrough, nested mixed-value round-trip, unsupported encode returns None with warning, unknown tag decode returns None with warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: plain scalars encode plainly, mixed values round-trip with exact type and value equality, and unsupported encodes or unknown-tag decodes return `None` with a warning.

#### Scenario: Traced requirement 001 holds

- **WHEN** plain, nested mixed, round-trip, unsupported-encode, and unknown-tag-decode cases run
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: reserved type-tag verification [TEST-CODEC-002]

- **Traces**: `REQ-CODEC-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; two-key datetime type tag, plain user dict decode, reserved-key warning logging
- **Pass-Criteria**: `encode(datetime(2026, 7, 4))` SHALL equal `{"__webcompy_type__": "datetime", "__webcompy_value__": "2026-07-04T00:00:00"}` with exactly two keys; `decode({"name": "Alice", "age": 30})` SHALL equal the input dict; encode of a user dict containing `__webcompy_type__` SHALL log a reserved-key warning log entry.

#### Scenario: Traced requirement 002 holds

- **WHEN** a `datetime` is encoded, a plain user dict is decoded, and a reserved-key dict is encoded
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: built-in type round-trip verification [TEST-CODEC-003]

- **Traces**: `REQ-CODEC-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; temporal types round-trip, collection types preserve kind, enum and nested dataclass reconstruction, bytes base64 and scalar types round-trip, path and UUID round-trip
- **Pass-Criteria**: `decode(encode(v))` SHALL equal `v` exactly for a tz-aware `datetime`, `date`, `time`, `set`, `frozenset`, enum member, nested dataclass (inner field reconstructed as its dataclass type, not a dict), and `b"hello"`.

#### Scenario: Traced requirement 003 holds

- **WHEN** each built-in type value is encoded then decoded
- **THEN** every stated pass criterion SHALL hold with exact value and type equality
- **AND** Round-trip equality also holds for `Decimal("3.14159")`, `tuple` (decoded type SHALL be `tuple`), `Path`, and `UUID`; the encoded `bytes` payload SHALL equal `"aGVsbG8="`.

### Requirement: custom handler registry verification [TEST-CODEC-004]

- **Traces**: `REQ-CODEC-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; custom handler qualified tag round-trip, custom handler precedence over built-in, raising encoder and decoder return None with error log
- **Pass-Criteria**: The traced behavior SHALL hold exactly: custom handlers wrap only the inner payload under the qualified tag, round-trip exactly, override built-ins, and raising handlers yield `None` with an error log and no propagation.

#### Scenario: Traced requirement 004 holds

- **WHEN** a custom handler is registered and used, a `datetime` handler overrides the built-in, and raising encoder/decoder handlers run
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: circular reference verification [TEST-CODEC-005]

- **Traces**: `REQ-CODEC-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; self-referential dict becomes None with key preserved, self-referential list element becomes None
- **Pass-Criteria**: encode of a self-referential dict `{"a": 1, "self": d}` SHALL equal `{"a": 1, "self": None}` with a circular-reference warning log; encode of a self-referential list `[1, 2, lst]` SHALL equal `[1, 2, None]`; no exception SHALL propagate in either case.

#### Scenario: Traced requirement 005 holds

- **WHEN** self-referential dict and list values are encoded
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: plain JSON compatibility verification [TEST-CODEC-006]

- **Traces**: `REQ-CODEC-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; plain JSON object unchanged without tags, JSON-native scalar and list passthrough, untagged async_results structure passthrough
- **Pass-Criteria**: `encode({"key": "value", "count": 42})` SHALL equal the input dict with no type-tag keys added; every JSON-native scalar, `list`, and untagged `dict` SHALL pass through `encode` and `decode` with exact value equality.

#### Scenario: Traced requirement 006 holds

- **WHEN** plain JSON-native values and an untagged payload structure are encoded and decoded
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** `decode` of an untagged `async_results` structure SHALL equal the input structure with no reconstruction.
