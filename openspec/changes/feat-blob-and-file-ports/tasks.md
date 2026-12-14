# Tasks: Local-First Blob Object URL, Local File Reading, and Client Download Ports

> **Prerequisite**: Builds on `v0.0.18` (`main` already includes Track 1 Changes 1–6 `#352`–`#358`, including archived `2026-12-13-feat-hybrid-runtime-advanced-ports`).

## 1. Port ABCs, `LocalFile`, and DI Keys (`webcompy.ports` & `webcompy.files`)

- [x] 1.1 Create `packages/webcompy/src/webcompy/files/_local_file.py` defining `BufferLike = bytes | bytearray | memoryview`, the `LocalFile` class/ABC (`name`, `size`, `mime_type`, `last_modified`, `async read_bytes()`, `async read_text()`, `read_chunks(chunk_size=1024 * 1024)`), and in-memory factories `LocalFile.from_bytes()` and `LocalFile.from_text()` with unit tests for chunk boundaries, `0`-byte files, invalid `chunk_size <= 0`, and multi-byte UTF-8 decoding.
- [x] 1.2 Create `packages/webcompy/src/webcompy/ports/_blob_url.py` (`BlobUrlPort` ABC), `ports/_file.py` (`FilePort` ABC with `extract_files` and `has_file_payload`, importing `LocalFile` strictly under `if TYPE_CHECKING:` with `from __future__ import annotations` so importing `webcompy.ports` does not eagerly load `webcompy.files`), and `ports/_download.py` (`DownloadPort` ABC with `trigger_download`), add `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, and `DOWNLOAD_PORT_KEY` to `ports/_keys.py`, and re-export all three ABCs and keys from `webcompy.ports`.

## 2. Browser, Hybrid Remote, and Server Port Implementations

- [x] 2.1 Implement `BrowserBlobUrlPort` (`ports/_browser/_blob_url.py`), `BrowserFilePort` (`ports/_browser/_file.py` prioritizing `RemoteDOMEvent.files` / `.has_files` before `dataTransfer` / `target.files`), and `BrowserDownloadPort` (`ports/_browser/_download.py` with 60,000 ms delayed `revokeObjectURL` and proxy cleanup), updating `ports/_browser/_raw.pyi` type stubs as needed.
- [x] 2.2 Implement `RemoteDownloadPort` in `packages/webcompy/src/webcompy/ports/_remote/_download.py` delegating UTF-8/binary buffers to `RemoteHostPort.trigger_download`, update `RemoteDOMNode.addEventListener` in `ports/_remote/_dom.py` to set `EVENT_FLAG_PREVENT_DEFAULT` automatically for `dragover` and `drop` events, and register lazy factories for `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, and `DOWNLOAD_PORT_KEY` in both `BrowserRenderContext._register_ports()` and `WorkerAppRenderContext._register_ports()`.
- [x] 2.3 Implement `ServerBlobUrlPort`, `ServerFilePort`, and `ServerDownloadPort` (all `noop = True`) under `packages/webcompy-server/src/webcompy_server/ports/`, export them from `webcompy_server.ports`, and register lazy factories in `ServerRenderContext._register_ports()`.

## 3. Testing Fakes & `FakeDOMNode.click()` (`webcompy-testing`)

- [x] 3.1 Implement `FakeBlobUrlPort` (`active_urls`, `revoked_urls`, `blobs`), `FakeFilePort` (`input_node.files` / `create_drop_event` extraction, `stage_files()` queue, `extracted_events` log), and `FakeDownloadPort` (`DownloadRecord` list) in `packages/webcompy-testing/src/webcompy_testing/_ports.py`, and add `FakeDOMNode.click()` + `click_count` in `webcompy_testing/_dom.py`.
- [x] 3.2 Provision `FakeBlobUrlPort`, `FakeFilePort`, and `FakeDownloadPort` in `TestRenderer` (`webcompy_testing/_renderer.py`), expose `.blob_url_port`, `.file_port`, and `.download_port` on `TestRendererResult`, re-export fake classes from `webcompy_testing`, and add unit tests covering all fake port contracts and `RemoteDOMNode` `dragover`/`drop` flags.

## 4. `webcompy.files` Public Helpers, `use_blob_url`, and PEP 562 Exports

- [ ] 4.1 Implement `use_blob_url` in `packages/webcompy/src/webcompy/files/_blob_url.py` using `use_readonly_signal(None)`, macro-task deferred old-URL revocation via `HostPort.schedule_macro_task`, `pending_revokes` tracking, synchronous `on_before_destroy` revocation, and SSR `noop` degradation.
- [ ] 4.2 Implement `extract_files`, `matches_accept`, `download_bytes`, and `download_text` in `packages/webcompy/src/webcompy/files/_helpers.py`, assemble `webcompy/files/__init__.py`, and register `"files"` plus lazy top-level re-exports (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) in `packages/webcompy/src/webcompy/__init__.py`.
- [ ] 4.3 Add comprehensive CPython unit tests for `use_blob_url` (initial `None`, `b""` empty blob, multi-step rapid updates, unmount leak assertions `active_urls == set()`, post-unmount `source` listener detachment verifying no new URLs are minted, SSR no-op), `matches_accept` (`.ext`, `image/*`, `application/pdf`, MIME parameters, empty string), `extract_files`, and `download_bytes` / `download_text` across `BrowserRenderContext`, `WorkerAppRenderContext` (loopback transport), `ServerRenderContext`, and `TestRenderer`.

## 5. Browser Probes, `worker_matplotlib` Demo Upgrade, and Documentation Sync

- [ ] 5.1 Add PyScript browser probe tests under `tests/browser/probes/` verifying live `BrowserBlobUrlPort` `blob:` URL creation/fetch/revocation and `_BrowserLocalFile.read_chunks()` over `File.slice()`.
- [ ] 5.2 Refactor `docs_app/static/_demos/worker_matplotlib/app.py` to render worker PNG `bytes` via `use_blob_url` (eliminating Base64 encoding) and add a "Download PNG" button powered by `download_bytes`, updating corresponding Playwright E2E tests.
- [ ] 5.3 Add/update documentation in `docs_app/`, regenerate API reference skeletons (`python3 scripts/generate_api_reference.py`), update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `docs_app/llms_preamble.md`, and verify `python3 scripts/check-docstrings.py`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run pyright`, and unit/E2E suites pass.
