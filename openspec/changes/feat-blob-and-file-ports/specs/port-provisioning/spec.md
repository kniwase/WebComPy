# Spec Delta

## ADDED Requirements

### Requirement: BLOB_URL_PORT_KEY, FILE_PORT_KEY, and DOWNLOAD_PORT_KEY shall live in core keys and provision lazily across all render contexts

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `BLOB_URL_PORT_KEY: InjectKey[BlobUrlPort]`, `FILE_PORT_KEY: InjectKey[FilePort]`, and `DOWNLOAD_PORT_KEY: InjectKey[DownloadPort]`. `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, and `ServerRenderContext._register_ports()` SHALL register lazy callable factories for all three keys:
- `BrowserRenderContext`: `BrowserBlobUrlPort`, `BrowserFilePort`, and `BrowserDownloadPort`.
- `WorkerAppRenderContext`: `BrowserBlobUrlPort`, `BrowserFilePort`, and `RemoteDownloadPort`.
- `ServerRenderContext`: `ServerBlobUrlPort`, `ServerFilePort`, and `ServerDownloadPort`.

#### Scenario: Unused file and blob ports incur zero startup instantiation
- **WHEN** a `BrowserRenderContext` or `WorkerAppRenderContext` initializes without injecting `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, or `DOWNLOAD_PORT_KEY`
- **THEN** none of the three port classes SHALL be instantiated during context startup, and injecting any key later SHALL instantiate and cache its port once per context
