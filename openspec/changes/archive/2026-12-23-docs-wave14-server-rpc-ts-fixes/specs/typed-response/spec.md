# Delta for typed-response

## MODIFIED Requirements

### Requirement: Framework-neutral metadata encoder [REQ-TRESP-001]

- **Boundary**: `api`

`encode_with_meta(value)` SHALL return `(json_data, meta)`: pristine JSON and a JSON Pointer path-to-tag map. It SHALL accept dataclasses, `model_dump()` values, and plain structures, tagging `bytes`, `bytearray`, `memoryview` (tagged `"bytes"`), `set`, `frozenset`, `tuple`, `decimal`, `datetime`, `date`, `time`, `uuid`, and `path`. JSON-native and `Enum` values SHALL add no tag, with no web framework import.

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

### Requirement: FastAPI TypedJSONResponse contrib module [REQ-TRESP-004]

- **Boundary**: `api`

`TypedJSONResponse` SHALL apply `encode_with_meta`, default to header mode, and omit the meta header when meta is empty. Importing `webcompy_server.contrib` without Starlette SHALL raise `ImportError` (`webcompy_server` eagerly imports ASGI routing which depends on Starlette); `encode_with_meta` in `webcompy.hydration` SHALL require no web framework.

#### Scenario: [API] Returning a typed response

- **WHEN** an endpoint returns `TypedJSONResponse(record)`
- **THEN** the response SHALL carry meta in header mode by default
- **AND** `encode_with_meta` SHALL import without Starlette, while importing `webcompy_server` or `webcompy_server.contrib` without Starlette SHALL raise `ImportError`
