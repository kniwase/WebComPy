# file-io Specification

## Purpose

Defines the public `webcompy.files` namespace for local-first binary I/O: `LocalFile` (uniform metadata, async byte/text readers, `File.slice()` chunked streaming, and in-memory factories), `use_blob_url` (reactive `blob:` Object URL lifecycle management with deferred macro-task revocation and deterministic unmount cleanup), `extract_files`, `matches_accept`, `download_bytes`, and `download_text`.

## Requirements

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
