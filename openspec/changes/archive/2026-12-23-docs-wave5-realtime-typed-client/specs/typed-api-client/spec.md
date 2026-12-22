# Spec Delta

## ADDED Requirements

### Requirement: Schema-driven JSON deserialization [REQ-TAPI-001]

- **Boundary**: `api`

`from_json(cls, data, *, strict=False)` SHALL reconstruct nested dataclasses from plain JSON using annotations: `list[T]`, `dict[str, T]`, `Optional[T]`/`Union` (tried in declaration order), and top-level container/scalar targets. `datetime`/`date`/`time` SHALL parse ISO-8601 strings, `UUID` via `UUID(...)`, `Enum` by value. No class SHALL be resolved from wire data.

#### Scenario: [API] Flat dataclass reconstruction

- **WHEN** `from_json(User, {"id": 1, "name": "ada"})` is called for `User(id: int, name: str)`
- **THEN** a `User(id=1, name="ada")` instance SHALL be returned

#### Scenario: [API] Nested dataclass reconstruction

- **WHEN** `from_json(Team, {"name": "core", "members": [{"id": 1, "name": "ada"}]})` is called
- **THEN** the result SHALL be a `Team` whose `members[0]` is a `User` instance, not a `dict`

#### Scenario: [API] Optional and Union fields

- **WHEN** a field is annotated `Team | None` and the value is `None`
- **THEN** the result SHALL be `None`
- **AND** when the value is an object, it SHALL be reconstructed as `Team`

#### Scenario: [API] Top-level container and scalar targets

- **WHEN** `from_json(list[User], [{"id": 1, "name": "ada"}])` is called
- **THEN** a `list[User]` result SHALL be returned
- **AND** `from_json(datetime, "2026-08-05T12:34:56")` SHALL return a `datetime` instance
- **AND** scalar targets SHALL be validated with the same rules as dataclass fields

#### Scenario: [API] ISO datetime coercion from annotation

- **WHEN** a field is annotated `created_at: datetime` and the value is `"2026-08-05T12:34:56"`
- **THEN** the field SHALL equal `datetime.fromisoformat("2026-08-05T12:34:56")`
- **AND** no wire metadata SHALL be required for this coercion

#### Scenario: [API] UUID and Enum coercion

- **WHEN** fields are annotated `id: UUID` and `role: Role` (an `Enum`) with values `"123e4567-..."` and `"admin"`
- **THEN** the fields SHALL be a `UUID` instance and the `Role.ADMIN` member

#### Scenario: [API] Deserialization raises on schema mismatch

- **WHEN** a declared field is missing or a value cannot be coerced to its annotation
- **THEN** an error SHALL be raised naming the field and the expected type

#### Scenario: [API] InitVar fields are known but ignored

- **WHEN** a dataclass declares an `InitVar` field, present or absent in the data
- **THEN** the field SHALL be skipped and never coerced
- **AND** in strict mode the field SHALL NOT be rejected as unknown

### Requirement: Lenient and strict validation modes [REQ-TAPI-002]

- **Boundary**: `api`

`from_json` SHALL default to `strict=False`: unknown keys SHALL be ignored, so additive API changes stay compatible. With `strict=True`, unknown keys SHALL be rejected at every nesting level. Missing required fields and uncoercible values SHALL raise in both modes, naming the field and expected type.

#### Scenario: [API] Unknown keys ignored by default

- **WHEN** `from_json(User, {"id": 1, "name": "ada", "new_field": 42})` is called with default strictness
- **THEN** reconstruction SHALL succeed and `new_field` SHALL be ignored

#### Scenario: [API] Unknown keys rejected in strict mode

- **WHEN** `from_json(User, {"id": 1, "name": "ada", "new_field": 42}, strict=True)` is called
- **THEN** an error SHALL be raised naming `new_field`

### Requirement: Typed requests on HttpClient via response_type [REQ-TAPI-003]

- **Boundary**: `api`

HttpClient verb methods SHALL accept keyword-only `response_type`. Omitted/`None`, the method SHALL return `Response`. Given, it SHALL check status first, parse the body, and return `from_json(response_type, body)` through `FetchPort`, preserving SSR/SSG in-process fetch and hydration caching. Overloads SHALL infer `Response` or `T`; JSON/schema failures SHALL raise `TypedResponseError`.

#### Scenario: [API] Untyped call returns Response (backward compatible)

- **WHEN** `await HttpClient.get("/api/health")` is called without `response_type`
- **THEN** a `Response` instance SHALL be returned as before this change

#### Scenario: [API] Typed call returns a reconstructed dataclass

- **WHEN** `await HttpClient.get("/api/users/1", response_type=User)` returns `{"id": 1, "name": "ada"}`
- **THEN** the result SHALL be a `User` instance
- **AND** static type checkers SHALL infer the result type as `User`

#### Scenario: [API] Typed call returning a top-level list

