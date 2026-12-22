# Spec Delta

## ADDED Requirements

### Requirement: The codec shall provide encode and decode functions for hydration data [REQ-CODEC-001]

- **Boundary**: `contract`

The codec SHALL provide `encode(value)` transforming a value recursively into a JSON-safe structure, and `decode(value)` reconstructing typed values recursively. Both SHALL be pure Python with no external dependencies, usable on CPython (server) and Pyodide (browser). Encoded output SHALL be JSON-serializable.

#### Scenario: [Contract] Encoding a plain JSON-native value

- **WHEN** `encode(42)` is called
- **THEN** the result SHALL be `42` with no type tag

#### Scenario: [Contract] Encoding a nested structure with mixed types

- **WHEN** `encode({"name": "Alice", "created": datetime(2026, 7, 4), "tags": {"a", "b"}})` is called
- **THEN** `"name"` SHALL be a plain string AND `"created"` and `"tags"` SHALL each be a type-tagged dict

#### Scenario: [Contract] Decoding a type-tagged structure

- **WHEN** `decode({"name": "Alice", "created": {"__webcompy_type__": "datetime", "__webcompy_value__": "2026-07-04T00:00:00"}})` is called
- **THEN** the result SHALL be `{"name": "Alice", "created": datetime(2026, 7, 4)}` with `created` as a `datetime` instance

#### Scenario: [Contract] Round-trip encode then decode preserves value

- **WHEN** a value containing `datetime`, `set`, enum, and dataclass instances is encoded then decoded
- **THEN** the decoded value SHALL equal the original value with the same types and data

#### Scenario: [Contract] Encoding an unsupported value returns None with a warning

- **WHEN** `encode(value)` is called with a value matching no built-in or registered handler
- **THEN** the result SHALL be `None` AND a warning SHALL be logged stating the value cannot be encoded

#### Scenario: [Contract] Decoding an unknown type tag returns None with a warning

- **WHEN** `decode({"__webcompy_type__": "nonexistent", "__webcompy_value__": "x"})` is called
- **THEN** the result SHALL be `None` AND a warning SHALL be logged naming the unknown type

### Requirement: Type tags shall use the reserved __webcompy_ key prefix [REQ-CODEC-002]

- **Boundary**: `contract`

Every type-tagged dict SHALL contain exactly `__webcompy_type__` (a type-name string) and `__webcompy_value__` (the payload). The `__webcompy_` prefix SHALL be reserved. `decode` SHALL treat a dict as a type tag if and only if it contains `__webcompy_type__`; any other dict SHALL decode as a plain dict.

#### Scenario: [Contract] Type-tagged dict structure

- **WHEN** `encode(datetime(2026, 7, 4))` is called
- **THEN** the result SHALL be `{"__webcompy_type__": "datetime", "__webcompy_value__": "2026-07-04T00:00:00"}`

#### Scenario: [Contract] User dict without reserved key is not treated as type tag

- **WHEN** `decode({"name": "Alice", "age": 30})` is called
- **THEN** the result SHALL be `{"name": "Alice", "age": 30}` decoded as a plain dict

#### Scenario: [Contract] Reserved key violation emits a warning

- **WHEN** `encode({"__webcompy_type__": "custom", "data": 123})` is called with user data containing the reserved key
- **THEN** a warning SHALL be logged about the reserved key AND the dict SHALL encode as a plain dict with the reserved key intact
- **AND** decoding that payload SHALL return `None` with an unknown-type-tag warning

### Requirement: Layer 1 built-in encoders shall cover common standard-library types [REQ-CODEC-003]

- **Boundary**: `contract`

Built-in handlers SHALL cover `datetime.datetime`, `datetime.date`, `datetime.time`, `set`, `frozenset`, `enum.Enum`, `bytes`, `decimal.Decimal`, `tuple`, `pathlib.Path`, `uuid.UUID`, and dataclass instances. Each handler SHALL emit a type-tagged dict that `decode` reconstructs to an equal value of the original type.

