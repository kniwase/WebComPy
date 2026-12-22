# Spec Delta

## ADDED Requirements

### Requirement: Framework-neutral metadata encoder [REQ-TRESP-001]

- **Boundary**: `api`

`encode_with_meta(value)` SHALL return `(json_data, meta)`: pristine JSON and a JSON Pointer path-to-tag map. It SHALL accept dataclasses, `model_dump()` values, and plain structures, tagging `bytes`, `bytearray`, `set`, `frozenset`, `tuple`, `decimal`, `datetime`, `date`, `time`, `uuid`, and `path`. JSON-native and `Enum` values SHALL add no tag, with no web framework import.

#### Scenario: [API] Dataclass with non-JSON-native fields

- **WHEN** `encode_with_meta(record)` encodes a dataclass with `avatar: bytes`, `tags: set[str]`, and `price: Decimal`
- **THEN** `json_data` SHALL contain base64 text for `avatar`, an array for `tags`, and a string for `price`
- **AND** `meta` SHALL record the type tag for each of those paths
- **AND** `json_data` SHALL contain no metadata keys

#### Scenario: [API] Pure-JSON value produces empty metadata

- **WHEN** `encode_with_meta({"a": 1, "b": ["x", True]})` is called
- **THEN** `meta` SHALL be empty and `json_data` SHALL equal the input structure

#### Scenario: [API] Model accepted via model_dump

- **WHEN** `encode_with_meta(model)` is called for a model instance
- **THEN** serialization SHALL proceed via `model_dump()` and produce body and metadata as for an equivalent dataclass

### Requirement: Header wire mode [REQ-TRESP-002]

- **Boundary**: `contract`

In header mode (the default), the body SHALL be pristine JSON and meta SHALL travel as JSON in `X-WebComPy-Transfer-Meta`. Clients ignoring the header SHALL consume an ordinary JSON response. Top-level arrays and scalars SHALL be valid payloads.

#### Scenario: [Contract] Endpoint with header mode

- **WHEN** an endpoint returns a metadata-augmented response in header mode
- **THEN** the response body SHALL be plain JSON with no metadata keys
- **AND** the `X-WebComPy-Transfer-Meta` header SHALL contain the metadata JSON
- **AND** a client ignoring the header SHALL consume the response fields

#### Scenario: [Contract] Array payload in header mode

- **WHEN** a top-level array payload is encoded in header mode
- **THEN** the response body SHALL remain a pristine JSON array
- **AND** the metadata header SHALL record paths relative to the array root

### Requirement: Body wire mode requires a top-level object [REQ-TRESP-003]

- **Boundary**: `contract`

In body mode, meta SHALL appear under `__webcompy_transfer_meta__`, even when empty, while original fields remain top-level. The payload SHALL serialize to a top-level object; arrays and scalars SHALL raise an error, with no wrapper or fallback shape.

#### Scenario: [Contract] Object payload in body mode

- **WHEN** an object payload is encoded in body mode
- **THEN** the original fields SHALL remain at the top level of the body
- **AND** meta SHALL appear under `__webcompy_transfer_meta__`
- **AND** a client ignoring unknown keys SHALL still consume the data fields

#### Scenario: [Contract] Array payload rejected in body mode

- **WHEN** a top-level list payload is encoded in body mode
- **THEN** an explicit error SHALL be raised instructing the caller to use header mode or an object payload
- **AND** no fallback wrapper JSON SHALL be produced

### Requirement: FastAPI TypedJSONResponse contrib module [REQ-TRESP-004]

- **Boundary**: `api`

`TypedJSONResponse` SHALL apply `encode_with_meta`, default to header mode, and omit the meta header when meta is empty. Importing the contrib module without Starlette SHALL raise `ImportError`; importing the server package SHALL NOT require Starlette.

#### Scenario: [API] Returning a typed response

- **WHEN** an endpoint returns `TypedJSONResponse(record)`
- **THEN** the response SHALL carry meta in header mode by default
- **AND** importing the server package without Starlette SHALL NOT fail, while importing the contrib module without Starlette SHALL raise `ImportError`

### Requirement: Metadata decoding uses a closed set of type tags [REQ-TRESP-005]

- **Boundary**: `contract`

Client restoration SHALL map each tag to a fixed built-in operation and SHALL NOT resolve class names from wire data. An unknown tag SHALL raise in strict mode and SHALL leave the value unchanged in default mode.

#### Scenario: [Contract] Unknown type tag handling

- **WHEN** meta contains a type tag the client does not recognize
- **THEN** decoding SHALL raise a descriptive error in strict mode or leave the value as-is in default mode

## REMOVED Requirements

### Requirement: Framework-neutral metadata encoder

**Reason**: Refreshed as REQ-TRESP-001 with the verified tag set, JSON Pointer paths, and no-tag cases for JSON-native and `Enum` values.
**Migration**: Replaced by REQ-TRESP-001 in the ADDED Requirements of this delta.

### Requirement: Header wire mode

**Reason**: Refreshed as REQ-TRESP-002 stating the default placement and valid top-level array and scalar payloads.
**Migration**: Replaced by REQ-TRESP-002 in the ADDED Requirements of this delta.

### Requirement: Body wire mode requires a top-level object

**Reason**: Refreshed as REQ-TRESP-003 stating the body key, empty-meta case, and error for non-object payloads.
**Migration**: Replaced by REQ-TRESP-003 in the ADDED Requirements of this delta.

### Requirement: FastAPI TypedJSONResponse contrib module

**Reason**: Refreshed as REQ-TRESP-004 stating the empty-meta header omission and the Starlette import condition.
**Migration**: Replaced by REQ-TRESP-004 in the ADDED Requirements of this delta.

### Requirement: Metadata decoding uses a closed set of type tags

**Reason**: Refreshed as REQ-TRESP-005 stating fixed built-in operations and strict versus default unknown-tag behavior.
**Migration**: Replaced by REQ-TRESP-005 in the ADDED Requirements of this delta.
