# file-io-testing Specification

## Purpose

Verification specification for `file-io` requirements: each requirement traces exactly one `REQ-FILEIO-*` requirement to deterministic, environment-independent pass criteria using in-memory files and fake ports, without wall-clock thresholds.

## Requirements

### Requirement: LocalFile metadata and chunked reading verification [TEST-FILEIO-001]

- **Traces**: `REQ-FILEIO-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; in-memory `from_bytes`/`from_text` factories, metadata, whole-file bytes/text reads, chunk sizes with remainder and empty file, invalid chunk sizes `0` and `-1`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: metadata matches the source file, chunked reading yields exact bytes in order, and invalid chunk sizes raise immediately.

#### Scenario: Traced requirement 001 holds

- **WHEN** in-memory `LocalFile` instances are constructed and read in full and in chunks
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: use_blob_url Object URL lifecycle verification [TEST-FILEIO-002]

- **Traces**: `REQ-FILEIO-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `None` source, empty `b""` value, source update with deferred superseded revocation, destroy with pending revocation, post-destroy update, `noop` and unprovisioned `BlobUrlPort`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: blob URLs are created, tracked, and revoked per lifecycle, with immediate revocation when no host port is provisioned.

#### Scenario: Traced requirement 002 holds

- **WHEN** a component updates its source through `b"img1"` -> `b"img2"`, is destroyed, then updates to `b"img3"`, and the `None`/`noop`/unprovisioned cases run against fake ports
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: file helper delegation and accept matching verification [TEST-FILEIO-003]

- **Traces**: `REQ-FILEIO-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; provisioned and unprovisioned/`noop` `FilePort` extraction, `matches_accept` `.ext`/`type/*`/`*/*`/exact/parameter-stripped/empty cases, provisioned and unprovisioned/`noop` `DownloadPort` bytes and text downloads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: extraction and download helpers delegate to provisioned ports, degrade on the server, and accept matching follows the stated tokens.

#### Scenario: Traced requirement 003 holds

- **WHEN** the helpers run against fake `FilePort`/`DownloadPort` instances and against unprovisioned/`noop` ports, with the traced `matches_accept` inputs
- **THEN** every stated pass criterion SHALL hold with exact value equality
