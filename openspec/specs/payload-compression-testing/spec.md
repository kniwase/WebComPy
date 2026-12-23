# payload-compression-testing Specification

## Purpose

Verification specification for `payload-compression`: each requirement traces exactly one `REQ-COMPRESS-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython with constructed payloads and in-process SSR serialization, without a real browser or network access.

## Requirements

### Requirement: threshold activation verification [TEST-COMPRESS-001]

- **Traces**: `REQ-COMPRESS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; below and equal threshold uncompressed, above-threshold envelope and payload equality, disabled threshold None zero negative
- **Pass-Criteria**: The traced behavior SHALL hold exactly: at threshold `1024`, lengths `500`/`1024` produce no envelope key, length `1025` produces a `true` envelope whose decoded `data` JSON equals the uncompressed JSON exactly; `None`/`0`/`-1` produce no envelope at `1025`.

#### Scenario: Traced requirement 001 holds

- **WHEN** payloads with uncompressed UTF-8 JSON lengths `500`, `1024`, and `1025` are serialized at threshold `1024`, and the `1025` payload is also serialized with thresholds `None`, `0`, and `-1`
- **THEN** envelope presence, the `true` flag, and the decoded JSON equality SHALL match the stated values exactly

### Requirement: decompression detection verification [TEST-COMPRESS-002]

- **Traces**: `REQ-COMPRESS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; compressed round-trip field equality, absent and false flag uncompressed path, invalid compressed envelope returns None
- **Pass-Criteria**: The traced behavior SHALL hold exactly: compressed round-trip fields (version, fetches, async results, signals, resources) equal the originals; absent/`false` flag payloads equal their parsed JSON; missing, non-string, invalid base64/zlib, or non-object compressed data returns `None`.

#### Scenario: Traced requirement 002 holds

- **WHEN** compressed, uncompressed, flag-`false`, and invalid compressed payloads are deserialized in-process
- **THEN** round-trip field equality, uncompressed-path field equality, and the `None` results SHALL match expectations exactly

### Requirement: stdlib-only codec verification [TEST-COMPRESS-003]

- **Traces**: `REQ-COMPRESS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; fresh CPython round-trip, stdlib-only decompression, no third-party brotli import
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a fresh CPython process, serialization and deserialization round-trip succeed, `data` decompresses to the inner JSON using only stdlib `zlib`/`base64`/`json`, and no `brotli` module appears in `sys.modules` after the round-trip.

#### Scenario: Traced requirement 003 holds

- **WHEN** a payload over the threshold is serialized and deserialized in a fresh CPython process
- **THEN** the round-trip result SHALL equal the original payload exactly and `brotli` SHALL be absent from `sys.modules`

### Requirement: envelope version verification [TEST-COMPRESS-004]

- **Traces**: `REQ-COMPRESS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; matching envelope and inner version 3, inner version authoritative on envelope mismatch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: envelope and inner `__webcompy_transfer_version__` both equal the serialized payload version (`3` for a default payload); with envelope version `999` and inner version `3`, deserialization returns version `3` exactly.

#### Scenario: Traced requirement 004 holds

- **WHEN** a default payload is compressed, and a hand-built envelope with version `999` wraps inner JSON at version `3`
- **THEN** both version fields of the produced envelope SHALL equal `3`, and the mismatched envelope SHALL deserialize to version `3` exactly

### Requirement: config threshold wiring verification [TEST-COMPRESS-005]

- **Traces**: `REQ-COMPRESS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default compression_threshold 1024, default config SSR envelope emission, None and zero config compression disabled
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebComPyAppConfig().compression_threshold` equals `1024`; the payload parsed from default-config SSR output over 1024 bytes contains the envelope, and payloads parsed from `compression_threshold=None` and `compression_threshold=0` SSR output contain no envelope.

#### Scenario: Traced requirement 005 holds

- **WHEN** SSR serialization runs in-process under default config, `compression_threshold=None`, and `compression_threshold=0` with a payload over 1024 bytes
- **THEN** the embedded payload SHALL contain the envelope only under the default config, with exact equality to `1024` for the default threshold
