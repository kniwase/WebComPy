# Spec Delta

## ADDED Requirements

### Requirement: serialize_payload shall support optional gzip compression [REQ-COMPRESS-001]

- **Boundary**: `contract`

`serialize_payload(payload, compression_threshold=1024)` SHALL zlib-compress only when the UTF-8 JSON byte length exceeds the threshold, base64-encoding the bytes in `{"__webcompy_compressed__": true, "__webcompy_transfer_version__": <version>, "data": "<base64>"}`. At/below the threshold, or for `None`/`<=0`, output SHALL be uncompressed JSON with no envelope.

#### Scenario: [Contract] Payload above threshold is compressed

- **WHEN** `serialize_payload(payload, compression_threshold=1024)` is called
- **AND** the serialized JSON exceeds 1024 bytes
- **THEN** the output SHALL be the compression envelope with `"__webcompy_compressed__": true`
- **AND** the `"data"` field SHALL contain the base64-encoded zlib-compressed JSON

#### Scenario: [Contract] Payload below threshold is not compressed

- **WHEN** `serialize_payload(payload, compression_threshold=1024)` is called
- **AND** the serialized JSON is 500 bytes
- **THEN** the output SHALL be the uncompressed JSON (no envelope)
- **AND** no `"__webcompy_compressed__"` key SHALL be present

#### Scenario: [Contract] Compression disabled by threshold=None

- **WHEN** `serialize_payload(payload, compression_threshold=None)` is called
- **THEN** the output SHALL be uncompressed regardless of payload size

#### Scenario: [Contract] Compression disabled by threshold=0

- **WHEN** `serialize_payload(payload, compression_threshold=0)` is called
- **THEN** the output SHALL be uncompressed regardless of payload size

### Requirement: deserialize_payload shall detect and decompress compressed payloads [REQ-COMPRESS-002]

- **Boundary**: `contract`

`deserialize_payload(text)` SHALL HTML-unescape and JSON-parse `text`. Only when `__webcompy_compressed__` is `true` SHALL it base64-decode `data`, `zlib.decompress` the bytes, UTF-8-decode, and JSON-parse the inner object. Absent/`false` SHALL use the uncompressed path; invalid compressed data SHALL return `None`.

#### Scenario: [Contract] Deserializing a compressed payload

- **WHEN** `deserialize_payload(text)` receives a JSON string containing `"__webcompy_compressed__": true`
- **THEN** the `"data"` field SHALL be base64-decoded and zlib-decompressed
- **AND** the decompressed JSON SHALL be parsed and the resulting `TransferPayload` SHALL be returned

#### Scenario: [Contract] Deserializing an uncompressed payload (backward compatibility)

- **WHEN** `deserialize_payload(text)` receives a JSON string without `"__webcompy_compressed__"`
- **THEN** the JSON SHALL be processed on the uncompressed path
- **AND** the resulting payload fields SHALL equal the parsed JSON fields

### Requirement: Compression shall use only stdlib modules [REQ-COMPRESS-003]

- **Boundary**: `contract`

Compression and decompression SHALL use only stdlib `zlib`, `base64`, and `json`, and SHALL require no third-party compression library. The codec SHALL run in CPython server rendering and Direct Pyodide browser hydration.

#### Scenario: [Contract] No third-party compression dependency

- **WHEN** payload serialization and deserialization run
- **THEN** only stdlib modules (`zlib`, `base64`, `json`) SHALL be used for compression
- **AND** no third-party compression import SHALL be required

### Requirement: The compression envelope shall preserve the transfer version [REQ-COMPRESS-004]

- **Boundary**: `contract`

The envelope SHALL contain `__webcompy_transfer_version__` beside `__webcompy_compressed__` and `data`, equal to the payload version at serialization. The envelope value SHALL be informational only; the decompressed inner JSON version SHALL govern, including when the two values differ.

#### Scenario: [Contract] Envelope contains version field

- **WHEN** a compressed payload is produced
- **THEN** the envelope SHALL contain `"__webcompy_transfer_version__"` equal to the payload version
- **AND** the inner JSON SHALL contain the same version

#### Scenario: [Contract] Inner version is authoritative on mismatch

- **WHEN** the envelope's `"__webcompy_transfer_version__"` differs from the decompressed JSON's version
- **THEN** the inner version SHALL be treated as authoritative
- **AND** the envelope version SHALL be treated as informational only

### Requirement: SSR/SSG shall read compression_threshold from WebComPyAppConfig [REQ-COMPRESS-005]

- **Boundary**: `contract`

SSR/SSG serialization SHALL use `compression_threshold` from `WebComPyAppConfig` (default `1024`). `None` or `<=0` in config SHALL disable compression for the entire SSR/SSG output, so no compression envelope SHALL be emitted.

#### Scenario: [Contract] Default config applies default threshold

- **WHEN** a developer uses `WebComPyAppConfig()` with no `compression_threshold` argument
- **AND** SSR/SSG serializes a hydration payload whose JSON exceeds 1024 bytes
- **THEN** the output SHALL contain the compression envelope

#### Scenario: [Contract] Config None disables SSR/SSG compression

- **WHEN** a developer uses `WebComPyAppConfig(compression_threshold=None)`
- **AND** SSR/SSG serializes a hydration payload whose JSON exceeds 1024 bytes
- **THEN** the output SHALL NOT contain a `__webcompy_compressed__` envelope

## REMOVED Requirements

### Requirement: serialize_payload shall support optional gzip compression

**Reason**: Refreshed as REQ-COMPRESS-001 with the exact threshold boundary, `<=0` disable, and verified zlib codec wording.
**Migration**: Replaced by REQ-COMPRESS-001 in the ADDED Requirements of this delta.

### Requirement: deserialize_payload shall detect and decompress compressed payloads

**Reason**: Refreshed as REQ-COMPRESS-002 with strict `true`-flag detection and invalid compressed data returning `None`.
**Migration**: Replaced by REQ-COMPRESS-002 in the ADDED Requirements of this delta.

### Requirement: Compression shall use only stdlib modules

**Reason**: Refreshed as REQ-COMPRESS-003 with Direct Pyodide wording and no private module path.
**Migration**: Replaced by REQ-COMPRESS-003 in the ADDED Requirements of this delta.

### Requirement: The compression envelope shall preserve the transfer version

**Reason**: Refreshed as REQ-COMPRESS-004 stating the envelope version is informational and the inner version governs.
**Migration**: Replaced by REQ-COMPRESS-004 in the ADDED Requirements of this delta.

### Requirement: SSR/SSG shall read compression_threshold from WebComPyAppConfig

**Reason**: Refreshed as REQ-COMPRESS-005 stating the config threshold as observable SSR/SSG output.
**Migration**: Replaced by REQ-COMPRESS-005 in the ADDED Requirements of this delta.
