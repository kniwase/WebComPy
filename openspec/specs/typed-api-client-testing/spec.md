# typed-api-client-testing Specification

## Purpose

Verification specification for `typed-api-client`: each requirement traces exactly one `REQ-TAPI-*` requirement to deterministic pass criteria. The `from_json` coercion requirements (`TEST-TAPI-001`, `TEST-TAPI-002`, `TEST-TAPI-006`) are `tier-2`; the remaining envelope and port-dispatch checks are `tier-1` with fake fetch ports and canned responses. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: Schema-driven deserialization verification [TEST-TAPI-001]

- **Traces**: `REQ-TAPI-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; flat/nested, optional/union, scalars, mismatch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: flat/nested inputs reconstruct typed instances; optional, union, container, scalar, and temporal coercions match annotations; failures name field and expected type.

#### Scenario: Traced requirement 001 holds

- **WHEN** `from_json` runs flat, nested, optional, top-level, ISO/UUID/Enum, mismatch, and `InitVar` cases
- **THEN** reconstructed values, coerced types, and raised errors SHALL match exactly

### Requirement: Lenient and strict validation verification [TEST-TAPI-002]

- **Traces**: `REQ-TAPI-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; unknown key default, unknown key strict, nested strict, missing required field
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an unknown key is ignored by default at every nesting level; with `strict=True` an unknown key raises an error naming that key at every nesting level; a missing required field raises in both modes naming the field.

#### Scenario: Traced requirement 002 holds

- **WHEN** inputs with unknown keys (top-level and nested) and a missing required field run under default and strict modes
- **THEN** ignored keys, raised error names, and the missing-field error SHALL match the stated pass criteria exactly

### Requirement: Typed response_type request verification [TEST-TAPI-003]

- **Traces**: `REQ-TAPI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; untyped/typed calls, SSR fetch, error boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: untyped calls return `Response`; typed calls return instances via the fetch port; status errors raise first; schema failures raise `TypedResponseError` or engage the boundary.

#### Scenario: Traced requirement 003 holds

- **WHEN** untyped/typed calls run via fake port and in-process endpoint, including a contained mismatch
- **THEN** types/values, dispatch, error types, and boundary/SSG outcomes SHALL match exactly

### Requirement: Transfer metadata consumption verification [TEST-TAPI-004]

- **Traces**: `REQ-TAPI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bytes tag, set tag, absent metadata, body-key precedence, header-mode array/scalar root
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `bytes`/`set` tags restore `bytes`/`set` values at recorded paths; absent metadata is purely schema-driven; the body key wins over the header when both exist; header-mode restoration applies at root-relative paths over array/scalar bodies (empty path = root).

#### Scenario: Traced requirement 004 holds

- **WHEN** canned responses carry bytes/set metadata, no metadata, both placements, and header metadata over array and scalar bodies
- **THEN** restored values, types, precedence, and root-path handling SHALL match the stated pass criteria exactly

### Requirement: No server cooperation verification [TEST-TAPI-005]

- **Traces**: `REQ-TAPI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; plain `application/json` endpoint with no framework headers or body keys
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `response_type` deserialization succeeds against a canned plain-JSON response carrying no metadata header and no body metadata key, returning the reconstructed target instance.

#### Scenario: Traced requirement 005 holds

- **WHEN** a typed call receives canned plain JSON with no framework headers or body keys
- **THEN** the result SHALL be the reconstructed target instance with no error raised

### Requirement: Already-typed pass-through verification [TEST-TAPI-006]

- **Traces**: `REQ-TAPI-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; top-level instance, nested instance field, dict input under strict mode
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an instance of the target type is returned by identity (`is`) unchanged under both default and `strict=True`; a nested instance inside a dict input is preserved by identity; a dict input with an unknown key still raises `TypeError` naming that key under `strict=True`.

#### Scenario: Traced requirement 006 holds

- **WHEN** top-level and nested already-typed instances and a strict dict input with an extra key pass through `from_json`
- **THEN** instance identity, nested identity, and the dict-input error SHALL match the stated pass criteria exactly

### Requirement: Form request FetchPort routing verification [TEST-TAPI-007]

- **Traces**: `REQ-TAPI-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; multipart dispatch, explicit type, browser-only elements
- **Pass-Criteria**: The traced behavior SHALL hold exactly: form data dispatches as multipart through the fetch port; explicit content types are kept; browser-only form elements raise outside a browser.

#### Scenario: Traced requirement 007 holds

- **WHEN** form posts run via SSR self-site and fake port, with/without explicit `Content-Type`, and `form_element` runs non-browser
- **THEN** bodies, headers, and error message SHALL match exactly

### Requirement: Raw body and header fidelity verification [TEST-TAPI-008]

- **Traces**: `REQ-TAPI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; binary `bytes` body, text `str` body, non-UTF-8 bytes, caller `Content-Type` with `;`, charset `Content-Type` with `;`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `bytes`/`str` bodies arrive at the port unchanged in type and value; non-UTF-8 `bytes` dispatch without `UnicodeDecodeError`; `Content-Type` values containing `;` arrive byte-identical, unencoded.

#### Scenario: Traced requirement 008 holds

- **WHEN** binary, text, and non-UTF-8 bodies and semicolon-bearing `Content-Type` headers are sent through a fake fetch port
- **THEN** every observed body type/value and header value SHALL match the stated pass criteria exactly
