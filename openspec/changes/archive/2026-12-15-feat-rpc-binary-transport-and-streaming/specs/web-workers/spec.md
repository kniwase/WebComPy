## MODIFIED Requirements

### Requirement: Worker framing shall offload binary leaves via Transferable sidecar buffers

`webcompy.worker._codec` SHALL delegate `_FrameBuilder`, `pack_frame`, and `unpack_frame` to `webcompy.rpc._binary_codec`, extracting `bytes`, `bytearray`, and `memoryview` leaves into ordered sidecar buffers paired with an RFC 6901 JSON Pointer `"bin"` map (`{"rpc": ..., "bin": ...}`) without mutating `BUILTIN_META_TAGS`, enabling zero-copy `Transferable` relay of server WCPB `bytes` from an App Worker directly to peer workers without MicroPython main-thread binary relay.

#### Scenario: Binary payloads avoid base64 overhead and round-trip with preserved types

- **WHEN** parameters or return values contain `bytes`, `bytearray`, or `memoryview` values at top-level or nested inside containers or dataclasses
- **THEN** the shared codec SHALL extract each binary value into the transfer buffer list with a JSON Pointer entry and rehydrate it on receipt without base64 encoding

#### Scenario: Non-binary payloads pass empty transfer buffer lists

- **WHEN** a request or response contains no `bytes`, `bytearray`, or `memoryview` leaves
- **THEN** the transfer buffer list SHALL be empty and `BUILTIN_META_TAGS` metadata SHALL remain unchanged

#### Scenario: Hybrid App Worker relays WCPB binary payloads zero-copy to peer workers without MicroPython main-thread involvement

- **WHEN** an application running in `runtime_mode="micropython-worker"` receives a binary `WCPB` response in the Pyodide App Worker and passes its `bytes` payload to a `WebWorker` or `WorkerPoolExecutor`
- **THEN** the binary payload SHALL transfer directly over the P2P `MessageChannel` as a `Transferable` `ArrayBuffer` without traversing the MicroPython main thread
