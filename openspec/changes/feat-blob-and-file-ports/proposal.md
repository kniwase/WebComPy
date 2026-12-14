# Proposal: Local-First Blob Object URL, Local File Reading, and Client Download Ports

## Why

WebComPy's Local-First scientific computing and data tooling workflows transfer binary artifacts (such as rendered Matplotlib PNGs, CSV/Parquet extracts, and exported `.db` snapshots) between Pyodide Web Workers and the interactive client zero-copy via `Transferable` `ArrayBuffer`s (`webcompy.worker`). However, the core framework currently lacks first-party ports and composables for three foundational browser binary I/O operations:

1. **Zero-Base64 Object URL rendering (`BlobUrlPort` & `use_blob_url`)**: Applications such as `docs_app/static/_demos/worker_matplotlib/app.py` receive zero-copy `bytes` from a worker only to re-encode them into `data:image/png;base64,...` strings on the client thread—incurring ~33% memory expansion, string allocation overhead, and manual lifecycle management. Raw `URL.createObjectURL` calls without deterministic `URL.revokeObjectURL` cleanup leak browser blob memory across reactive updates and component unmounts.
2. **Local file reading & chunked streaming (`FilePort` & `LocalFile`)**: Reading files from `<input type="file">` `change` events or drag-and-drop `drop` events currently requires touching raw JavaScript `FileList` / `DataTransfer` objects directly through PyScript FFI, breaking dual-environment portability, browserless `TestRenderer` unit testing, and seamless dual-runtime operation across `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`.
3. **Browser-safe client downloads (`DownloadPort` & `download_bytes` / `download_text`)**: Triggering client-side file downloads via temporary `<a download>` elements requires delayed Object URL revocation (`setTimeout`), because synchronous `revokeObjectURL` immediately after `.click()` silently fails or produces 0-byte downloads in Safari and Firefox.
4. **Hybrid runtime (`micropython-worker`) compatibility**: In `micropython-worker` mode (PRs `#352`–`#356` + Track 1 Change 6 `RemoteDOMEvent.files` / `.has_files` and `RemoteHostPort.trigger_download`), HTML5 drag-and-drop additionally requires synchronous `event.preventDefault()` on the MicroPython main thread during `dragover` and `drop` so the browser does not navigate away to open the dropped file, and `FakeDOMNode` in `webcompy_testing` lacks `.click()` for testing programmatic file-input activation.

## What Changes

- **Introduce three narrow Port ABCs and DI keys (`webcompy.ports`)**:
  - `BlobUrlPort` (`BLOB_URL_PORT_KEY` in `ports/_keys.py`, ABC in `ports/_blob_url.py`): `create_object_url(data: BufferLike, mime_type: str = "application/octet-stream") -> str` and `revoke_object_url(url: str) -> None` (treating `b""` as a valid 0-byte `Blob` distinct from `None`).
  - `FilePort` (`FILE_PORT_KEY` in `ports/_keys.py`, ABC in `ports/_file.py`): `extract_files(event: DOMEvent) -> list[LocalFile]` and `has_file_payload(event: DOMEvent) -> bool` (detecting `"Files"` payloads during `dragenter`/`dragover` to ignore in-page text/link drags).
  - `DownloadPort` (`DOWNLOAD_PORT_KEY` in `ports/_keys.py`, ABC in `ports/_download.py`): `trigger_download(data: BufferLike | str, filename: str, mime_type: str = "application/octet-stream") -> None`.
- **Provide Browser, Hybrid Remote, Server no-op, and Testing Fake implementations**:
  - `BrowserBlobUrlPort` (`ports/_browser/_blob_url.py`): Uses `globalThis.Blob` and `globalThis.URL` under `IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`, enabling native zero-JSONL execution in both `BrowserRenderContext` (`pyodide` mode) and `WorkerAppRenderContext` (`micropython-worker` mode, where `blob:` URIs pass `_mpy_renderer/_security.py` validation).
  - `BrowserFilePort` (`ports/_browser/_file.py`): Resolves structured-cloned `RemoteDOMEvent.files` / `.has_files` first and falls back to native `event.dataTransfer.files` / `event.target.files`, wrapping each handle in `LocalFile` (`read_bytes()`, `read_text()`, and `File.slice()`-based `read_chunks()`) so a single implementation serves both `BrowserRenderContext` and `WorkerAppRenderContext`.
  - `BrowserDownloadPort` (`ports/_browser/_download.py`) and `RemoteDownloadPort` (`ports/_remote/_download.py`): `BrowserDownloadPort` triggers a temporary `<a download>` click with a 60,000 ms delayed `URL.revokeObjectURL` timer; `RemoteDownloadPort` delegates UTF-8/binary buffers to `RemoteHostPort.trigger_download` via transferable `ArrayBuffer`.
  - `ServerBlobUrlPort`, `ServerFilePort`, and `ServerDownloadPort` (`webcompy_server/ports/`): Marked `noop = True` for safe SSR/SSG degradation.
  - `FakeBlobUrlPort`, `FakeFilePort`, `FakeDownloadPort`, and `FakeDOMNode.click()` (`webcompy_testing`): Track `active_urls` / `revoked_urls` / `blobs`, support direct node/event file attachment plus `stage_files()` queueing, record `DownloadRecord` entries, track `FakeDOMNode.click_count`, and expose `.blob_url_port`, `.file_port`, and `.download_port` on `TestRendererResult`.
