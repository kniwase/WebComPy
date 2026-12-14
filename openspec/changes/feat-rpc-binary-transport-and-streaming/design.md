# Design: WCPB Binary RPC Transport, Binary Streaming, and Network Port Binary Extensions

## Context

`webcompy.worker._codec` introduced `_FrameBuilder`, `pack_frame`, and `unpack_frame`, which extract `bytes`, `bytearray`, and `memoryview` leaves from arbitrary nested Python dataclasses/containers before `encode_with_meta` runs, replacing them with `None` in the JSON tree and recording RFC 6901 JSON Pointers in an outer `{"rpc": ..., "bin": {"/result/payload": [0, "bytes"]}}` envelope alongside a flat `tuple[bytes, ...]` buffer list. Meanwhile, `webcompy.rpc._dispatch` already accepts `result_encoder: ResultEncoder` on `dispatch_payload` and `item_encoder: ResultEncoder` + async `on_item` on `run_stream_call`.

By promoting `_FrameBuilder` to `webcompy.rpc._binary_codec` and defining a compact, self-delimiting binary wire framing (`WCPB` v1) plus binary streaming and binary network port hooks, server-to-client and client-to-server RPC gain zero-Base64 binary transport across HTTP, chunked HTTP streaming, and WebSockets—while non-binary RPC traffic remains 100% plain `application/json` and `text/event-stream`.

## Goals / Non-Goals

### Goals

- Unify Web Worker sidecar framing and Server-Client binary RPC around a single pure-Python stdlib codec (`webcompy.rpc._binary_codec`).
- Support zero-Base64 binary payloads (`bytes`, `bytearray`, `memoryview` at any nesting depth) across HTTP Unary, HTTP Batch, HTTP `StreamingProcedure`, and WebSocket Unary/Batch/Notify/`StreamingProcedure`/`Subscription` without breaking existing JSON/SSE clients or tests.
- Eliminate double-buffering in `BrowserFetchPort.fetch()`, add `TextDecoder`-free `FetchPort.stream_bytes() -> ByteFetchStream`, expose `Uint8Array` in worker globals, and enable binary frames on `WebSocketPort`.
- Prevent WCPB binary responses from bloating SSR hydration `<script id="__webcompy_data__">` or traversing the MicroPython main thread in `runtime_mode="micropython-worker"`.

### Non-Goals

- Compression negotiation inside WCPB v1 (`flags != 0` is rejected fail-closed in v1).
- Bundling third-party columnar libraries (`pyarrow`, `polars`) in `webcompy` core.
- Changing `use_websocket`'s public `AsyncIterator[str]` surface for non-RPC callers.

## Architecture & Decisions

### 1. `WCPB` v1 Wire Format & Bounds Validation (`webcompy.rpc._binary_codec`)

- **Constants**:
  - `WCPB_MAGIC = b"WCPB"` (4 bytes)
  - `WCPB_VERSION = 1` (uint8)
  - `WCPB_FRAME_MEDIA_TYPE = "application/vnd.webcompy.rpc-frame+bin"`
  - `WCPB_STREAM_MEDIA_TYPE = "application/vnd.webcompy.rpc-stream+bin"`
- **Single-frame binary layout (`encode_wcpb` / `decode_wcpb`)**:
  ```
  Offset  Size      Field
  0       4B        Magic: b"WCPB"
  4       1B        Version: 0x01 (uint8)
  5       1B        Flags: 0x00 (uint8; reserved, must be 0 in v1)
  6       4B        json_len (uint32 big-endian)
  10      json_len  UTF-8 JSON bytes of {"rpc": <jsonrpc_obj_or_list>, "bin": {<json_pointer>: [<buf_idx>, "bytes"|"bytearray"]}}
  10+J    4B        buf_count (uint32 big-endian)
  14+J    variable  Repeated buf_count times:
                      [4B buf_len (uint32 big-endian)][buf_len raw bytes]
  ```
