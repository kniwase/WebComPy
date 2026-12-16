## MODIFIED Requirements

### Requirement: WebSocketPort ABC shall exist in the port hierarchy

`WebSocketPort` in `webcompy.ports` SHALL open connections for a URL and optional subprotocols, delivering lifecycle transitions, text frames (`on_message(str)`), and binary frames (`on_binary(bytes)`) to callbacks without importing component modules, and returning a `WebSocketConnection` exposing `send(data: str | bytes)` and `close()`. `BrowserWebSocketPort` SHALL configure `ws.binaryType = "arraybuffer"`, convert binary `ArrayBuffer` frames to `bytes`, and send `bytes` via `Uint8Array`.

#### Scenario: WebSocketPort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `WebSocketPort` SHALL be accessible

#### Scenario: WebSocketPort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `WebSocketPort` directly
- **THEN** Python SHALL raise `TypeError` due to abstract methods

#### Scenario: Browser implementation wraps native WebSocket

- **WHEN** the browser `WebSocketPort` opens a connection
- **THEN** it SHALL construct a native `WebSocket` with `binaryType = "arraybuffer"` for the given URL and protocols, forward text (`on_message`), binary `bytes` (`on_binary`), close, and error events, send `str` as text frames and `bytes` via `Uint8Array` as binary frames, and remove listeners and destroy FFI proxies on `close()`

#### Scenario: Port does not depend on the component module

- **WHEN** the websocket port module is imported
- **THEN** it SHALL not import `webcompy.components._component` or any component class

### Requirement: Network Web API browser ports shall support Pyodide Web Worker global scope

`BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` SHALL operate on both the PyScript main thread (`ENVIRONMENT == "pyscript"`) and inside a Pyodide Web Worker (`IS_EMSCRIPTEN` and `IS_WORKER`), resolving `fetch`, `Headers`, `AbortController`, `TextDecoder`, `Uint8Array`, `WebSocket`, `EventSource`, and FFI helpers from `DedicatedWorkerGlobalScope`. CPython and server-side Emscripten (`IS_WORKER == False`, `ENVIRONMENT == "other"`) SHALL still raise `WebComPyException`.

#### Scenario: BrowserFetchPort, BrowserWebSocketPort, and BrowserEventSourcePort operate in a PyScript Web Worker

- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed inside a Pyodide Web Worker (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`)
- **THEN** instantiation SHALL succeed without accessing `window` or `document`, expose `Uint8Array` for binary conversions, and delegate to worker global `fetch`, `WebSocket`, and `EventSource` APIs

#### Scenario: Server-side Emscripten still rejects browser network ports

- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed in a server-side Emscripten runtime (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`) or standard CPython
- **THEN** `WebComPyException` SHALL be raised

## ADDED Requirements

### Requirement: FetchPort SHALL provide stream_bytes returning ByteFetchStream and a single-pass binary fetch fast path

`webcompy.ports` SHALL define `ByteFetchStream` (`status_code`, `headers`, `ok`, `close()`, `aclose()`, `AsyncIterator[bytes]`) and `FetchPort.stream_bytes(...)` (buffered default; `ReadableStream` without `TextDecoder` on `BrowserFetchPort`; incremental `httpx` bytes on `ServerFetchPort`). `BrowserFetchPort.fetch()` SHALL skip `res.clone()` and `res.text()` (`text=""`) via single-pass `await res.arrayBuffer()` on non-textual binary `Content-Type` responses.

#### Scenario: BrowserFetchPort.fetch reads binary Content-Type responses via single-pass arrayBuffer without clone or text decoding

- **WHEN** `BrowserFetchPort.fetch()` receives a response with `Content-Type: application/vnd.webcompy.rpc-frame+bin` or `application/octet-stream` containing non-UTF-8 bytes
- **THEN** it SHALL NOT call `res.clone()` or `res.text()`, SHALL read `await res.arrayBuffer()` once into `response.content`, and SHALL set `response.text == ""`

#### Scenario: FetchPort.stream_bytes yields raw binary chunks without UTF-8 TextDecoder corruption and aborts on close

- **WHEN** `fetch_port.stream_bytes("/rpc", method="POST", body=b"...")` streams arbitrary binary chunks (including invalid UTF-8 byte sequences) and `close()` is called mid-stream
- **THEN** yielded chunks SHALL preserve exact raw `bytes` without UTF-8 replacement corruption, and `close()` SHALL abort the request and cancel the reader idempotently
