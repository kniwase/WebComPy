# Proposal: WCPB Binary RPC Transport, Binary Streaming, and Network Port Binary Extensions

## Why

WebComPy's Web Worker layer (`webcompy.worker._codec`) already avoids Base64 overhead across worker `MessageChannel`s by extracting `bytes`, `bytearray`, and `memoryview` leaves into ordered zero-copy `Transferable` sidecar buffers (`{"rpc": ..., "bin": ...}`). By contrast, server-client RPC (`webcompy.rpc` and `webcompy_server.rpc`) still serializes every binary field into Base64 strings inside UTF-8 JSON envelopes (`encode_with_meta`), and the underlying network ports (`FetchPort` and `WebSocketPort`) assume UTF-8 text responses or text-only WebSocket frames:

1. **Base64 & UTF-8 double-buffering overhead for columnar and binary payloads**: Transferring Apache Arrow IPC batches (`ArrowTableBytes`), Parquet extracts (`ParquetBytes`), SQLite `.db` snapshots, or rendered images from arbitrary server databases (PostgreSQL, MySQL, AWS Aurora, Cloudflare D1, DuckDB, Snowflake) over JSON-RPC inflates wire size by ~33% and forces expensive Base64 + JSON string parsing in Pyodide. Worse, `BrowserFetchPort.fetch()` currently calls `res.clone()` and awaits both `res.text()` and `cloned.arrayBuffer()` on every HTTP response, allocating two full copies and running UTF-8 decoding even on raw binary payloads.
2. **Text-only streaming and WebSocket ports**: `FetchPort.stream()` decodes chunks through `TextDecoder("utf-8")` (`AsyncIterator[str]`), `WebSocketConnection.send()` only accepts `str`, `BrowserWebSocketPort` leaves `ws.binaryType` as `"blob"` and drops binary payload bytes (`on_binary()` takes zero arguments), and `_resolve_web_globals()` in `ports/_browser/_globals.py` does not expose `Uint8Array` inside Pyodide Web Workers.
3. **SSR hydration bloat & hybrid MicroPython main-thread protection**: If a binary RPC response were recorded into `ServerFetchPort.get_transfer_data()` (`TransferFetchEntry.body`), raw binary bytes decoded as text would bloat `<script id="__webcompy_data__">` and, in `runtime_mode="micropython-worker"`, pass multi-megabyte payloads through the MicroPython main-thread `boot_app` JSON bridge instead of letting the Pyodide App Worker fetch binary frames directly and relay them zero-copy over P2P `MessageChannel`s to `SqliteWorkerConnection` or `WorkerPoolExecutor` workers.

Promoting the worker sidecar framing model into a shared **`WCPB` v1 (WebComPy Binary Frame)** wire codec and upgrading HTTP unary/batch, HTTP streaming, WebSocket RPC, `FetchPort`, and `WebSocketPort` in one cohesive pass completes the binary transport foundation while preserving 100% JSON and SSE backward compatibility when payloads contain no binary buffers.

## What Changes

- **Unified Binary Sidecar & `WCPB` v1 Wire Codec (`webcompy.rpc._binary_codec`, `webcompy.worker._codec`)**:
  - Promote `_FrameBuilder`, `pack_frame`, and `unpack_frame` into `webcompy/rpc/_binary_codec.py` (with `webcompy/worker/_codec.py` delegating to them) and implement `WCPB` v1 binary encoding/decoding (`encode_wcpb`, `decode_wcpb`, `encode_wcpb_stream_chunk`, `WcpbStreamDecoder`, `WcpbDecodeError`) with format `[4B Magic: b"WCPB"][1B Version: 1][1B Flags: 0][4B json_len][UTF-8 JSON {"rpc": ..., "bin": ...}][4B buf_count][Repeated: 4B buf_len + raw bytes]` and strict bounds validation against malformed or oversized frames.
