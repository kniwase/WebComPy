# Spec Delta

## ADDED Requirements

### Requirement: webcompy_testing shall provide FakeBlobUrlPort, FakeFilePort, FakeDownloadPort, and FakeDOMNode.click

`webcompy_testing` SHALL export:
- `FakeBlobUrlPort` implementing `BlobUrlPort` with deterministic `blob:fake://<n>` URLs, `active_urls: set[str]`, `revoked_urls: list[str]`, and `blobs: dict[str, tuple[bytes, str]]`.
- `FakeFilePort` implementing `FilePort` supporting extraction from `event.files`, `target.files` on `FakeDOMNode`, `FakeFilePort.create_drop_event(files)`, and `stage_files(files)` queue fallback, recording invocations in `extracted_events`.
- `FakeDownloadPort` implementing `DownloadPort` and recording `DownloadRecord(filename, data, mime_type)` items in `downloads: list[DownloadRecord]` (encoding `str` inputs to UTF-8 `bytes`).
- `FakeDOMNode.click()` incrementing `click_count: int` and dispatching a bubbling, cancelable `VirtualDOMEvent("click")`.

`TestRenderer.render()` SHALL provision all three fake ports by default and expose them on `TestRendererResult` as `blob_url_port`, `file_port`, and `download_port`.

#### Scenario: FakeDOMNode.click increments click_count and dispatches a click event
- **WHEN** `input_node.click()` is called on a `FakeDOMNode` rendered by `TestRenderer`
- **THEN** `input_node.click_count` SHALL increment by `1` and attached `"click"` event listeners SHALL fire