- **WHEN** `await HttpClient.get("/api/users", response_type=list[User])` returns a bare JSON array
- **THEN** the result SHALL be a `list[User]` with dataclass instances
- **AND** static type checkers SHALL infer the result type as `list[User]`

#### Scenario: [API] Typed call against an existing unmodified JSON API

- **WHEN** `response_type` is used against an API returning plain JSON with no framework metadata
- **THEN** deserialization SHALL succeed using schema-driven coercion alone

#### Scenario: [API] Typed fetch during SSR uses the in-process path

- **WHEN** a component performs a typed self-site fetch during SSR against a mounted endpoint
- **THEN** the request SHALL be dispatched via the ASGI transport with no network I/O
- **AND** the raw response SHALL be recorded in the hydration transfer cache as with any self-site fetch

#### Scenario: [API] Deserialization errors participate in the error pipeline

- **WHEN** a typed fetch raises a schema-mismatch error during setup or rendering inside an `ErrorBoundary`
- **THEN** the boundary SHALL engage its fallback as for any descendant error
- **AND** during SSG, an uncontained deserialization error SHALL fail the build

### Requirement: Typed deserialization shall consume transfer metadata when present [REQ-TAPI-004]

- **Boundary**: `contract`

The `response_type` path and `from_json` SHALL consume metadata from the `__webcompy_transfer_meta__` body key or `X-WebComPy-Transfer-Meta` header; the body key SHALL win if both exist. Metadata SHALL apply at recorded paths before conversion, taking precedence (`bytes`, `set`, `tuple`, `Decimal`). Without metadata, conversion SHALL be schema-driven. `from_json` SHALL accept optional `meta`.

#### Scenario: [Contract] Bytes restoration via metadata

- **WHEN** a response body contains base64 text at a path recorded in metadata with type tag `bytes`
- **AND** the target field is annotated `bytes`
- **THEN** the reconstructed object SHALL contain the decoded `bytes` value

#### Scenario: [Contract] Set restoration via metadata

- **WHEN** a JSON array is recorded in metadata with type tag `set` for a field annotated `set[str]`
- **THEN** the reconstructed field SHALL be a Python `set`, not a `list`

#### Scenario: [Contract] Absent metadata behaves exactly as schema-driven

- **WHEN** a response carries neither `__webcompy_transfer_meta__` nor `X-WebComPy-Transfer-Meta`
- **THEN** deserialization SHALL behave exactly as specified by the schema-driven requirements

#### Scenario: [Contract] Body key takes precedence over header

- **WHEN** both `__webcompy_transfer_meta__` and `X-WebComPy-Transfer-Meta` are present
- **THEN** the body key metadata SHALL be used

#### Scenario: [Contract] Header-mode metadata with a top-level array or scalar body

- **WHEN** a response has a top-level array or scalar body and carries the `X-WebComPy-Transfer-Meta` header
- **THEN** metadata-driven restoration SHALL apply at the recorded paths
- **AND** paths SHALL be interpreted relative to the document root, the root value itself addressed by the empty path

### Requirement: Typed deserialization shall not require server cooperation [REQ-TAPI-005]

- **Boundary**: `api`

Typed deserialization SHALL work against any HTTP API returning plain JSON. No response metadata, custom header, or server-side framework integration SHALL be required for `response_type` deserialization.

#### Scenario: [API] Plain JSON endpoint

- **WHEN** an endpoint returns ordinary `application/json` with no framework headers or body keys
- **THEN** `response_type` deserialization SHALL succeed

### Requirement: Already-typed values shall pass through from_json unchanged [REQ-TAPI-006]

- **Boundary**: `api`

A value already an instance of its target type SHALL pass through `from_json` unchanged, without re-validation, including under `strict=True`. Strict rejection (unknown keys, missing required fields, mismatches) SHALL apply only to JSON-derived values. This SHALL cover values restored by transfer-metadata decoders before conversion.

#### Scenario: [API] Dataclass instance passes through in strict mode

- **WHEN** `from_json(User, user_instance, strict=True)` is called with an existing `User` instance
- **THEN** the same `user_instance` SHALL be returned unchanged

#### Scenario: [API] Nested instance field is preserved

- **WHEN** `from_json(Team, {"name": "core", "members": [user_instance]}, strict=True)` is called
- **THEN** the result SHALL contain the same `user_instance` at `members[0]`

#### Scenario: [API] Dict inputs remain strictly validated

- **WHEN** `from_json(User, {"id": 1, "name": "ada", "extra": true}, strict=True)` is called
- **THEN** a `TypeError` SHALL be raised for the unknown key `extra`

### Requirement: HttpClient form requests shall be routed through FetchPort [REQ-TAPI-007]

- **Boundary**: `contract`