- **Content-Negotiated HTTP Unary & Batch `WCPB` + SSR Hydration Bake Exclusion (`webcompy.rpc`, `webcompy_server.rpc`, `webcompy_server.ports._fetch`)**:
  - Negotiate `application/vnd.webcompy.rpc-frame+bin` via `Accept: application/vnd.webcompy.rpc-frame+bin, application/json`. Requests or responses containing one or more binary buffers travel as `application/vnd.webcompy.rpc-frame+bin`; operations with zero binary buffers (or callers only accepting `application/json`) continue using `application/json` unchanged.
  - Exclude `application/vnd.webcompy.rpc-frame+bin` (and non-textual binary `Content-Type` responses) from `ServerFetchPort.get_transfer_data()` (`TransferFetchEntry`) regardless of size so SSR HTML and hybrid MicroPython `boot_app` payloads never embed raw binary responses.
- **Chunked Binary `StreamingProcedure` over HTTP & WebSocket (`application/vnd.webcompy.rpc-stream+bin`, `StreamCallHub`)**:
  - Add length-prefixed `[4B frame_len][WCPB v1 frame]` HTTP streaming (`application/vnd.webcompy.rpc-stream+bin`) over `FetchPort.stream_bytes()` when a `StreamingProcedure`'s item schema or request parameters carry binary buffers (keeping `text/event-stream` SSE unchanged for non-binary streams).
  - Support per-frame WebSocket binary WCPB delivery across unary, batch, notification, `_webcompy.event` stream items, and subscription events, with bounded per-stream send backpressure in `StreamCallHub` and immediate generator `aclose()` on cancel or disconnect.
- **Network Port Binary Extensions (`FetchPort`, `WebSocketPort`, `_globals.py`, `FetchMiddleware`, `webcompy_testing`)**:
  - Skip `res.clone()` + `res.text()` in `BrowserFetchPort.fetch()` for binary `Content-Type` responses (`await res.arrayBuffer()` single-pass fast path).
  - Add `ByteFetchStream` (`AsyncIterator[bytes]`) and `FetchPort.stream_bytes(...)` across `FetchPort`, `BrowserFetchPort`, `ServerFetchPort`, `_MiddlewareFetchPort`, and `FakeFetchPort`.
  - Expose `Uint8Array` in `_resolve_web_globals()` for Pyodide Web Worker / hybrid App Worker execution.
  - Extend `WebSocketConnection.send(data: str | bytes)` and `WebSocketPort.open(..., on_binary: Callable[[bytes], None], ...)` with `ws.binaryType = "arraybuffer"` in `BrowserWebSocketPort` and binary payload support in `FakeWebSocketPort`, while keeping `use_websocket` text-only warning semantics unchanged.

## Capabilities

### New Capabilities

- None (extends existing RPC, streaming, hydration, port-abstraction, fetch-middleware, web-workers, and testing capabilities).

### Modified Capabilities