- **Fail-closed bounds validation (`WcpbDecodeError(WebComPyException)`)**:
  - `decode_wcpb(data: bytes | bytearray | memoryview, *, max_frame_bytes: int = 268_435_456, max_json_bytes: int = 16_777_216, max_buffers: int = 4096) -> Any` operates over a zero-copy `memoryview(data)` while slicing headers, converting only validated buffer slices into `bytes` / `bytearray` leaves.
  - Rejects: `len(view) < 14`, `len(view) > max_frame_bytes`, `magic != b"WCPB"`, `version != 1`, `flags != 0`, `json_len > max_json_bytes`, `10 + json_len + 4 > len(view)`, invalid UTF-8/JSON, `buf_count > max_buffers`, any buffer whose `offset + 4 + buf_len > len(view)`, trailing unconsumed bytes (`offset != len(view)`), unreferenced or out-of-range buffer indices, or invalid RFC 6901 pointers.
- **Length-prefixed stream framing (`encode_wcpb_stream_chunk` / `WcpbStreamDecoder`)**:
  - Stream envelopes carry `{"type": "item", "data": ..., "meta": ...}`, `{"type": "done"}`, or `{"type": "error", "code": int, "message": str, "data": ...}` as the `"rpc"` member inside a WCPB v1 frame, prefixed by `[4B frame_len (uint32 big-endian)]`.
  - `WcpbStreamDecoder` accumulates incoming `bytes` chunks in an internal `bytearray`, checks `frame_len <= max_frame_bytes` immediately upon reading the 4-byte prefix (preventing unbounded buffer growth before rejecting an oversized frame), yields decoded event dicts as complete frames arrive, and exposes `has_partial: bool` so `RpcHttpClient` fails the `RpcStream` with `RpcError` if the HTTP byte stream closes mid-frame or before `"done"`/`"error"`.
- **Worker codec unification**:
  - `webcompy/worker/_codec.py` re-exports `_FrameBuilder`, `pack_frame`, and `unpack_frame` directly from `webcompy.rpc._binary_codec`, keeping one battle-tested binary extraction and pointer-rehydration implementation across workers and server RPC.

### 2. Content Negotiation & 100% JSON/SSE Backward Compatibility

- **Unary & Batch over HTTP**:
  - Client (`RpcHttpClient.call`, `notify`, `batch`):
    - Encodes `params` with `_FrameBuilder`.
    - Sets default `Accept: application/vnd.webcompy.rpc-frame+bin, application/json` (preserving any extra `Accept` tokens if present).
    - If `len(req_buffers) > 0`, posts `encode_wcpb(...)` `bytes` with `Content-Type: application/vnd.webcompy.rpc-frame+bin`.
    - If `len(req_buffers) == 0`, posts `json.dumps(...)` `str` with `Content-Type: application/json` (identical to existing wire requests!).
    - `merge_extra_headers(extra, *, content_type="application/json", default_accept=None)` in `webcompy/rpc/_middleware.py` forces `Content-Type` back to the transport-selected `content_type` (`application/json` or `application/vnd.webcompy.rpc-frame+bin`) after merging `RpcContext.headers` so client `RpcMiddleware` still cannot corrupt wire framing.
  - Server (`_DispatcherASGIApp` in `webcompy_server/rpc/_dispatcher.py`):
    - Branches inbound request parsing on `Content-Type`: `application/vnd.webcompy.rpc-frame+bin` decodes via `decode_wcpb(body)` (`WcpbDecodeError` → HTTP `200` JSON-RPC `PARSE_ERROR` `-32700`); otherwise parses UTF-8 JSON as today.
    - Checks whether client `Accept` includes `application/vnd.webcompy.rpc-frame+bin` (or request arrived as `WCPB`). When supported, runs `dispatch_payload(..., result_encoder=frame_builder.encode_value)`.
    - **Dynamic non-binary downgrade**: If `len(res_buffers) == 0`, `_DispatcherASGIApp` emits standard `Content-Type: application/json` (`json.dumps(response)`), even when `Accept` advertised WCPB! It emits `Content-Type: application/vnd.webcompy.rpc-frame+bin` (`encode_wcpb(...)`) **only when `len(res_buffers) > 0` and the client accepts WCPB** (otherwise falling back to Base64 `encode_with_meta` JSON for generic third-party JSON-RPC clients).
