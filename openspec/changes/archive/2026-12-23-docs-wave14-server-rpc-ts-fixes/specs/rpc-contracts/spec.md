# Delta for rpc-contracts

## MODIFIED Requirements

### Requirement: notify shall send RpcCalls as fire-and-forget notifications [REQ-RPCCON-004]

- **Boundary**: `contract`

`notify` SHALL send zero or more `RpcCall` values as id-less JSON-RPC notifications in one round-trip; empty input returns `None` without I/O. Mixed transports, streaming/subscription calls, and custom transports lacking `RpcHttpClient`/`RpcWsClient`/notify-hook support SHALL raise `RpcError`. A single `notify(c)` sends a 1-element array `[envelope]`.

#### Scenario: [Contract] Single notify

- **WHEN** `c = add(client, AddParams(1, 1))` and `await notify(c)` runs against `RpcHttpClient`, `RpcWsClient`, or a notify-hook transport
- **THEN** a single-element JSON-RPC notification array without `id` SHALL be sent
- **AND** no result SHALL be returned

#### Scenario: [Contract] Multiple notify as one array

- **WHEN** two calls from one transport are passed to `await notify(c1, c2)`
- **THEN** one array payload of id-less envelopes SHALL be sent in one round-trip
- **AND** the server SHALL execute both procedures with no response body

#### Scenario: [Contract] Notify over a hook-based transport

- **WHEN** `await notify(c1, c2)` targets a transport exposing a notify dispatch hook
- **THEN** `notify` SHALL delegate both calls to that hook in one operation without returning results

#### Scenario: [Contract] Empty notify is a no-op

- **WHEN** `await notify()` with no calls is evaluated
- **THEN** no I/O SHALL occur and `None` SHALL be returned

#### Scenario: [Contract] Mixed transports are rejected in notify

- **WHEN** calls from two different transports are passed to `notify`
- **THEN** `RpcError` SHALL be raised indicating mixed transports

#### Scenario: [Contract] Streaming call is rejected in notify

- **WHEN** a `StreamingProcedure` result is passed to `notify`
- **THEN** `RpcError` SHALL be raised indicating streaming calls cannot be sent as notifications

#### Scenario: [Contract] Subscription call is rejected in notify

- **WHEN** a `Subscription` result is passed to `notify`
- **THEN** `RpcError` SHALL be raised indicating subscription calls cannot be sent as notifications

### Requirement: batch shall execute multiple RpcCalls in one round-trip [REQ-RPCCON-008]

- **Boundary**: `contract`

`batch` SHALL execute zero or more `RpcCall` values from `RpcHttpClient`, `RpcWsClient`, or a batch-hook transport in one round-trip (unsupported custom `RpcTransport` raises `RpcError`), returning results in order with overloads up to six heterogeneous calls. Empty input returns `()`; mixed transports or stream/subscription calls raise `RpcError`; `return_exceptions=True` embeds `RpcError`.

#### Scenario: [Contract] Heterogeneous batch over HTTP

- **WHEN** an `int` call and a `User` call from `RpcHttpClient` are passed to `await batch(c1, c2)`
- **THEN** one HTTP request with a JSON array SHALL be sent and the result SHALL be `tuple[int, User]` in input order

#### Scenario: [Contract] Batch over WebSocket

- **WHEN** two calls from an open `RpcWsClient` are passed to `await batch(c1, c2)`
- **THEN** one WebSocket array frame SHALL be sent and the result SHALL be `tuple[int, int]` in input order

#### Scenario: [Contract] Batch over a hook-based transport

- **WHEN** `await batch(c1, c2)` targets a transport exposing a batch dispatch hook
- **THEN** `batch` SHALL delegate both calls to that hook in one operation and return results in input order

#### Scenario: [Contract] return_exceptions surfaces per-call errors

- **WHEN** one succeeding and one failing call are passed with `return_exceptions=True`
- **THEN** the result SHALL be `(value, RpcError)` in input order without raising

#### Scenario: [Contract] Empty batch is a no-op

- **WHEN** `await batch()` with no calls is evaluated
- **THEN** no I/O SHALL occur and `()` SHALL be returned

#### Scenario: [Contract] Mixed transports are rejected

- **WHEN** calls from two different transports are passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating mixed transports

#### Scenario: [Contract] Streaming call is rejected in batch

- **WHEN** a `StreamingProcedure` result is passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating streaming calls cannot be batched

#### Scenario: [Contract] Subscription call is rejected in batch

- **WHEN** a `Subscription` result is passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating subscription calls cannot be batched
