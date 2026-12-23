# Delta for file-io-testing

## REMOVED Requirements

### Requirement: file helper delegation and accept matching verification [TEST-FILEIO-003]
**Reason**: Paired `REQ-FILEIO-003` split into `REQ-FILEIO-003`, `REQ-FILEIO-004`, and `REQ-FILEIO-005`.
**Migration**: Replaced by `TEST-FILEIO-003`, `TEST-FILEIO-004`, and `TEST-FILEIO-005`.

## ADDED Requirements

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