#### Scenario: [Contract] Encoding datetime

- **WHEN** `encode(datetime(2026, 7, 4, 12, 0, tzinfo=timezone.utc))` is called
- **THEN** the type tag SHALL be `"datetime"` with the ISO-format string AND `decode` of the result SHALL reconstruct an equal `datetime` with the same `tzinfo`

#### Scenario: [Contract] Encoding set

- **WHEN** `encode({1, 2, 3})` is called
- **THEN** the type tag SHALL be `"set"` with a list payload AND `decode` of the result SHALL reconstruct a `set` equal to `{1, 2, 3}`

#### Scenario: [Contract] Encoding enum

- **WHEN** `encode(MyEnum.ACTIVE)` is called for an enum class in another module
- **THEN** the type tag SHALL be `"enum"` with module name, class name, and member value AND `decode` SHALL reconstruct the `MyEnum.ACTIVE` member

#### Scenario: [Contract] Encoding a dataclass instance

- **WHEN** `encode(UserProfile(name="Alice", age=30))` is called for a dataclass in another module
- **THEN** the type tag SHALL be `"dataclass"` with module name, class name, and a field dict whose values are encoded recursively via `dataclasses.fields()` (not `dataclasses.asdict()`)
- **AND** `decode` of the result SHALL reconstruct an equal `UserProfile` instance from the decoded fields

#### Scenario: [Contract] Encoding a nested dataclass preserves type fidelity

- **WHEN** `encode(User(name="Alice", address=Address(city="NYC")))` is called where both are dataclasses
- **THEN** the `address` field SHALL be a type-tagged dataclass dict, not a plain dict AND `decode` of the result SHALL reconstruct `address` as an `Address` instance

#### Scenario: [Contract] Encoding bytes

- **WHEN** `encode(b"hello")` is called
- **THEN** the type tag SHALL be `"bytes"` with value `"aGVsbG8="` AND `decode` of the result SHALL reconstruct `b"hello"`

#### Scenario: [Contract] Encoding Decimal

- **WHEN** `encode(Decimal("3.14159"))` is called
- **THEN** the type tag SHALL be `"decimal"` with value `"3.14159"` AND `decode` of the result SHALL reconstruct `Decimal("3.14159")`

#### Scenario: [Contract] Encoding tuple

- **WHEN** `encode((1, 2, 3))` is called
- **THEN** the type tag SHALL be `"tuple"` with value `[1, 2, 3]` AND `decode` of the result SHALL reconstruct `(1, 2, 3)` as a `tuple`, not a `list`

### Requirement: The codec shall support a pluggable type-handler registry (Layer 2) [REQ-CODEC-004]

- **Boundary**: `contract`

`register_type_handler(cls, encoder, decoder)` SHALL register a handler checked before built-ins during `encode`. The codec SHALL tag the encoder result with the class qualified name (`{module}.{qualname}`); during `decode` it SHALL pass only the inner payload to the decoder. Handlers SHALL apply to both server and browser runs of the same app code.

#### Scenario: [Contract] Registering and using a custom type handler

- **WHEN** `register_type_handler(MyClass, my_encoder, my_decoder)` is called at import time AND `encode(MyClass(...))` is called
- **THEN** `my_encoder` SHALL produce the inner payload wrapped in the type-tagged dict AND `decode` SHALL invoke `my_decoder` with only that payload to reconstruct the `MyClass` instance

#### Scenario: [Contract] Layer 2 handler takes precedence over Layer 1

- **WHEN** a handler for `datetime.datetime` is registered AND `encode(some_datetime)` is called
- **THEN** the registered handler SHALL be used instead of the built-in `datetime` encoder

#### Scenario: [Contract] Registered encoder failure returns None with an error log

- **WHEN** a registered encoder raises during `encode(value)`
- **THEN** `encode` SHALL return `None` AND log the failure as an error AND SHALL NOT propagate the exception

#### Scenario: [Contract] Registered decoder failure returns None with an error log

