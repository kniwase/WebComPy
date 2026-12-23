# Delta for hydration-data-transfer

## MODIFIED Requirements

### Requirement: TransferPayload serialization shall use the codec engine [REQ-HYDRATE-006]

- **Boundary**: `contract`

Serialization SHALL codec-encode async-result data, fetch bodies, and signal values using `transfer-codec` rules, and deserialization SHALL decode them after parsing. Non-`None` plain JSON-native values SHALL pass through untagged; unencodable values—and in `v0.0.20` `None` `async_results` / `signals` values—SHALL be dropped with a warning.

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

- **WHEN** an async result resolves to a value the codec cannot encode (or `None` in `v0.0.20` async_results/signals serialization)
- **AND** the payload is serialized
- **THEN** the entry SHALL be dropped from the payload
- **AND** a warning SHALL be logged

#### Scenario: [Contract] Backward compatibility with plain JSON AsyncResult data

- **WHEN** an async result resolves to a plain JSON-native value such as `{"name": "Alice"}`
- **AND** the payload is serialized
- **THEN** the value SHALL pass through the codec unchanged with no type tags added
- **AND** the encoded output SHALL be identical to plain `json.dumps` output

### Requirement: ServerFetchPort shall cache self-site responses [REQ-HYDRATE-007]

- **Boundary**: `contract`

Server-side self-site fetches SHALL cache responses keyed by resolved post-`base_url` path (and method/SHA-256 body hash for non-GET), also retaining binary responses per `Accept` header in the port cache while `REQ-HYDRATE-008` excludes binary entries from SSR transfer. External URLs SHALL NOT cache, and `clear_cache()` SHALL empty all caches.

#### Scenario: [Contract] Self-site GET response is cached

- **WHEN** a self-site GET fetch for `"/api/data"` is called for the first time
- **THEN** a network request SHALL be made
- **AND** an identical second fetch SHALL return the same response

#### Scenario: [Contract] Self-site GET cache hit

- **WHEN** the same self-site GET fetch is called a second time
- **THEN** the cached response SHALL be returned
- **AND** no network request SHALL be made

#### Scenario: [Contract] External URL is not cached

- **WHEN** an external fetch for `"https://example.com/foo"` is called twice
- **THEN** the second call SHALL make a new network request

#### Scenario: [Contract] clear_cache empties the response cache

- **WHEN** `clear_cache()` is called after a self-site response was cached
- **THEN** the next fetch for that URL SHALL miss the cache and make a network request