- `json-rpc`: Add `WCPB` v1 binary codec (`webcompy.rpc._binary_codec`), content-negotiated `application/vnd.webcompy.rpc-frame+bin` HTTP unary/batch dispatch, `application/vnd.webcompy.rpc-stream+bin` HTTP binary streaming, and transport `Content-Type` preservation across JSON and WCPB requests.
- `rpc-middleware`: Preserve transport-selected `Content-Type` (`application/json` or `application/vnd.webcompy.rpc-frame+bin`) after client `RpcMiddleware` header merging and support binary stream interception.
- `rpc-websocket`: Support per-frame WCPB binary WebSocket messages across unary, batch, notify, streaming, and subscription frames with bounded server stream send backpressure.
- `rpc-streaming`: Decode incremental length-prefixed WCPB stream chunks (`WcpbStreamDecoder`) across arbitrary byte boundaries with truncation detection and deterministic cancellation cleanup.
- `hydration-data-transfer`: Exclude `application/vnd.webcompy.rpc-frame+bin` and non-textual binary `Response` entries from `ServerFetchPort.get_transfer_data()` (`TransferFetchEntry` hydration baking).
- `port-abstraction`: Add `ByteFetchStream` and `FetchPort.stream_bytes()`, `BrowserFetchPort.fetch()` single-pass `arrayBuffer()` fast path for binary `Content-Type`s, `Uint8Array` in `_resolve_web_globals()`, and `WebSocketConnection.send(str | bytes)` + `on_binary(bytes)` (`binaryType = "arraybuffer"`).
- `fetch-middleware`: Wrap `FetchPort.stream_bytes()` through `FetchMiddleware` and `_MiddlewareFetchPort` at header-commit time alongside `fetch()` and `stream()`.
- `web-workers`: Unify `webcompy.worker._codec` onto `webcompy.rpc._binary_codec` sidecar primitives so App Worker WCPB responses relay zero-copy via `Transferable` buffers to peer workers without MicroPython main-thread involvement.
- `testing-module`: Extend `FakeFetchPort` with `stream_bytes()` / `byte_streams` and `FakeWebSocketPort` with `send(str | bytes)` and `emit_binary(url, data, protocols)` payload delivery.

## Known Issues Addressed

- **Explicit proxy/reader disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `_BrowserByteFetchStream.close()` explicitly cancels the `ReadableStreamDefaultReader` and aborts its `AbortController`, and `BrowserWebSocketConnection.close()` removes all four event listeners and destroys all FFI proxies without relying on `__del__`.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself remain out of scope.

## Non-goals

- Built-in wire compression (`zstd` / `lz4` / `gzip`) inside WCPB frames (`Flags` byte reserves bitflags for future opt-in negotiation; v1 enforces `flags == 0` fail-closed).
- Adding `pyarrow`, `polars`, or `numpy` dependencies to `webcompy` or `webcompy-server` (columnar payloads travel as zero-dependency `bytes`-backed dataclasses defined in `webcompy-data` in Change 3).
- Client-to-server bidirectional streaming uploads over RPC (unary/batch binary request parameters and server-to-client `StreamingProcedure` binary streams cover all database query, mutation, and `.db` import/export flows).
- Altering `use_websocket()`'s public text-iterator contract (`use_websocket` continues to yield `str` text messages and warn on unexpected raw binary frames when no binary-capable RPC subscriber is attached).

## Impact

- **Prerequisite**: Execute after Local-First Track 2 browser port changes (`feat-blob-and-file-ports`, `feat-ui-file-controls`, `feat-indexeddb-storage`) merge so `ports/` edits land with zero rebase conflicts; composes cleanly with Change 1 (`feat-server-rpc-context-and-security`).
- `packages/webcompy`: New `rpc/_binary_codec.py`; updates to `worker/_codec.py`, `rpc/__init__.py`, `rpc/_envelope.py`, `rpc/_dispatch.py`, `rpc/_client.py`, `rpc/_contracts.py`, `rpc/_middleware.py`, `rpc/_ws_client.py`, `ports/__init__.py`, `ports/_fetch.py`, `ports/_browser/_fetch.py`, `ports/_browser/_globals.py`, `ports/_middleware.py`, `ports/_websocket.py`, `ports/_browser/_websocket.py`, `realtime/_registry.py`, and `realtime/_ws.py`.
- `packages/webcompy-server`: Updates to `rpc/_dispatcher.py`, `rpc/_streams.py`, `rpc/_subscriptions.py`, `rpc/_ws_endpoint.py`, `ports/_fetch.py`, and `ports/_websocket.py`.
- `packages/webcompy-testing`: Updates to `_ports.py` and `__init__.py` (if new stream types exported).
- `docs_app/`, `scripts/`, `openspec/`, & `tests/`: API reference sync, `docs_app/llms_preamble.md` and `SPEC_INDEX.md` / review skill updates, CPython unit/ASGI tests, and dual-mode (`pyodide` + `micropython-worker`) Chromium browser tests.
