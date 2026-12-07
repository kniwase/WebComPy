## MODIFIED Requirements

### Requirement: notify shall send RpcCalls as fire-and-forget notifications

`notify(*calls: RpcCall)` (importable from `webcompy.rpc`) SHALL send 0 or more `RpcCall`s as JSON-RPC notifications (envelopes without `id`) in one round-trip over `RpcHttpClient`, `RpcWsClient`, or any transport implementing `_dispatch_notify(calls)` (including `WorkerClient`). Mixed transports, empty batches with I/O, or streaming/subscription calls SHALL be handled identically: empty input returns `None` without I/O, mixed transports raise `RpcError`, and streaming or subscription calls raise `RpcError`.

#### Scenario: Single notify

- **WHEN** `c = add(client, AddParams(1, 1))` and `await notify(c)` is evaluated with a conforming transport
- **THEN** one JSON-RPC notification SHALL be sent without `id`
- **AND** no result SHALL be returned

#### Scenario: Multiple notify as one array

- **WHEN** `c1 = add(client, AddParams(1, 0))` and `c2 = add(client, AddParams(2, 0))` and `await notify(c1, c2)` is evaluated
- **THEN** one HTTP POST with a JSON array of id-less envelopes (or one WebSocket array frame) SHALL be sent
- **AND** the server SHALL execute both procedures with no response body

#### Scenario: Notify over a hook-based transport such as WorkerClient

- **WHEN** `await notify(c1, c2)` is evaluated with calls targeting a transport exposing `_dispatch_notify` (such as `WorkerClient`)
- **THEN** `notify` SHALL delegate the calls to `_dispatch_notify(calls)` in one worker frame without returning results

#### Scenario: Empty notify is a no-op

- **WHEN** `await notify()` with no calls is evaluated
- **THEN** no I/O SHALL occur and `None` SHALL be returned

#### Scenario: Mixed transports are rejected in notify

- **WHEN** `c_http = add(http_client, AddParams(1, 0))` and `c_ws = add(ws_client, AddParams(1, 0))` and `await notify(c_http, c_ws)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating mixed transports

#### Scenario: Streaming call is rejected in notify

- **WHEN** `c = produce(client, ProduceParams(2))` for a `StreamingProcedure` and `await notify(c)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating streaming calls cannot be sent as notifications

#### Scenario: Subscription call is rejected in notify

- **WHEN** `c = ticker(client, TickerParams("a"))` for a `Subscription` and `await notify(c)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating subscription calls cannot be sent as notifications

### Requirement: batch shall execute multiple RpcCalls in one round-trip

`batch(*calls: RpcCall, return_exceptions=False)` (importable from `webcompy.rpc`) SHALL execute 0 or more `RpcCall`s in a single round-trip over `RpcHttpClient`, `RpcWsClient`, or any transport implementing `_dispatch_batch(calls, *, return_exceptions=False)` (including `WorkerClient`). Empty batches return `()`, mixed transports or streaming/subscription calls raise `RpcError`, 0..6 typed overloads plus a variadic fallback preserve return types, and `return_exceptions=True` returns `R | RpcError` entries in input order.

#### Scenario: Heterogeneous batch over HTTP

- **WHEN** `c1 = add(http_client, AddParams(1, 0))` and `c2 = get_user(http_client, GetUserParams(id=1))` and `await batch(c1, c2)` is evaluated
- **THEN** one HTTP POST with a JSON array SHALL be sent and the result SHALL be `tuple[int, User]` in input order

#### Scenario: Batch over WebSocket

- **WHEN** `c1 = add(ws_client, AddParams(1, 0))` and `c2 = add(ws_client, AddParams(2, 0))` and `await batch(c1, c2)` is evaluated over an open `RpcWsClient`
- **THEN** one WebSocket array frame SHALL be sent and the result SHALL be `tuple[int, int]` in input order

#### Scenario: Batch over a hook-based transport such as WorkerClient

- **WHEN** `await batch(c1, c2, return_exceptions=return_exceptions)` targets a transport exposing `_dispatch_batch` (such as `WorkerClient`)
- **THEN** `batch` SHALL delegate execution to `_dispatch_batch(calls, return_exceptions=return_exceptions)` and return the typed tuple in input order

#### Scenario: return_exceptions surfaces per-call errors

- **WHEN** `c_ok = add(client, AddParams(1, 0))` and `c_missing = add(client, AddParams(999, 0))` targeting an unbound path and `await batch(c_ok, c_missing, return_exceptions=True)` is evaluated
- **THEN** the result SHALL be `(value, RpcError(...))` in input order without raising

#### Scenario: Mixed transports are rejected

- **WHEN** `c_http = add(http_client, AddParams(1, 0))` and `c_ws = add(ws_client, AddParams(1, 0))` and `await batch(c_http, c_ws)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating mixed transports

#### Scenario: Streaming call is rejected in batch

- **WHEN** `c = produce(http_client, ProduceParams(2))` for a `StreamingProcedure` and `await batch(c)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating streaming calls cannot be batched

#### Scenario: Subscription call is rejected in batch

- **WHEN** `c = ticker(ws_client, TickerParams("a"))` for a `Subscription` and `await batch(c)` is evaluated
- **THEN** `RpcError` SHALL be raised indicating subscription calls cannot be batched

#### Scenario: Empty batch is a no-op

- **WHEN** `await batch()` with no calls is evaluated
- **THEN** no I/O SHALL occur and `()` SHALL be returned