- **Absorb synchronous `dragover` / `drop` `preventDefault` in `RemoteDOMNode` (`ports/_remote/_dom.py`)**:
  - Automatically set `EVENT_FLAG_PREVENT_DEFAULT` when registering `dragover` or `drop` listeners on `RemoteDOMNode` so the MicroPython main-thread renderer suppresses default browser file navigation synchronously without modifying Track 1 Change 6 internals.
- **Create `webcompy.files` public package with PEP 562 lazy top-level re-exports**:
  - Export `BufferLike`, `LocalFile` (including `LocalFile.from_bytes` and `LocalFile.from_text` test factories), `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, and `download_text` from `webcompy.files`, and lazily re-export the 6 runtime symbols (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) from `webcompy`.
- **Dogfood in `worker_matplotlib` demo and browser probes**:
  - Replace Base64 Data URL encoding in `docs_app/static/_demos/worker_matplotlib/app.py` with `use_blob_url` and add a PNG download action via `download_bytes`, backed by PyScript browser probes and Playwright E2E coverage.

## Capabilities

### New Capabilities

- `file-io`: Public `webcompy.files` module providing `LocalFile` (async byte/text reading, `File.slice` chunk streaming, in-memory factories), `use_blob_url` (reactive Object URL lifecycle with macro-task deferred revocation and deterministic unmount cleanup), `extract_files`, `matches_accept`, `download_bytes`, and `download_text`.

### Modified Capabilities

- `port-abstraction`: Add `BlobUrlPort`, `FilePort`, and `DownloadPort` ABCs with browser, remote, and server (`noop=True`) implementations scoped strictly by MDN Web API surface.
- `port-provisioning`: Add `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, and `DOWNLOAD_PORT_KEY` and register lazy port factories in `BrowserRenderContext`, `WorkerAppRenderContext`, and `ServerRenderContext`.
- `architecture`: Register `files` as a lazy submodule and add PEP 562 top-level lazy re-exports in `webcompy/__init__.py` with zero startup overhead for unused apps.
- `remote-dom-protocol`: Automatically set `EVENT_FLAG_PREVENT_DEFAULT` on `RemoteDOMNode.addEventListener` for `dragover` and `drop` event types so drag-and-drop file targets cancel default browser navigation synchronously on the host thread.
- `testing-module`: Add `FakeBlobUrlPort`, `FakeFilePort`, `FakeDownloadPort` (`DownloadRecord`), `FakeDOMNode.click()` (`click_count`), and `TestRendererResult` port accessors.
- `browser-probes`: Add in-browser PyScript probe suite verifying `Blob` Object URL creation/revocation and `LocalFile.read_chunks()` `File.slice()` binary streaming.
- `docs-site-documents`: Document `webcompy.files` APIs and update the `/documents/examples/worker-matplotlib` demo to use zero-Base64 `use_blob_url` rendering and `download_bytes`.

## Known Issues Addressed

- **Explicit proxy/resource disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `use_blob_url` revokes all active and pending Object URLs deterministically via component `on_before_destroy` hooks without relying on `__del__`, and `BrowserDownloadPort` uses bounded timer proxies that self-destroy upon firing.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself are out of scope.

## Non-goals

- File System Access API (`window.showOpenFilePicker`, `showSaveFilePicker`, `showDirectoryPicker`, or recursive directory traversal).
- First-party file input UI components (`FileDropzone` and `FileInput`), which are delivered in the immediately following change (`feat-ui-file-controls`).
- Multipart HTTP file upload helpers (already supported via `FetchPort` binary request bodies).
- Persistent local storage (`IndexedDBPort`), which is delivered in `feat-indexeddb-storage`.

## Impact

- **Prerequisite**: Built on `v0.0.18` (Track 1 Changes 1–6 `#352`–`#358`, including archived `2026-12-13-feat-hybrid-runtime-advanced-ports` providing `RemoteDOMEvent.files` / `.has_files` and `RemoteHostPort.trigger_download`, are already merged into `main`).
- `packages/webcompy`: New `ports/_blob_url.py`, `ports/_file.py`, `ports/_download.py`, `ports/_browser/_blob_url.py`, `ports/_browser/_file.py`, `ports/_browser/_download.py`, `ports/_remote/_download.py`, and `files/{__init__.py, _blob_url.py, _local_file.py, _helpers.py}`; updates to `ports/_keys.py`, `ports/__init__.py`, `ports/_remote/_dom.py`, `app/_render_context.py`, `app/_worker_context.py`, and `__init__.py`.
- `packages/webcompy-server`: New `ports/_blob_url.py`, `ports/_file.py`, `ports/_download.py`; updates to `ports/__init__.py` and `_context.py`.
- `packages/webcompy-testing`: Updates to `_ports.py`, `_dom.py`, `_renderer.py`, and `__init__.py`.
- `docs_app/`, `tests/`, & `e2e/`: Updated `worker_matplotlib` demo, Local-First File/Blob guide, API reference & `llms.txt` sync, unit tests, PyScript probes, and Playwright E2E tests.
