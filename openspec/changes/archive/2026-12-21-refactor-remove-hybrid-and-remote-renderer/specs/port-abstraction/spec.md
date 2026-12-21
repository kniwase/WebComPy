# Delta Specification: port-abstraction

## REMOVED Requirements

### Requirement: DOMPort shall provide an async bounding-client-rect measurement hook
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: FilePort ABC shall abstract DOM event file extraction and drag payload detection
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: DownloadPort ABC shall abstract client-side file downloads with safe Object URL cleanup
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Remote UI and worker-hosted port implementations shall exist in core
**Reason**: `webcompy.ports._remote` and the Remote DOM runtime are removed.
**Migration**: Use `Browser*` ports in `BrowserRenderContext`, `Server*` ports in `ServerRenderContext`, and `Fake*` ports in `webcompy_testing`.

## ADDED Requirements

### Requirement: DOMPort shall provide an async bounding-client-rect measurement hook across browser and server

`DOMPort` SHALL provide `async query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect` returning a `BoundingClientRect` dictionary containing `float` keys `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left`. `BrowserDOMPort` SHALL read `getBoundingClientRect()` from the underlying live DOM element, and `ServerDOMPort` SHALL return a zeroed `BoundingClientRect` dictionary without accessing browser APIs.

#### Scenario: Querying bounding rect on browser DOM port
- **WHEN** `await dom_port.query_bounding_client_rect(node)` is awaited on a mounted `BrowserDOMNode`
- **THEN** a `BoundingClientRect` dictionary with `float` values for `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left` SHALL be returned reflecting the live DOM element's layout box

### Requirement: FilePort ABC shall abstract browser DOM event file extraction and drag payload detection

`webcompy.ports` SHALL define `FilePort` with `noop: bool = False`, `extract_files(self, event: DOMEvent) -> list[LocalFile]`, and `has_file_payload(self, event: DOMEvent) -> bool` without importing UI or component modules. `BrowserFilePort` SHALL inspect `event.dataTransfer` and `event.target` / `event.currentTarget` `FileList` objects, returning `[]` when no files are present. `ServerFilePort` SHALL set `noop = True`, return `[]` from `extract_files`, and return `False` from `has_file_payload`.

#### Scenario: BrowserFilePort extracts files from event dataTransfer or target
- **WHEN** `BrowserFilePort.extract_files(event)` is called with a DOM event carrying `dataTransfer.files` or `target.files`
- **THEN** a list of `LocalFile` wrappers corresponding to each `File` handle SHALL be returned

### Requirement: DownloadPort ABC shall abstract browser client-side file downloads with safe Object URL cleanup

`webcompy.ports` SHALL define `DownloadPort` with `noop: bool = False` and `trigger_download(self, data: bytes | bytearray | memoryview | str, filename: str, mime_type: str = "application/octet-stream") -> None`. `BrowserDownloadPort` SHALL trigger an `<a download>` click on the main thread and defer `URL.revokeObjectURL` via a delayed timer (`60,000 ms`) so asynchronous browser download initialization in Safari and Firefox succeeds. `ServerDownloadPort` SHALL set `noop = True` and perform no I/O.

#### Scenario: BrowserDownloadPort triggers safe Object URL cleanup
- **WHEN** `BrowserDownloadPort().trigger_download("col1,col2\n1,2", "out.csv", "text/csv")` is called in the browser
- **THEN** an `<a download>` click SHALL be triggered and `URL.revokeObjectURL` SHALL be deferred so the download completes cleanly
