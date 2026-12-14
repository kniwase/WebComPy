# Spec Delta

## ADDED Requirements

### Requirement: BlobUrlPort ABC shall abstract Object URL creation and revocation

`webcompy.ports` SHALL define `BlobUrlPort` with `noop: bool = False`, `create_object_url(self, data: bytes | bytearray | memoryview, mime_type: str = "application/octet-stream") -> str`, and `revoke_object_url(self, url: str) -> None` without importing components or signals. `BrowserBlobUrlPort` SHALL create a browser `Blob` and return `globalThis.URL.createObjectURL(blob)` in any live Emscripten main-thread or Web Worker runtime (`IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`), treating `b""` as a valid 0-byte `Blob`. `ServerBlobUrlPort` SHALL set `noop = True`, return `""` from `create_object_url`, and perform a no-op on `revoke_object_url`.

#### Scenario: BlobUrlPort ABC cannot be instantiated directly
- **WHEN** `BlobUrlPort()` is called directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: ServerBlobUrlPort acts as a marked SSR no-op
- **WHEN** `ServerBlobUrlPort()` is invoked during SSR or SSG
- **THEN** `port.noop` SHALL be `True`, `create_object_url(b"abc", "image/png")` SHALL return `""`, and `revoke_object_url("blob:x")` SHALL not raise

### Requirement: FilePort ABC shall abstract DOM event file extraction and drag payload detection

`webcompy.ports` SHALL define `FilePort` with `noop: bool = False`, `extract_files(self, event: DOMEvent) -> list[LocalFile]`, and `has_file_payload(self, event: DOMEvent) -> bool` without importing UI or component modules. `BrowserFilePort` SHALL inspect `RemoteDOMEvent.files` / `RemoteDOMEvent.has_files` first (for `micropython-worker` structured-cloned `File` handles) and fall back to `event.dataTransfer` and `event.target` / `event.currentTarget` `FileList` objects, returning `[]` when no files are present. `ServerFilePort` SHALL set `noop = True`, return `[]` from `extract_files`, and return `False` from `has_file_payload`.

#### Scenario: BrowserFilePort extracts structured-cloned files from RemoteDOMEvent
- **WHEN** `BrowserFilePort.extract_files(remote_ev)` is called with a `RemoteDOMEvent` carrying `.files`
- **THEN** a list of `LocalFile` wrappers corresponding to each transferred `File` handle SHALL be returned

### Requirement: DownloadPort ABC shall abstract client-side file downloads with safe Object URL cleanup

`webcompy.ports` SHALL define `DownloadPort` with `noop: bool = False` and `trigger_download(self, data: bytes | bytearray | memoryview | str, filename: str, mime_type: str = "application/octet-stream") -> None`. `BrowserDownloadPort` SHALL trigger an `<a download>` click on the main thread and defer `URL.revokeObjectURL` via a delayed timer (`60,000 ms`) so asynchronous browser download initialization in Safari and Firefox succeeds. `RemoteDownloadPort` SHALL encode `str` payloads as UTF-8 `bytes` and delegate to `RemoteHostPort.trigger_download` via transferable `ArrayBuffer`. `ServerDownloadPort` SHALL set `noop = True` and perform no I/O.

#### Scenario: RemoteDownloadPort delegates string and binary downloads to RemoteHostPort
- **WHEN** `RemoteDownloadPort(remote_host_port).trigger_download("col1,col2\n1,2", "out.csv", "text/csv")` is called in `WorkerAppRenderContext`
- **THEN** `remote_host_port.trigger_download` SHALL receive the UTF-8 encoded `bytes` `b"col1,col2\n1,2"`, filename `"out.csv"`, and MIME type `"text/csv"`
