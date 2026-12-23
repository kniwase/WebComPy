# typed-realtime-testing Specification

## Purpose

Verification specification for `typed-realtime`: each requirement traces exactly one `REQ-TREAL-*` requirement to deterministic tier-1 pass criteria driven by a fake WebSocket port with test-controlled frame emission. No wall-clock thresholds SHALL be used; frame sequencing SHALL be driven by explicit fake-port delivery, not timing.

## Requirements

### Requirement: Typed message_type contract verification [TEST-TREAL-001]

- **Traces**: `REQ-TREAL-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; typed iteration reconstructs dataclass instances, typed send emits one framed JSON object, untyped handle yields raw text, non-dataclass message_type TypeError
- **Pass-Criteria**: With a dataclass `message_type`, iteration SHALL yield instances of that type and `send` SHALL emit exactly one framed JSON object per message; without `message_type`, iteration SHALL yield raw text unchanged.

#### Scenario: Traced requirement 001 holds

- **WHEN** a valid typed frame arrives on a typed handle, a raw text frame arrives on an untyped handle, a typed message is sent while connected, and a non-dataclass target is passed in separate cases
- **THEN** yielded instances, raw text, sent frames, and the raised `TypeError` SHALL match expectations exactly
- **AND** A non-dataclass `message_type` SHALL raise `TypeError` at call time.

### Requirement: Typed-response body wire envelope verification [TEST-TREAL-002]

- **Traces**: `REQ-TREAL-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; body envelope with empty meta mapping, metadata fields accepted on receive, datetime UUID Decimal and Enum round-trip types
- **Pass-Criteria**: Sent frames SHALL be single JSON objects holding payload fields plus `__webcompy_transfer_meta__` (an empty mapping with no metadata fields, accepted on receive).

#### Scenario: Traced requirement 002 holds

- **WHEN** a plain typed message is sent, a metadata-field message is sent and received back, and an empty-mapping meta frame is received in separate cases
- **THEN** frame shape, meta member content, and round-tripped field types SHALL match expectations exactly
- **AND** A message with `datetime`, `UUID`, `Decimal`, and Enum fields SHALL round-trip equal with each field restored to its declared type.

### Requirement: Skip-on-error last_error verification [TEST-TREAL-003]

- **Traces**: `REQ-TREAL-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; malformed JSON frame skipped with last_error, schema mismatch and unknown tag skipped, non-mapping meta skipped, valid frame resets last_error, non-ValueError decoder error propagates
- **Pass-Criteria**: Malformed JSON, schema-mismatch, unknown-tag, and non-mapping-meta frames SHALL each be skipped with `.last_error` set and a warning, SHALL yield nothing, and SHALL leave the subscription and connection usable.

#### Scenario: Traced requirement 003 holds

- **WHEN** each malformed frame form is delivered before a valid frame on a typed handle, and a frame whose decoder raises `RuntimeError` is delivered in a separate case
- **THEN** skipped frames, `.last_error` transitions, delivered instances, connection survival, and the propagated `RuntimeError` SHALL match expectations exactly
- **AND** The next valid frame SHALL be yielded with `.last_error` reset to `None`; a decoder raising `RuntimeError` SHALL propagate to the consumer with `.last_error` remaining `None`.

### Requirement: Strict-by-default reconstruction verification [TEST-TREAL-004]

- **Traces**: `REQ-TREAL-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; strict missing field skipped, strict extra field skipped, lenient extra field reconstructed, valid frame resets last_error
- **Pass-Criteria**: In strict mode a frame with a missing declared field and a frame with an undeclared extra field SHALL each be skipped with `.last_error` set; the extra-field frame with `strict=False` SHALL be yielded as a `message_type` instance.

#### Scenario: Traced requirement 004 holds

- **WHEN** missing-field and extra-field frames are delivered to a strict typed handle, and the extra-field frame is delivered to a `strict=False` handle in a separate case
- **THEN** skipped frames, `.last_error` transitions, and the leniently reconstructed instance SHALL match expectations exactly
- **AND** A following valid frame SHALL reset `.last_error` to `None`.

### Requirement: App-scoped realtime type allowlist verification [TEST-TREAL-005]

- **Traces**: `REQ-TREAL-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; app-scoped custom type round-trip with meta tag, unregistered tag skipped without class resolution, registration without app DI scope warns and no-ops
- **Pass-Criteria**: Within an app DI scope, a registered custom type SHALL round-trip as an instance of that type with its tag present in the frame meta member.

#### Scenario: Traced requirement 005 holds

- **WHEN** a custom type is registered inside an app DI scope and round-tripped, the same tagged frame is delivered without registration, and registration is attempted with no app DI scope in a separate case
- **THEN** the round-tripped instance, meta tag presence, skip outcome, warning, and no-op registration SHALL match expectations exactly
- **AND** The same tag without registration SHALL be skipped with `.last_error` set, with no class resolved from the wire tag; registration with no app DI scope SHALL emit `UserWarning` and SHALL be a no-op.

### Requirement: Hydration-transfer exclusion verification [TEST-TREAL-006]

- **Traces**: `REQ-TREAL-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-live typed handle warning empty CLOSED, send refused when closed, SSG hydration payload excludes typed realtime state
- **Pass-Criteria**: Outside a live browser client the typed handle SHALL emit a `UserWarning`, iterate empty, report `CLOSED` state, and refuse sends as closed; SSR/SSG output for a typed-handle page SHALL contain no typed message, decode error, or allowlist entry in the hydration payload.

#### Scenario: Traced requirement 006 holds

- **WHEN** a typed handle is created with a non-live-client port and a page using a typed handle is statically generated in a separate case
- **THEN** the warning, empty iteration, `CLOSED` state, closed-send warning, and absence of typed realtime entries in the payload SHALL match expectations exactly
