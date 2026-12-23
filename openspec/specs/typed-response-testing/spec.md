# typed-response-testing Specification

## Purpose

Verification specification for `typed-response`: each requirement traces exactly one `REQ-TRESP-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython in-process without a browser or network access.

## Requirements

### Requirement: metadata encoder verification [TEST-TRESP-001]

- **Traces**: `REQ-TRESP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; bytes-like and collection type tags, decimal and temporal type tags, uuid and path type tags, plain JSON empty metadata, model_dump mapping encoding
- **Pass-Criteria**: SHALL hold: typed values (`bytes`, `bytearray`, `memoryview`, `set`, `frozenset`, `tuple`, `decimal`, `datetime`, `date`, `time`, `uuid`, `path`) encode to the stated tagged payload/meta pairs, plain values encode with empty meta.

#### Scenario: Traced requirement 001 holds

- **WHEN** tagged, pure-JSON, and `model_dump()` values are encoded
- **THEN** each body and meta pair SHALL equal the stated values exactly
- **AND** Model values encode through their dump mapping.

### Requirement: header wire mode verification [TEST-TRESP-002]

- **Traces**: `REQ-TRESP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; header-mode array payload, header-mode record payload, no body meta key in header mode
- **Pass-Criteria**: The traced behavior SHALL hold exactly: header mode emits the stated body fields and header meta with no body meta key.

#### Scenario: Traced requirement 002 holds

- **WHEN** array and record payloads are returned in header mode
- **THEN** each body and parsed header SHALL equal the stated values exactly

### Requirement: body wire mode verification [TEST-TRESP-003]

- **Traces**: `REQ-TRESP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; body-mode object payload with inline meta, body-mode array rejection, body-mode scalar rejection, no fallback body on rejection
- **Pass-Criteria**: Object payload `{"blob": b"hello"}` in body mode SHALL equal `{"blob": "aGVsbG8=", "__webcompy_transfer_meta__": {"/blob": "bytes"}}` exactly and SHALL carry no meta header.

#### Scenario: Traced requirement 003 holds

- **WHEN** object, array, and scalar payloads are encoded in body mode
- **THEN** the object body SHALL equal the stated value exactly and the array and scalar cases SHALL raise the stated error
- **AND** Payloads `[1, 2]` and `42` in body mode SHALL raise an error containing `top-level JSON object` and SHALL produce no fallback body.

### Requirement: FastAPI contrib verification [TEST-TRESP-004]

- **Traces**: `REQ-TRESP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default plain response body and header omission, Starlette-absent server import failure, framework-neutral encoder import success
- **Pass-Criteria**: Default `TypedJSONResponse({"name": "alice"})` SHALL produce body exactly `{"name": "alice"}` and no `X-WebComPy-Transfer-Meta` header.

#### Scenario: Traced requirement 004 holds

- **WHEN** a plain payload is returned by default and imports run with Starlette absent
- **THEN** the body SHALL equal `{"name": "alice"}` with no meta header, `webcompy_server` / `contrib` imports SHALL raise `ImportError`, and `encode_with_meta` import SHALL succeed
- **AND** With Starlette absent, importing `webcompy_server` or `webcompy_server.contrib` SHALL raise `ImportError`, while importing `encode_with_meta` from `webcompy.hydration` SHALL succeed.

### Requirement: closed-set decoding verification [TEST-TRESP-005]

- **Traces**: `REQ-TRESP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; known bytes tag decoding, unknown tag strict ValueError, unknown tag default passthrough, dotted class-name tag rejected without resolution
- **Pass-Criteria**: Decoding `{"avatar": "aGVsbG8="}` with `{"/avatar": "bytes"}` SHALL equal `{"avatar": b"hello"}` exactly.

#### Scenario: Traced requirement 005 holds

- **WHEN** a known `bytes` tag, an unknown tag, and a dotted class-name tag are decoded
- **THEN** the known value SHALL equal `b"hello"` exactly and each unknown tag SHALL follow the stated strict or default outcome
- **AND** Unknown tag `future-type` at `/x` SHALL raise `ValueError` containing `Unknown transfer meta tag` in strict mode and SHALL return `{"x": 1}` unchanged otherwise; a dotted class-name tag SHALL take the same unknown-tag path and SHALL NOT be resolved.