- **`StreamingProcedure` over HTTP**:
  - Schema binary detection `_schema_has_binary(tp, registry)` inspects `result_type` / `result_schema` recursively (`bytes`, `bytearray`, `memoryview`, `Annotated`, `Union`, generic collections, and dataclass fields not overridden by custom `registry.meta_encoders`, with cycle detection).
  - When `_schema_has_binary(result_type, registry)` is `False` and outgoing `params` extracted zero binary buffers:
    - `RpcHttpClient.stream` uses `fetch_port.stream(...)` and `_DispatcherASGIApp` answers `Content-Type: text/event-stream` SSE — preserving 100% compatibility with every existing `FakeFetchPort(streams=...)` and `RpcMiddleware` SSE test!
  - When `_schema_has_binary(result_type, registry)` is `True` or outgoing `params` contains binary buffers:
    - `RpcHttpClient.stream` calls `fetch_port.stream_bytes(...)` with `Accept: application/vnd.webcompy.rpc-stream+bin, application/json` (sending request body as `WCPB` if `len(req_buffers) > 0`, else `application/json`).
    - `_DispatcherASGIApp` answers `200` with `Content-Type: application/vnd.webcompy.rpc-stream+bin` and `Cache-Control: no-store`, emitting `[4B frame_len][WCPB v1 frame]` chunks per yielded item followed by a `"done"` (or `"error"`) WCPB chunk. Pre-stream validation errors still answer `application/json`, which `RpcHttpClient.stream` reads from `ByteFetchStream` and surfaces as `RpcError` before yielding any item.
- **WebSocket Unary, Batch, Notify, Stream & Subscription (`RpcWsClient` & `create_rpc_ws_endpoint`)**:
  - Per-frame adaptive framing: both client and server inspect `len(buffers)` for each outbound envelope/event:
    - `len(buffers) == 0` → UTF-8 JSON **text frame** (`send(str)` / `websocket.send_text`).
    - `len(buffers) > 0` → `WCPB` v1 **binary frame** (`send(bytes)` / `websocket.send_bytes`).
  - Inbound dispatch accepts both `message.get("text")` (JSON) and `message.get("bytes")` (`decode_wcpb`, answering `PARSE_ERROR` `-32700` on `WcpbDecodeError`).
  - **Bounded stream backpressure**: `StreamCallHub._run` uses an `async def _on_item` bounded by a per-connection/per-stream pending-frame semaphore (default `16` frames) drained by `_Connection._drain` after `await websocket.send_bytes(...)` / `send_text(...)`, preventing unbounded server RAM growth when a fast database cursor or file generator outpaces a slow client socket, while never blocking control frames (`_webcompy.pong`, `_webcompy.stream_cancel`).

### 3. SSR Hydration Exclusion & Hybrid Runtime Zero-Relay Path

- **Why WCPB responses must never bake into `TransferFetchEntry`**:
  1. `TransferFetchEntry.body` is a UTF-8 JSON `str` serialized inside `<script type="application/json" id="__webcompy_data__">`. Baking binary WCPB bytes would either corrupt non-UTF-8 bytes or require Base64 expansion inside HTML.
  2. In `runtime_mode="micropython-worker"`, `<script id="__webcompy_data__">` is read on the main thread and forwarded inside the `boot_app` JSON control message to the Pyodide App Worker. Keeping WCPB responses out of `TransferFetchEntry` ensures binary datasets bypass the MicroPython main thread completely: on client boot, the App Worker's `BrowserFetchPort` fetches `application/vnd.webcompy.rpc-frame+bin` directly inside the Worker global scope and relays `bytes` buffers zero-copy via `Transferable` `ArrayBuffer`s over P2P `MessageChannel`s to `SqliteWorkerConnection` or `WorkerPoolExecutor`.
- **Implementation**:
  - In `ServerFetchPort.fetch()`, non-textual binary `Content-Type` responses store `text=""` alongside raw `content=res.content`.
  - In `ServerFetchPort.get_transfer_data()`, any cached response with `Content-Type` `application/vnd.webcompy.rpc-frame+bin`, `application/vnd.webcompy.rpc-stream+bin`, or any non-textual binary MIME type is skipped and omitted from the returned `dict[str, TransferFetchEntry]`. During SSR itself, in-process `RpcHttpClient` reads `response.content` to decode the WCPB response so SSR HTML still renders server-fetched data if invoked during SSR.

### 4. Network Port Binary Upgrades (`FetchPort`, `WebSocketPort`, `_globals.py`)

- **`_resolve_web_globals()` (`webcompy/ports/_browser/_globals.py`)**:
  - Add `Uint8Array=js_mod.Uint8Array` to the `SimpleNamespace` returned in Pyodide Web Worker contexts (`is_emscripten and is_worker`), matching main-thread availability for zero-copy JS `ArrayBuffer` ↔ Python `bytes` conversion and binary `fetch` / `WebSocket.send` bodies.
