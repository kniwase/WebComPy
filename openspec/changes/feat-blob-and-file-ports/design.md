# Design: Local-First Blob Object URL, Local File Reading, and Client Download Ports

## Context

WebComPy `v0.0.18` (including the merged hybrid runtime foundation `#352`–`#362` and archived `2026-12-13-feat-hybrid-runtime-advanced-ports`) runs user application components either on the Pyodide main thread (`runtime_mode="pyodide"`, `BrowserRenderContext`) or inside a Dedicated Pyodide App Worker (`runtime_mode="micropython-worker"`, `WorkerAppRenderContext`) communicating with a lightweight MicroPython DOM renderer on the main thread. Compute workers (`webcompy.worker`) already exchange `bytes` / `bytearray` / `memoryview` zero-copy over `MessageChannel` `Transferable` `ArrayBuffer`s without requiring COOP/COEP headers.

To turn zero-copy worker outputs and user-selected local files into a complete Local-First I/O pipeline while keeping `webcompy` 100% stdlib-only and lazy-loaded, we need clean port boundaries for:
1. Turning in-memory binary buffers into revocable `blob:` Object URLs (`BlobUrlPort` + `use_blob_url`).
2. Extracting and streaming local user files from `<input type="file">` and drag-and-drop events (`FilePort` + `LocalFile`).
3. Saving generated binary or text artifacts to the user's disk (`DownloadPort` + `download_bytes` / `download_text`).

## Goals / Non-Goals

**Goals:**
- Strictly separate `BlobUrlPort`, `FilePort`, and `DownloadPort` along MDN Web API surfaces (`URL.createObjectURL`, File API, and `<a download>` saving), registered as lazy factories so apps not using file I/O pay zero import or memory cost.
- Operate seamlessly across all four execution contexts: `BrowserRenderContext`, `WorkerAppRenderContext`, `ServerRenderContext` (`noop=True`), and `TestRenderer` (`webcompy_testing` fakes).
- Guarantee zero Object URL memory leaks across rapid reactive signal updates and component teardown without DOM `<img src>` flicker races.
- Support memory-bounded chunked reading (`LocalFile.read_chunks`) via `File.slice()` so multi-hundred-megabyte CSV, Parquet, or SQLite `.db` files can stream into workers without loading two full copies simultaneously.
- Absorb hybrid-mode HTML5 drag-and-drop synchronous `preventDefault()` requirements inside `RemoteDOMNode` without altering Track 1 Change 6 renderer code.

**Non-Goals:**
- File System Access API directory handles or in-place local disk mutation.
- UI form components (`FileDropzone` / `FileInput`), which layer cleanly on `FilePort` in `feat-ui-file-controls`.

## Decisions

### Decision 1: Three Independent Lazy Ports Consolidated Under One Public `webcompy.files` Namespace

**Choice**:
- Split the low-level runtime ports by browser API surface:
  - `BlobUrlPort` (`BLOB_URL_PORT_KEY`): `URL.createObjectURL` / `URL.revokeObjectURL`.
  - `FilePort` (`FILE_PORT_KEY`): `File` / `FileList` / `DataTransfer` inspection and `LocalFile` wrapping.
  - `DownloadPort` (`DOWNLOAD_PORT_KEY`): Client download triggering and delayed URL cleanup.
- Consolidate developer-facing helpers in `webcompy.files` (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) with PEP 562 lazy re-exports on `webcompy`.

**Rationale**: Splitting ports honors `port-abstraction` rules—an app that only downloads a chart PNG (`worker_matplotlib`) never instantiates `FilePort`, and a `FileDropzone` unit test only interacts with `FakeFilePort`. Meanwhile, grouping user-facing APIs in `webcompy.files` mirrors the clear trilogy of `webcompy.resources` (bundled static assets), `webcompy.storage` (persistent state), and `webcompy.files` (local files and binary blobs).

### Decision 2: Worker-Native `BrowserBlobUrlPort` + Macro-Task Deferred Revocation in `use_blob_url`

**Choice**:
- `BrowserBlobUrlPort` checks `IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)` and accesses `js.Blob` and `js.URL` (`globalThis.URL.createObjectURL` / `revokeObjectURL`). Because W3C File API `blob:` URLs minted in a same-origin Dedicated Worker are valid for main-thread `<img src="blob:...">` elements (and `_mpy_renderer/_security.py` permits `blob:` URIs), `WorkerAppRenderContext` registers `BrowserBlobUrlPort` directly with zero JSONL bridge overhead.
- Empty `b""` buffers produce a valid 0-byte `Blob` URL; only `None` represents "no URL".
- `use_blob_url(source, mime_type="application/octet-stream") -> ReadonlySignal[str | None]` wraps `use_readonly_signal(None)` (excluded from SSR hydration transfer payloads).
- On `source` transition from `old_bytes` (`old_url`) to `new_bytes`:
  1. Mint `new_url = blob_port.create_object_url(new_bytes, mime_type)` (or `None` when `new_bytes is None`).
  2. Push `set_value(new_url)` synchronously so reactive DOM attributes (`src`) update first.
  3. Add `old_url` to a per-composable `pending_revokes: set[str]` and schedule revocation via `HostPort.schedule_macro_task` (falling back to immediate revocation if no `HostPort` is active).
  4. In `_register_before_destroy_chained`, synchronously revoke the current active URL and every remaining URL in `pending_revokes`, clearing the set so late macro-tasks are idempotent no-ops.