`HttpClient` requests carrying `form_data` SHALL be encoded as `multipart/form-data` (RFC 7578 `str`/`bytes` fields) and dispatched through the injected `FetchPort` like JSON/raw requests. The encoded `Content-Type` with its boundary SHALL be set unless the caller supplies one. `form_element` SHALL stay browser-only; elsewhere it SHALL raise an error stating a browser environment is required.

#### Scenario: [Contract] Form submission works during SSR/SSG via self-site fetch

- **WHEN** a component running during server-side rendering calls `HttpClient.post("/api/submit", form_data={"a": "1"})`
- **THEN** the request SHALL be dispatched through the injected server-side fetch port as a multipart body
- **AND** the self-site target SHALL receive a well-formed `multipart/form-data` payload

#### Scenario: [Contract] Form submissions are fakable in unit tests

- **WHEN** a test injects a fake fetch port and calls `HttpClient.post(url, form_data={"name": "value", "blob": b"bytes"})`
- **THEN** the fake port SHALL observe the request with a multipart-encoded bytes body and the corresponding `Content-Type` header

#### Scenario: [Contract] Explicit Content-Type wins

- **WHEN** `HttpClient.post(url, headers={"Content-Type": "application/x-custom"}, form_data={"a": "1"})` is called
- **THEN** the outgoing request SHALL keep the caller-supplied `Content-Type` header

#### Scenario: [Contract] Non-browser use of form_element fails descriptively

- **WHEN** `HttpClient.request(..., form_element=ref)` runs outside a browser environment
- **THEN** it SHALL raise an error whose message states that `form_element` requires a browser environment

### Requirement: HttpClient shall preserve raw body and header fidelity through FetchPort [REQ-TAPI-008]

- **Boundary**: `contract`

`HttpClient.request` SHALL pass `body_data` to the injected `FetchPort` with its type preserved (`str` stays `str`, `bytes` stays `bytes`), without decoding or re-encoding. Header names and values SHALL pass through without percent-encoding, so caller-supplied and auto-generated `Content-Type` values containing `;` or `=` SHALL arrive unchanged.

#### Scenario: [Contract] Binary body_data is preserved as bytes

- **WHEN** `await HttpClient.post("/api/blob", body_data=b"\x00\x01\xff")` is called with a fake fetch port injected
- **THEN** the port SHALL observe `body == b"\x00\x01\xff"` (exact bytes, no decode)

#### Scenario: [Contract] Text body_data is preserved as str

- **WHEN** `await HttpClient.post("/api/text", body_data="hello")` is called
- **THEN** the port SHALL observe `body == "hello"` (exact str)

#### Scenario: [Contract] Non-UTF-8 bytes do not raise

- **WHEN** `await HttpClient.post("/api/blob", body_data=b"\xff\xfe")` is called with bytes that are not valid UTF-8
- **THEN** the request SHALL be dispatched without raising `UnicodeDecodeError` or `UnicodeError`

#### Scenario: [Contract] Caller Content-Type with semicolon is not mangled

- **WHEN** `await HttpClient.post("/api/submit", headers={"Content-Type": "multipart/form-data; boundary=custom"}, form_data={"a": "1"})` is called
- **THEN** the port SHALL observe `headers["Content-Type"] == "multipart/form-data; boundary=custom"` (no `%3B` or `%20`)

#### Scenario: [Contract] Charset Content-Type with semicolon is not mangled

- **WHEN** `await HttpClient.post("/api/json", headers={"Content-Type": "application/json; charset=utf-8"}, json={"a": 1})` is called
- **THEN** the port SHALL observe `headers["Content-Type"] == "application/json; charset=utf-8"` (explicit caller value wins and is not percent-encoded)

## REMOVED Requirements

### Requirement: Schema-driven JSON deserialization
**Reason**: Replaced by refreshed `REQ-TAPI-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-001` in ADDED Requirements above.

### Requirement: Lenient and strict validation modes
**Reason**: Replaced by refreshed `REQ-TAPI-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-002` in ADDED Requirements above.

### Requirement: Typed requests on HttpClient via response_type
**Reason**: Replaced by refreshed `REQ-TAPI-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-003` in ADDED Requirements above.

### Requirement: Typed deserialization shall consume transfer metadata when present
**Reason**: Replaced by refreshed `REQ-TAPI-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-004` in ADDED Requirements above.

### Requirement: Typed deserialization shall not require server cooperation
**Reason**: Replaced by refreshed `REQ-TAPI-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-005` in ADDED Requirements above.

### Requirement: Already-typed values shall pass through from_json unchanged
**Reason**: Replaced by refreshed `REQ-TAPI-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-006` in ADDED Requirements above.

### Requirement: HttpClient form requests shall be routed through FetchPort
**Reason**: Replaced by refreshed `REQ-TAPI-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-007` in ADDED Requirements above.

### Requirement: HttpClient shall preserve raw body and header fidelity through FetchPort
**Reason**: Replaced by refreshed `REQ-TAPI-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-TAPI-008` in ADDED Requirements above.
