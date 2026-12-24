## MODIFIED Requirements

### Requirement: TransferPayload serialization shall use the codec engine [REQ-HYDRATE-006]

- **Boundary**: `contract`

Serialization SHALL codec-encode async-result data, fetch bodies, and signal values using `transfer-codec` rules, and deserialization SHALL decode them after parsing. Plain JSON-native values including `None` SHALL pass through untagged and round-trip intact; only unencodable values that fail the codec SHALL be dropped with a warning.

#### Scenario: [Contract] AsyncResult data with datetime is transferred correctly

- **WHEN** an async result resolves to a value containing a `datetime` during server rendering
- **AND** the payload is serialized
- **THEN** the datetime SHALL be encoded as `{"__webcompy_type__": "datetime", "__webcompy_value__": "<isoformat>"}`
- **AND** the deserialized value SHALL equal the original `datetime`

#### Scenario: [Contract] AsyncResult data with a dataclass is transferred correctly

- **WHEN** an async result resolves to a dataclass instance during server rendering
- **AND** the payload is serialized
- **THEN** the dataclass SHALL be encoded with its module, class name, and field values
- **AND** the deserialized value SHALL equal the original dataclass instance

#### Scenario: [Contract] Non-serializable value failing the codec is dropped

- **WHEN** an async result resolves to a value the codec cannot encode
- **AND** the payload is serialized
- **THEN** the entry SHALL be dropped from the payload
- **AND** a warning SHALL be logged

#### Scenario: [Contract] Backward compatibility with plain JSON AsyncResult data

- **WHEN** an async result resolves to a plain JSON-native value such as `{"name": "Alice"}`
- **AND** the payload is serialized
- **THEN** the value SHALL pass through the codec unchanged with no type tags added
- **AND** the encoded output SHALL be identical to plain `json.dumps` output

#### Scenario: [Contract] None values are preserved across fetches, async_results, and signals

- **WHEN** a fetch body, async result data, or signal value equals `None` and the payload is serialized and deserialized
- **THEN** every entry SHALL remain present with value `None` and no encoding-failure warning SHALL be logged
