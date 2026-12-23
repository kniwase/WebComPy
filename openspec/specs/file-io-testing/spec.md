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

### Requirement: extract_files delegation verification [TEST-FILEIO-003]

- **Traces**: `REQ-FILEIO-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; provisioned `FakeFilePort` drop/input/staged events, unprovisioned scope, `ServerFilePort` (`noop=True`)
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `extract_files` delegates to `FakeFilePort` and returns matching `LocalFile` wrappers, while unprovisioned and `noop` ports return `[]`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `extract_files` runs against `FakeFilePort`, an unprovisioned scope, and `ServerFilePort`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: matches_accept token verification [TEST-FILEIO-004]

- **Traces**: `REQ-FILEIO-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `.ext` case-insensitive, `type/*` wildcard, `*/*`, exact MIME with `;` parameter stripping, empty/whitespace `accept`, mismatch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `.CSV`, `image/*`, `application/pdf; charset=binary`, `*/*`, and empty/whitespace `accept` return `True`; non-matching MIME/extensions return `False`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `matches_accept` is called across extension, wildcard, parameterized MIME, empty, and mismatching inputs
- **THEN** every boolean result SHALL hold with exact equality

### Requirement: download helper delegation verification [TEST-FILEIO-005]

- **Traces**: `REQ-FILEIO-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `download_bytes` with `BufferLike`, `download_text` UTF-8 encoding, unprovisioned scope, `ServerDownloadPort` (`noop=True`)
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FakeDownloadPort.downloads` records exact `DownloadRecord(filename, data, mime_type)` entries with UTF-8 encoded text; unprovisioned and `noop` ports perform zero I/O without raising.

#### Scenario: Traced requirement 005 holds

- **WHEN** `download_bytes` and `download_text` run against `FakeDownloadPort`, an unprovisioned scope, and `ServerDownloadPort`
- **THEN** every stated pass criterion SHALL hold with exact equality
