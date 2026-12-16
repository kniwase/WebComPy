## ADDED Requirements

### Requirement: WcpbStreamDecoder SHALL reassemble length-prefixed binary stream frames across arbitrary chunk boundaries

`RpcHttpClient.stream` SHALL decode `application/vnd.webcompy.rpc-stream+bin` responses via `WcpbStreamDecoder`, reassembling `[4B uint32 BE frame_len][WCPB v1 frame]` chunks across arbitrary split or coalesced byte boundaries, rejecting `frame_len > max_frame_bytes` on reading the 4-byte prefix, mapping `"error"` frames to `RpcError`, finishing on `"done"`, and failing `RpcStream` if the stream ends truncated or without a terminal frame.

#### Scenario: Binary stream items split across single-byte and multi-frame network chunks decode in order

- **WHEN** a server emits two WCPB `"item"` chunks and a `"done"` chunk over `application/vnd.webcompy.rpc-stream+bin` and network delivery splits the bytes mid-header and mid-buffer across multiple `ByteFetchStream` reads
- **THEN** `RpcStream` iteration SHALL yield both reconstructed binary items in exact order and transition `.state` to `RpcStreamState.CLOSED`

#### Scenario: Truncated binary stream or oversized length prefix fails RpcStream deterministically

- **WHEN** an `application/vnd.webcompy.rpc-stream+bin` response closes mid-frame (or declares a `frame_len` exceeding `max_frame_bytes`)
- **THEN** iterating `RpcStream` SHALL raise `RpcError`, transition `.state` to `RpcStreamState.FAILED`, and close the underlying `ByteFetchStream`
