## ADDED Requirements

### Requirement: WebSocket RPC SHALL adaptively send WCPB binary frames for binary payloads with bounded stream backpressure

`RpcWsClient` and `create_rpc_ws_endpoint` (`StreamCallHub`, `SubscriptionHub`) SHALL send UTF-8 JSON text frames when outbound payloads extract zero binary buffers and `WCPB` v1 binary WebSocket frames when one or more binary buffers exist across unary, batch, notify, stream, and subscription frames. Malformed inbound WCPB frames SHALL answer `-32700`, and `StreamCallHub` SHALL bound in-flight outbound stream frames without blocking control frames.

#### Scenario: Adaptive text and WCPB binary framing across WebSocket unary, batch, stream, and subscription operations

- **WHEN** `RpcWsClient` issues a scalar `Procedure` call followed by a binary `Procedure` call, a mixed `batch(...)`, or a `StreamingProcedure` yielding `bytes`-bearing items
- **THEN** zero-binary frames SHALL be transmitted as text WebSocket frames while binary-bearing requests, responses, and `_webcompy.event` frames SHALL be transmitted as WCPB v1 binary WebSocket frames and decoded without Base64

#### Scenario: Fast binary WebSocket stream applies backpressure and cancels cleanly without starving ping or stream_cancel

- **WHEN** a WebSocket `StreamingProcedure` yields large binary chunks faster than the socket drains and the client sends `_webcompy.ping` or `_webcompy.stream_cancel`
- **THEN** server-side stream item buffering SHALL remain bounded by the pending-frame limit while `_webcompy.pong` and `_webcompy.stream_cancel` still process and close the generator promptly