- **WHEN** a registered decoder raises during `decode(tagged_value)`
- **THEN** `decode` SHALL return `None` AND log the failure as an error AND SHALL NOT propagate the exception

### Requirement: The codec shall detect and handle circular references [REQ-CODEC-005]

- **Boundary**: `contract`

`encode` SHALL track the objects in the current ancestor chain. When an object already in that chain is encountered again, `encode` SHALL log a warning, replace that value with `None`, and preserve its key or element position in the parent structure.

#### Scenario: [Contract] Circular reference is dropped with warning

- **WHEN** `encode` encounters a dict containing a reference to itself, directly or transitively
- **THEN** a warning SHALL be logged stating a circular reference was detected and dropped AND the circular value SHALL be `None` in the encoded output with its key preserved

#### Scenario: [Contract] Self-referential list element becomes None

- **WHEN** `encode([1, 2, lst])` is called where `lst` is the list being encoded
- **THEN** the result SHALL be `[1, 2, None]` with the self-reference replaced by `None`

### Requirement: The codec shall be backward-compatible with plain JSON values [REQ-CODEC-006]

- **Boundary**: `contract`

JSON-native values (`str`, `int`, `float`, `bool`, `None`, `list`, and dicts without type tags) SHALL pass through `encode` and `decode` unchanged. No type tags SHALL be added to such values, and no type reconstruction SHALL be attempted for untagged structures.

#### Scenario: [Contract] Plain dict passes through unchanged

- **WHEN** `encode({"key": "value", "count": 42})` is called
- **THEN** the result SHALL be `{"key": "value", "count": 42}` with no type tags added

#### Scenario: [Contract] Untagged payload without type tags decodes unchanged

- **WHEN** `decode({"async_results": {"cid": {"state": "success", "data": {"name": "Alice"}}}})` is called
- **THEN** the structure SHALL be returned as-is with no type reconstruction

## REMOVED Requirements

### Requirement: The codec shall provide encode and decode functions for hydration data
**Reason**: Replaced by refreshed `REQ-CODEC-001` with a Boundary declaration, `[Contract]` scenarios, a body under 400 chars, the public surface stated without a private module path, and specified `None`-with-warning results for unsupported values and unknown type tags.
**Migration**: See `REQ-CODEC-001` in ADDED Requirements above.

### Requirement: Type tags shall use the reserved __webcompy_ key prefix
**Reason**: Replaced by refreshed `REQ-CODEC-002` with a Boundary declaration, `[Contract]` scenarios, and a body under 400 chars.
**Migration**: See `REQ-CODEC-002` in ADDED Requirements above.

### Requirement: Layer 1 built-in encoders shall cover common standard-library types
**Reason**: Replaced by refreshed `REQ-CODEC-003` with a Boundary declaration, `[Contract]` scenarios, and shortened per-type assertions.
**Migration**: See `REQ-CODEC-003` in ADDED Requirements above.

### Requirement: The codec shall support a pluggable type-handler registry (Layer 2)
**Reason**: Replaced by refreshed `REQ-CODEC-004` with a Boundary declaration, `[Contract]` scenarios, a body under 400 chars, and specified `None`-with-error-log results when a registered encoder or decoder raises.
**Migration**: See `REQ-CODEC-004` in ADDED Requirements above.

### Requirement: The codec shall detect and handle circular references
**Reason**: Replaced by refreshed `REQ-CODEC-005` with a Boundary declaration, `[Contract]` scenarios, and key and element-position preservation stated in the body.
**Migration**: See `REQ-CODEC-005` in ADDED Requirements above.

### Requirement: The codec shall be backward-compatible with plain JSON values
**Reason**: Replaced by refreshed `REQ-CODEC-006` with a Boundary declaration, `[Contract]` scenarios, a body under 400 chars, and the untagged-payload scenario renamed without a version qualifier.
**Migration**: See `REQ-CODEC-006` in ADDED Requirements above.
