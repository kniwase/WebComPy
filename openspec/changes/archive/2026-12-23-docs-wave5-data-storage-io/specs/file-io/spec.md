# Spec Delta

## ADDED Requirements

### Requirement: LocalFile shall provide uniform metadata, async readers, chunked streaming, and in-memory factories [REQ-FILEIO-001]

- **Boundary**: `api`

`webcompy.files` SHALL export `BufferLike` (`bytes | bytearray | memoryview`) and `LocalFile` exposing `name`, `size`, `mime_type`, `last_modified` (epoch ms), async `read_bytes`/`read_text`, and `read_chunks` (default 1 MiB; chunks SHALL NOT require materializing the whole file). `chunk_size <= 0` SHALL raise `ValueError`; `from_bytes`/`from_text` SHALL create in-memory instances.

#### Scenario: [API] Streaming reassembles exact bytes

- **WHEN** `LocalFile.from_bytes("sample.bin", b"abcdefghij")` is collected via `read_chunks(chunk_size=4)`
- **THEN** the chunks SHALL equal `[b"abcd", b"efgh", b"ij"]` and `size` SHALL equal `10`

#### Scenario: [API] Invalid chunk size is rejected

- **WHEN** `read_chunks(chunk_size=0)` (or `chunk_size=-1`) is called on a `LocalFile`
- **THEN** `ValueError` SHALL be raised

### Requirement: use_blob_url shall manage reactive Object URL lifecycles without memory leaks [REQ-FILEIO-002]

- **Boundary**: `api`

`use_blob_url(source)` SHALL return a readonly signal. Non-`None` `BufferLike` including `b""` SHALL mint a URL and schedule superseded revocation for the next macro-task (immediately if no host port is provisioned). On destroy, active/pending URLs SHALL be revoked synchronously; later updates SHALL mint none. `None`, a `noop`/unprovisioned port, or an outside-setup call SHALL yield `None`.

#### Scenario: [API] Source update supersedes URL and destroy revokes all

- **WHEN** a component's `use_blob_url` signal updates from `b"img1"` to `b"img2"`, the component is destroyed, and the source then updates to `b"img3"`
- **THEN** the `b"img2"` URL SHALL differ from the `b"img1"` URL, the `b"img1"` URL SHALL be revoked after the macro-task, no active URL SHALL remain after destroy, and the `b"img3"` update SHALL mint no URL

#### Scenario: [API] SSR noop port yields None

- **WHEN** `use_blob_url` runs with a `noop` `BlobUrlPort` and a non-`None` source
- **THEN** the returned signal SHALL be `None` and SHALL NOT enter hydration transfer

### Requirement: webcompy.files shall provide extract_files, matches_accept, download_bytes, and download_text helpers [REQ-FILEIO-003]

- **Boundary**: `api`

`webcompy.files` SHALL export `extract_files(event)` delegating to `FilePort` (`[]` if unprovisioned/`noop`); `matches_accept(file, accept)` matching `.ext`, `type/*`, `*/*`, and exact MIME tokens case-insensitively with parameters stripped (`True` if `accept` empty); and `download_bytes`/`download_text` delegating to `DownloadPort` (nothing if unprovisioned/`noop`).

#### Scenario: [API] matches_accept token matching

- **WHEN** `matches_accept(file, ".CSV, image/*, application/pdf")` is evaluated
- **THEN** `"DATA.csv"`, an `image/png` file, and a file with `mime_type="application/pdf; charset=binary"` SHALL return `True`, while `"notes.txt"` (`text/plain`) SHALL return `False`

## REMOVED Requirements

### Requirement: LocalFile shall provide uniform metadata, async readers, chunked streaming, and in-memory factories
**Reason**: Replaced by refreshed `REQ-FILEIO-001` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FILEIO-001` in ADDED Requirements above.

### Requirement: use_blob_url shall manage reactive Object URL lifecycles without memory leaks
**Reason**: Replaced by refreshed `REQ-FILEIO-002` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FILEIO-002` in ADDED Requirements above.

### Requirement: webcompy.files shall provide extract_files, matches_accept, download_bytes, and download_text helpers
**Reason**: Replaced by refreshed `REQ-FILEIO-003` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FILEIO-003` in ADDED Requirements above.
