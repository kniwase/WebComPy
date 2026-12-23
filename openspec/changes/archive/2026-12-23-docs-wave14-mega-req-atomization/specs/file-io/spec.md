# Delta for file-io

## REMOVED Requirements

### Requirement: webcompy.files shall provide extract_files, matches_accept, download_bytes, and download_text helpers [REQ-FILEIO-003]
**Reason**: Split three distinct public subsystems (`extract_files`/`FilePort`, `matches_accept`, and `download_*`/`DownloadPort`) into separate atomic requirements (`REQ-FILEIO-003`, `REQ-FILEIO-004`, `REQ-FILEIO-005`).
**Migration**: Replaced by `REQ-FILEIO-003`, `REQ-FILEIO-004`, and `REQ-FILEIO-005`.

## ADDED Requirements

### Requirement: extract_files extracts LocalFile wrappers via FilePort [REQ-FILEIO-003]

- **Boundary**: `api`

`webcompy.files` SHALL export `extract_files(event)` delegating to the injected `FilePort` (`FILE_PORT_KEY`) to extract `list[LocalFile]` from input change or drop events, returning `[]` when no port is provisioned or the port is `noop`.

#### Scenario: [API] extract_files delegates to FilePort and returns empty on noop

- **WHEN** `extract_files(event)` is called with a provisioned `FilePort` vs. an unprovisioned or `noop` port
- **THEN** the provisioned port SHALL yield extracted `LocalFile` items while unprovisioned and `noop` calls SHALL return `[]`

### Requirement: matches_accept classifies files against HTML accept strings [REQ-FILEIO-004]

- **Boundary**: `api`

`webcompy.files` SHALL export `matches_accept(file, accept)` matching comma-separated `.ext` suffixes, `type/*` wildcards, `*/*`, and exact MIME tokens (case-insensitively with `;` parameters stripped), returning `True` when `accept` is empty or whitespace-only.

#### Scenario: [API] matches_accept token matching

- **WHEN** `matches_accept(file, ".CSV, image/*, application/pdf")` is evaluated
- **THEN** `"DATA.csv"`, an `image/png` file, and a file with `mime_type="application/pdf; charset=binary"` SHALL return `True`, while `"notes.txt"` (`text/plain`) SHALL return `False`

### Requirement: download_bytes and download_text trigger downloads via DownloadPort [REQ-FILEIO-005]

- **Boundary**: `api`

`webcompy.files` SHALL export `download_bytes(data, filename, mime_type="application/octet-stream")` and `download_text(text, filename, mime_type="text/plain;charset=utf-8")` delegating to the injected `DownloadPort` (`DOWNLOAD_PORT_KEY`), performing no I/O when unprovisioned or `noop`.

#### Scenario: [API] download helpers delegate to DownloadPort and no-op on server

- **WHEN** `download_bytes` and `download_text` run with a provisioned `DownloadPort` vs. an unprovisioned or `noop` port
- **THEN** the provisioned port SHALL record the filename, bytes, and MIME type while unprovisioned/`noop` calls SHALL perform no I/O
