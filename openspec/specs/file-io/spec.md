# file-io Specification

## Purpose

Defines the public `webcompy.files` namespace for local-first binary I/O: `LocalFile` (uniform metadata, async byte/text readers, `File.slice()` chunked streaming, and in-memory factories), `use_blob_url` (reactive `blob:` Object URL lifecycle management with deferred macro-task revocation and deterministic unmount cleanup), `extract_files`, `matches_accept`, `download_bytes`, and `download_text`.

## Requirements

### Requirement: LocalFile shall provide uniform metadata, async readers, chunked streaming, and in-memory factories

`webcompy.files` SHALL export `LocalFile` exposing synchronous properties `name: str`, `size: int`, `mime_type: str`, and `last_modified: int` (epoch milliseconds), along with `async read_bytes(self) -> bytes`, `async read_text(self, encoding: str = "utf-8", errors: str = "strict") -> str`, and `read_chunks(self, chunk_size: int = 1024 * 1024) -> AsyncIterator[bytes]`. Calling `read_chunks()` with `chunk_size <= 0` SHALL raise `ValueError`. Browser-backed `LocalFile` instances SHALL implement `read_chunks()` incrementally via `File.slice(offset, end).arrayBuffer()` so the full file is not materialized at once. `LocalFile.from_bytes(name, data, *, mime_type="application/octet-stream", last_modified=0)` and `LocalFile.from_text(name, text, *, mime_type="text/plain;charset=utf-8", encoding="utf-8", last_modified=0)` SHALL construct in-memory `LocalFile` instances usable in browserless unit tests.

#### Scenario: Streaming a LocalFile in fixed-size chunks reassembles exact bytes
- **WHEN** `f = LocalFile.from_bytes("sample.bin", b"abcdefghij", mime_type="application/octet-stream")` is iterated via `[chunk async for chunk in f.read_chunks(chunk_size=4)]`
- **THEN** the chunks SHALL equal `[b"abcd", b"efgh", b"ij"]` and `f.size` SHALL equal `10`

#### Scenario: Invalid chunk size is rejected
- **WHEN** `f.read_chunks(chunk_size=0)` or `f.read_chunks(chunk_size=-1)` is iterated
- **THEN** `ValueError` SHALL be raised

### Requirement: use_blob_url shall manage reactive Object URL lifecycles without memory leaks

`webcompy.files` SHALL export `use_blob_url[B: BufferLike | None](source: SignalBase[B], mime_type: str = "application/octet-stream") -> ReadonlySignal[str | None]`. When `source.value` is `None` or the resolved `BlobUrlPort` has `noop == True`, the returned `ReadonlySignal` SHALL hold `None` and SHALL NOT participate in SSR hydration state transfer. When `source.value` is a `bytes`, `bytearray`, or `memoryview` buffer (including empty `b""`), `use_blob_url` SHALL mint an Object URL via `BlobUrlPort.create_object_url`, update the `ReadonlySignal` to the new URL first, and schedule revocation of any superseded URL on the next macro-task via `HostPort.schedule_macro_task` while tracking pending revocations. When the owning component is destroyed (`on_before_destroy`), `use_blob_url` SHALL detach its reactive listener on `source` and synchronously revoke both the active URL and all pending unrevoked URLs so subsequent updates to `source` SHALL NOT mint new URLs.

#### Scenario: Updating source mints a new URL and revokes the previous URL without leaking on destroy
- **WHEN** a component with `url = use_blob_url(data_sig, "image/png")` updates `data_sig.value` from `b"img1"` to `b"img2"`, is subsequently unmounted, and `data_sig.value` is later updated to `b"img3"`
- **THEN** `url.value` SHALL transition to a distinct Object URL for `b"img2"`, the Object URL for `b"img1"` SHALL be revoked after the update, upon component destruction `blob_url_port.active_urls` SHALL be empty, and the post-unmount `b"img3"` update SHALL NOT mint any new Object URL

#### Scenario: SSR degradation returns None without side effects
- **WHEN** `use_blob_url(data_sig, "image/png")` executes under `ServerRenderContext` (`ServerBlobUrlPort.noop == True`)
- **THEN** the returned `ReadonlySignal.value` SHALL be `None` even when `data_sig.value` is non-null bytes

### Requirement: webcompy.files shall provide extract_files, matches_accept, download_bytes, and download_text helpers

`webcompy.files` SHALL export `extract_files(event: DOMEvent) -> list[LocalFile]` (delegating to the active `FilePort`, returning `[]` when no non-noop `FilePort` is available), `matches_accept(file: LocalFile, accept: str) -> bool` (evaluating comma-separated `.ext`, `type/*`, and `type/subtype` HTML `accept` tokens case-insensitively while stripping MIME parameters and returning `True` when `accept` is empty or whitespace), `download_bytes(data: BufferLike, filename: str, *, mime_type: str = "application/octet-stream") -> None`, and `download_text(text: str, filename: str, *, mime_type: str = "text/plain;charset=utf-8") -> None` (delegating to the active `DownloadPort`, acting as a safe no-op during SSR).

#### Scenario: matches_accept validates extensions, wildcard MIME types, and exact MIME types
- **WHEN** `matches_accept(file, ".CSV, image/*, application/pdf")` is evaluated
- **THEN** files named `"DATA.csv"` (any MIME), files with `mime_type="image/png"`, and files with `mime_type="application/pdf; charset=binary"` SHALL return `True`, while `"notes.txt"` (`text/plain`) SHALL return `False`