- **`BrowserFetchPort.fetch()` single-pass binary fast path**:
  - Parse `headers_dict` before reading the body.
  - Define `_is_textual_media_type(content_type: str) -> bool`: `True` when empty/missing, `text/*`, `application/json`, `application/*+json`, `application/xml`, `application/*+xml`, `application/javascript`, or `application/x-www-form-urlencoded`; `False` otherwise (including `application/vnd.webcompy.rpc-frame+bin` and `application/octet-stream`).
  - When `_is_textual_media_type` is `False`, call `array_buf = await res.arrayBuffer()` directly (`content = _js_buffer_to_bytes(array_buf)`, `text = ""`) **without calling `res.clone()` or `await res.text()`**.
  - When outgoing `body` is `bytes`, convert via `Uint8Array` / `ffi.to_js` cleanly so browser/worker `fetch` transmits exact raw bytes without PyProxy leakage.
- **`ByteFetchStream` and `FetchPort.stream_bytes()`**:
  - Add `ByteFetchStream(ABC)` (`status_code`, `headers`, `ok`, `close()`, `aclose()`, `AsyncIterator[bytes]`) and `_BufferedByteFetchStream` in `webcompy/ports/_fetch.py`, with default `FetchPort.stream_bytes()` falling back to `await self.fetch(...)` (`res.content or res.text.encode("utf-8")`).
  - Override `stream_bytes()` on `BrowserFetchPort` (`_BrowserByteFetchStream` reading `ReadableStreamDefaultReader` chunks directly to `bytes` with `AbortController`, no `TextDecoder`), `ServerFetchPort` (streaming `httpx` `aiter_bytes()` over `ASGITransport` or external client), `_MiddlewareFetchPort` (running `FetchMiddleware` at header-commit time), and `FakeFetchPort` (`byte_streams: dict[tuple[str, str], list[bytes]]`).
- **`WebSocketPort` binary support without breaking `use_websocket`**:
  - Widen `WebSocketConnection.send(self, data: str | bytes) -> None` and `WebSocketPort.open(..., on_binary: Callable[[bytes], None], ...)`.
  - In `BrowserWebSocketPort.open()`, set `ws.binaryType = "arraybuffer"`, convert non-`str` `event.data` `ArrayBuffer`s to `bytes` before invoking `on_binary(payload)` (supporting legacy 0-arg `on_binary` test callbacks gracefully via callback arity fallback if needed), and convert `bytes` in `BrowserWebSocketConnection.send()` to a JS `Uint8Array` view so native `WebSocket.send` emits a binary WebSocket frame.
  - In `webcompy/realtime/_registry.py` and `_ws.py`: `_WSSubscription` carries `accept_binary: bool = False`. Public `use_websocket()` defaults to `accept_binary=False` (receiving only `str` frames and emitting `_WS_BINARY_MSG` warning when an unexpected binary frame arrives with zero binary subscribers attached), while `RpcWsClient` attaches with `accept_binary=True` to send and receive both `str` and `bytes` frames over the shared auto-reconnecting socket!

## Risks / Trade-offs

- **[Risk] Existing `FakeFetchPort` / `RpcMiddleware` tests expecting `fetch_port.stream()` on `StreamingProcedure`** → Mitigated by activating `stream_bytes()` + `application/vnd.webcompy.rpc-stream+bin` only when `_schema_has_binary(result_type, registry)` is `True` or request `params` carries binary buffers; non-binary `StreamingProcedure`s continue calling `fetch_port.stream()` with `text/event-stream` untouched.
- **[Risk] Memory exhaustion from malicious `WCPB` length prefixes or fast server binary generators** → Mitigated by validating `max_frame_bytes`, `max_json_bytes`, and `max_buffers` on the 4-byte prefix before buffering in `decode_wcpb` / `WcpbStreamDecoder`, and bounding in-flight WebSocket stream frames in `StreamCallHub`.
- **[Risk] Pyodide JS `PyProxy` leak when passing `bytes` to `fetch` or `WebSocket.send`** → Mitigated by constructing a temporary JS `Uint8Array` copy/view via `_browser.Uint8Array` (exposed in both main-thread and worker `_globals.py`) rather than passing a persistent `PyProxy`.
