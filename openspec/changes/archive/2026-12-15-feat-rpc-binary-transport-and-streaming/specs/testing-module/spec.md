## MODIFIED Requirements

### Requirement: webcompy.testing package shall provide a FakeWebSocketPort

`FakeWebSocketPort` SHALL implement `WebSocketPort` with an instance-local registry keyed by `(url, protocols)`, returning a handle whose `send(data: str | bytes)` records text and binary frames in order and whose `close()` unregisters idempotently. Scripted delivery helpers (`emit_message(url, text)`, `emit_binary(url, data=b"", protocols=None)`, `emit_open`, `emit_error`, `emit_close`) SHALL invoke snapshotted callbacks without network access.

#### Scenario: Scripted message delivery reaches subscribers

- **WHEN** `FakeWebSocketPort()` opens a connection for `"/ws"` with message and binary callbacks and `port.emit_message("/ws", "hello")` and `port.emit_binary("/ws", b"\x00WCPB")` are called
- **THEN** the recorded callbacks SHALL receive `"hello"` and `b"\x00WCPB"` respectively with no real network access

#### Scenario: Sent frames are recorded for assertions

- **WHEN** a test sends `handle.send("ping")` and `handle.send(b"\x01\x02")` through the fake
- **THEN** the fake SHALL record `["ping", b"\x01\x02"]` in that connection's sent-frames log

#### Scenario: Scripted close carries code and reason

- **WHEN** `port.emit_close("/ws", code=1006, reason="abnormal", was_clean=False)` is called
- **THEN** the recorded close callback SHALL receive the code, reason, and cleanliness

#### Scenario: Cleanup is idempotent and instance-local

- **WHEN** a connection's `close()` is called twice
- **THEN** no exception SHALL be raised
- **AND** scripted delivery on another `FakeWebSocketPort` instance SHALL NOT reach this connection's callbacks

### Requirement: FakeFetchPort shall implement stream with scripted chunks

`FakeFetchPort` SHALL implement `stream(...) -> FetchStream` (using `streams: dict[tuple[str, str], list[str]]` or falling back to canned `Response.text`) and `stream_bytes(...) -> ByteFetchStream` (using `byte_streams: dict[tuple[str, str], list[bytes]]` or falling back to canned `Response.content`), raising `KeyError` when unregistered and recording idempotent aborts on `close()`.

#### Scenario: Scripted chunks are yielded in order

- **WHEN** `FakeFetchPort(streams={("GET", "/s"): ["a", "b"]}, byte_streams={("POST", "/b"): [b"WCP", b"B"]})` streams `"/s"` via `stream()` and `"/b"` via `stream_bytes()`
- **THEN** `stream()` SHALL yield `"a"`, `"b"` and `stream_bytes()` SHALL yield `b"WCP"`, `b"B"` in order and finish

#### Scenario: Canned response degrades to a single chunk

- **WHEN** `FakeFetchPort(responses={("GET", "/s"): Response(text="xyz", content=b"\x89PNG", ...)})` is consumed via `stream()` or `stream_bytes()`
- **THEN** `stream()` SHALL yield `"xyz"` and `stream_bytes()` SHALL yield `b"\x89PNG"` as a single chunk

#### Scenario: Unregistered stream raises KeyError

- **WHEN** `FakeFetchPort().stream("/unknown")` or `FakeFetchPort().stream_bytes("/unknown")` is called
- **THEN** a `KeyError` SHALL be raised

#### Scenario: close records the abort

- **WHEN** `close()` is called on a `FakeFetchPort` `FetchStream` or `ByteFetchStream`
- **THEN** the abort SHALL be recorded for later assertion and subsequent iteration SHALL finish without yielding further chunks