**Rationale**: Revoking `old_url` synchronously in the exact microtask that mutates `<img src>` can cause brief broken-image flashes in browsers before the new `src` paint commits—especially in `micropython-worker` mode where DOM patches flush at microtask end. Deferring revocation by one macro-task avoids the race, while tracking `pending_revokes` guarantees 100% deterministic zero-leak cleanup on rapid updates and component destruction (and executes synchronously under `FakeBrowserHostPort.schedule_macro_task` in unit tests).

### Decision 3: Unified `BrowserFilePort` and `File.slice()`-Based `LocalFile` Across Both Runtime Modes

**Choice**:
- `LocalFile` exposes synchronous metadata (`name: str`, `size: int`, `mime_type: str`, `last_modified: int`) and async readers (`read_bytes()`, `read_text(encoding="utf-8", errors="strict")`, `read_chunks(chunk_size=1024 * 1024)`), backed either by an in-memory `bytes` buffer (`LocalFile.from_bytes` / `LocalFile.from_text`) or a browser JS `File` handle (`_BrowserLocalFile`).
- `_BrowserLocalFile.read_chunks(chunk_size)` iterates `offset` from `0` to `self.size` in steps of `chunk_size`, calling `await js_file.slice(offset, min(offset + chunk_size, self.size)).arrayBuffer()` and converting each slice via `Uint8Array.to_bytes()`. For a `0`-byte file, `read_chunks()` yields zero chunks cleanly; `chunk_size <= 0` raises `ValueError`.
- `BrowserFilePort` checks `IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)` and extracts files in priority order:
  1. `RemoteDOMEvent.files` (structured-cloned native JS `File` tuple forwarded by `_mpy_renderer` in `micropython-worker` mode).
  2. `event.dataTransfer.files` (native browser `drop` event).
  3. `event.target.files` / `event.currentTarget.files` (native browser `<input type="file">` `change` event).
- `BrowserFilePort.has_file_payload(event)` checks `RemoteDOMEvent.has_files` (boolean) first, then checks whether `"Files"` appears in `event.dataTransfer.types`, and finally checks non-empty `target.files`.

**Rationale**: `File.slice().arrayBuffer()` works identically across Chromium, Firefox, and Safari without `ReadableStream` BYOB compatibility pitfalls, and structured-cloned JS `File` handles inside Pyodide App Workers support `.slice().arrayBuffer()` natively without touching the MicroPython heap.

### Decision 4: 60-Second Delayed Revocation in `BrowserDownloadPort` and Transferable `RemoteDownloadPort`

**Choice**:
- `BrowserDownloadPort.trigger_download(data, filename, mime_type)` normalizes `str` inputs to UTF-8 `bytes` (and `bytearray` to `bytes`) and delegates to `BrowserHostPort.trigger_download(raw_bytes, filename, mime_type)` (or a shared internal browser download helper used by both `BrowserHostPort` and `BrowserDownloadPort`), reusing the existing `<a download>` + 60,000 ms `window.setTimeout` `URL.revokeObjectURL` + FFI proxy cleanup implementation in `ports/_browser/_host.py` so the two ports cannot drift.
- `RemoteDownloadPort` (provisioned in `WorkerAppRenderContext`) encodes `str` inputs as UTF-8 `bytes` and delegates to `RemoteHostPort.trigger_download(raw_bytes, filename, mime_type)` (already merged in `v0.0.18`), transferring the underlying `ArrayBuffer` zero-copy to the main thread.

**Rationale**: Safari and Firefox start download stream consumption asynchronously after `anchor.click()` returns; revoking immediately truncates or aborts the download. Delegating to `BrowserHostPort.trigger_download` / a shared helper avoids code duplication while preserving the 60-second timer and matching `_mpy_renderer`'s download handler.

### Decision 5: Synchronous `dragover` / `drop` `EVENT_FLAG_PREVENT_DEFAULT` in `RemoteDOMNode` and `FakeDOMNode.click()`

**Choice**:
- In `packages/webcompy/src/webcompy/ports/_remote/_dom.py`, extend `RemoteDOMNode.addEventListener` so `event_type in ("dragover", "drop")` automatically sets `flags |= EVENT_FLAG_PREVENT_DEFAULT`.
- In `packages/webcompy-testing/src/webcompy_testing/_dom.py`, add `click_count: int = 0` and `click(self) -> None` on `FakeDOMNode`, incrementing `click_count` and dispatching `VirtualDOMEvent("click", bubbles=True, cancelable=True)`.

**Rationale**: HTML5 drag-and-drop ignores asynchronous `ev.preventDefault()` calls arriving from a Web Worker after native event dispatch has completed. Setting `EVENT_FLAG_PREVENT_DEFAULT` reuses `_mpy_renderer/_patch.py`'s existing synchronous flag support with a 2-line change in `_remote/_dom.py` and zero changes to Track 1 Change 6.

## Risks / Trade-offs

- **[Risk] Rapid `source` updates in `use_blob_url` accumulating unrevoked URLs before macro-task drain** → **Mitigation**: Every minted URL is recorded in `pending_revokes` immediately; each macro-task pops and revokes its specific URL if still pending, and `on_before_destroy` revokes all remaining pending URLs synchronously.
- **[Risk] `matches_accept` edge cases with uppercase file extensions or parameterized MIME types** → **Mitigation**: Normalize file extensions and `accept` tokens case-insensitively, strip `;charset=...` MIME parameters when comparing `type/subtype` and `type/*`, and treat empty/whitespace `accept` strings as matching all files per HTML specification.
