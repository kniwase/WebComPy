# Spec Delta

## ADDED Requirements

### Requirement: Procedure contracts shall declare a typed single-result RPC call [REQ-RPCCON-001]

- **Boundary**: `contract`

A `Procedure` contract SHALL store a name, a dataclass `params_type`, and a `result_type`, rejecting a reserved framework name prefix, a non-type argument, and a non-dataclass `params_type` at construction. Calling it SHALL return an awaitable `RpcCall` with no I/O until awaited; awaiting SHALL invoke `transport.call` and return the declared result type. Encoding SHALL remain in the transport.

#### Scenario: [Contract] Typed call through a contract

- **WHEN** `add = Procedure("add", AddParams, int)` and `await add(client, AddParams(2, 3))` runs against a conforming transport
- **THEN** the transport SHALL receive `("add", AddParams(2, 3))` with `result_type=int`
- **AND** the call SHALL resolve to `5` as an `int`

#### Scenario: [Contract] Procedure call returns an awaitable RpcCall

- **WHEN** `call_obj = add(client, AddParams(2, 3))` is evaluated
- **THEN** `call_obj` SHALL be an awaitable `RpcCall` without I/O having occurred
- **AND** `await call_obj` SHALL resolve to `5`
- **AND** `call_obj` SHALL be usable as an argument to `batch` and `notify`

#### Scenario: [Contract] Reserved names are rejected at construction

- **WHEN** a `Procedure` is constructed with a framework-reserved name
- **THEN** an error SHALL be raised identifying the reserved name

#### Scenario: [Contract] Contract construction validates type arguments

- **WHEN** `Procedure("add", P, R)` is constructed with a non-type `params_type` or `result_type`
- **THEN** an error SHALL be raised

#### Scenario: [Contract] Non-dataclass parameter type is rejected at construction

- **WHEN** `Procedure("echo", str, str)` is constructed with a non-dataclass `params_type`
- **THEN** an error SHALL be raised stating parameter types must be dataclasses

### Requirement: StreamingProcedure contracts shall declare a call-scoped typed stream [REQ-RPCCON-002]

- **Boundary**: `contract`

A `StreamingProcedure` contract SHALL store a name, a dataclass `params_type`, and a result element type, with the same name and type validation as `Procedure`. Calling it SHALL invoke `transport.stream(name, params, result_type=result_type)` and return the stream handle directly; the returned stream SHALL NOT be awaited as a call result.

#### Scenario: [Contract] Streaming call through a contract

- **WHEN** `produce = StreamingProcedure("produce", ProduceParams, Item)` and `produce(client, ProduceParams(2))` runs against a conforming transport
- **THEN** the result SHALL be the stream produced by `client.stream("produce", ProduceParams(2), result_type=Item)`

### Requirement: Subscription contracts shall declare a shared infinite event stream [REQ-RPCCON-003]

- **Boundary**: `contract`

A `Subscription` contract SHALL validate a dataclass `params_type`, `replay_size` of at least 1 with `bool` rejected, `scope` of `shared` or `connection`, and `partition_key` of `None` or callable, rejecting `connection` combined with `partition_key`. Calling it SHALL invoke `transport.subscribe` and return the subscription handle.

#### Scenario: [Contract] replay_size declared on the contract

- **WHEN** `ticker = Subscription("ticker", TickerParams, Tick, replay_size=10)` is constructed
- **THEN** the contract SHALL store `replay_size=10`, `scope="shared"`, and `partition_key=None`
- **AND** binding it SHALL create a subscription buffer of size 10

#### Scenario: [Contract] Subscription through a contract

- **WHEN** `ticker = Subscription("ticker", TickerParams, Tick)` and `ticker(client, TickerParams("a"))` runs against a conforming transport
- **THEN** the result SHALL be produced by `client.subscribe("ticker", TickerParams("a"), event_type=Tick)`

#### Scenario: [Contract] Declaring connection-scoped or partitioned Subscription contracts

- **WHEN** a `Subscription` is constructed with `scope="connection"` and another with a `partition_key` callable
- **THEN** each contract SHALL store its declared `scope` or `partition_key` value
- **WHEN** `scope="connection"` is combined with `partition_key`
- **THEN** `ValueError` SHALL be raised rejecting the contradictory combination

### Requirement: notify shall send RpcCalls as fire-and-forget notifications [REQ-RPCCON-004]

- **Boundary**: `contract`

`notify` SHALL send zero or more `RpcCall` values as id-less JSON-RPC notifications in one round-trip; empty input SHALL return `None` without I/O. Mixed transports, and streaming or subscription values, SHALL raise `RpcError`. A transport with a notify dispatch hook SHALL receive all calls in one delegation.

#### Scenario: [Contract] Single notify

- **WHEN** `c = add(client, AddParams(1, 1))` and `await notify(c)` runs against a conforming transport
- **THEN** one JSON-RPC notification SHALL be sent without `id`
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

### Requirement: RpcTransport shall define the transport surface consumed by contracts [REQ-RPCCON-005]

- **Boundary**: `contract`

An `RpcTransport` SHALL define `call`, `notify`, `stream`, and `subscribe` operations consumed by contracts, with the WebSocket client implementing all four. Transports SHALL own encoding and decoding and SHALL place encoded params as the object-form `params` member. Contracts SHALL remain transport-agnostic; callers SHALL use contracts, `batch`, and `notify`.

#### Scenario: [Contract] RpcWsClient conforms to the protocol

- **WHEN** an `RpcWsClient` is used as a contract transport
- **THEN** calls, streams, and subscriptions SHALL behave per the streaming and WebSocket capabilities

#### Scenario: [Contract] Params travel as the object form

- **WHEN** a contract call sends a dataclass params instance
- **THEN** the transport SHALL place the encoded instance in the envelope `params` member with no wrapper object

### Requirement: RpcHttpClient shall provide an HTTP transport for browser and server [REQ-RPCCON-006]

- **Boundary**: `contract`

An `RpcHttpClient` SHALL require no constructor arguments and SHALL provide `call`, `notify`, and `stream` over HTTP, resolving registry and ports from the current scope. During server rendering, calls SHALL dispatch in-process and be recorded for hydration, notifications SHALL NOT be recorded, and `stream` SHALL return a finished empty stream. `subscribe` SHALL raise `RpcError`.

#### Scenario: [Contract] HTTP call through RpcHttpClient bakes during SSR

- **WHEN** a component invokes a contract call through `RpcHttpClient` during server rendering
- **THEN** no network I/O SHALL occur
- **AND** the response SHALL be recorded in the hydration transfer cache

#### Scenario: [Contract] subscribe is rejected on RpcHttpClient

- **WHEN** `subscribe` is invoked on `RpcHttpClient`
- **THEN** `RpcError` SHALL be raised

### Requirement: RpcCall shall be the awaitable unit for Procedure calls, batch and notify [REQ-RPCCON-007]

- **Boundary**: `contract`

An `RpcCall` SHALL be the awaitable result of calling a `Procedure`, capturing name, params, result type, and transport without I/O. Awaiting SHALL delegate to `transport.call` exactly once; a second await SHALL raise `RuntimeError`. `RpcCall` SHALL be the only accepted element type for `batch` and `notify`, and SHALL have no truth value or length.

#### Scenario: [Contract] RpcCall is awaitable once

- **WHEN** `c = add(client, AddParams(2, 3))` and `await c` runs
- **THEN** the call SHALL be performed once and SHALL resolve to `5`

#### Scenario: [Contract] Double-await is rejected

- **WHEN** an already awaited `RpcCall` is awaited again
- **THEN** `RuntimeError` SHALL be raised indicating the call was already awaited

#### Scenario: [Contract] Truthiness is not available

- **WHEN** `bool(c)` is evaluated for an `RpcCall`
- **THEN** `TypeError` SHALL be raised indicating the call has no truth value

### Requirement: batch shall execute multiple RpcCalls in one round-trip [REQ-RPCCON-008]

- **Boundary**: `contract`

`batch` SHALL execute zero or more `RpcCall` values from one transport in a single round-trip and return results in input order, with typed overloads for up to six heterogeneous calls. Empty input SHALL return `()` without I/O. Mixed transports and streaming or subscription values SHALL raise `RpcError`; `return_exceptions=True` SHALL return `RpcError` entries in place of failed results.

#### Scenario: [Contract] Heterogeneous batch over HTTP

- **WHEN** an `int` call and a `User` call from `RpcHttpClient` are passed to `await batch(c1, c2)`
- **THEN** one HTTP request with a JSON array SHALL be sent and the result SHALL be `tuple[int, User]` in input order

#### Scenario: [Contract] Batch over WebSocket

- **WHEN** two calls from an open `RpcWsClient` are passed to `await batch(c1, c2)`
- **THEN** one WebSocket array frame SHALL be sent and the result SHALL be `tuple[int, int]` in input order

#### Scenario: [Contract] Batch over a hook-based transport

- **WHEN** `batch` targets a transport exposing a batch dispatch hook
- **THEN** `batch` SHALL delegate execution to that hook and return the typed tuple in input order

#### Scenario: [Contract] return_exceptions surfaces per-call errors

- **WHEN** one succeeding and one failing call are passed with `return_exceptions=True`
- **THEN** the result SHALL be `(value, RpcError)` in input order without raising

#### Scenario: [Contract] Mixed transports are rejected

- **WHEN** calls from two different transports are passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating mixed transports

#### Scenario: [Contract] Streaming call is rejected in batch

- **WHEN** a `StreamingProcedure` result is passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating streaming calls cannot be batched

#### Scenario: [Contract] Subscription call is rejected in batch

- **WHEN** a `Subscription` result is passed to `batch`
- **THEN** `RpcError` SHALL be raised indicating subscription calls cannot be batched

#### Scenario: [Contract] Empty batch is a no-op

- **WHEN** `await batch()` with no calls is evaluated
- **THEN** no I/O SHALL occur and `()` SHALL be returned

### Requirement: bind shall register contract implementations with signature validation [REQ-RPCCON-009]

- **Boundary**: `contract`

`bind` SHALL register, or return a decorator registering, implementations for `Procedure`, `StreamingProcedure`, and `Subscription` contracts. Each SHALL have one parameter matching `params_type`; `Procedure` SHALL reject generators, `StreamingProcedure` SHALL require a generator with matching element, and `Subscription` SHALL require an async generator with matching concrete event element.

#### Scenario: [Contract] bind registers a matching implementation

- **WHEN** a contract is bound to an implementation whose parameter and return annotations match the contract
- **THEN** the procedure SHALL be registered and callable through the dispatcher

#### Scenario: [Contract] Parameter mismatch is rejected at registration

- **WHEN** a `Procedure` is bound to a function taking a different parameter type
- **THEN** an error SHALL be raised naming the offending parameter

#### Scenario: [Contract] Result mismatch is rejected at registration

- **WHEN** a `Procedure("add", AddParams, int)` is bound to a function returning `str`
- **THEN** an error SHALL be raised naming the return annotation

#### Scenario: [Contract] Generator bound to a Procedure is rejected

- **WHEN** a generator function is bound to a `Procedure` contract
- **THEN** an error SHALL be raised directing the caller to `StreamingProcedure`

#### Scenario: [Contract] Non-generator bound to a StreamingProcedure is rejected

- **WHEN** a plain function is bound to a `StreamingProcedure` contract
- **THEN** an error SHALL be raised stating streaming contracts require generator functions

#### Scenario: [Contract] Subscription element mismatch is rejected at registration

- **WHEN** a `Subscription` is bound to an async generator annotated with a different element type
- **THEN** an error SHALL be raised naming the element type

#### Scenario: [Contract] Unannotated subscription element is rejected at registration

- **WHEN** a `Subscription` is bound to an async generator whose return annotation is missing, bare, or `object`
- **THEN** an error SHALL be raised requiring a subscripted element annotation

#### Scenario: [Contract] Decorator form binds the decorated function

- **WHEN** the decorator form of `bind` decorates a matching async generator function
- **THEN** the function SHALL be registered exactly as with the two-argument form

#### Scenario: [Contract] Server-side partition_key supplied at bind time keeps shared contract module pure

- **WHEN** a shared contract module declares a `Subscription` without server logic and the server binds it with `partition_key` at bind time
- **THEN** the registered subscription SHALL store that bind-time `partition_key`
- **WHEN** `partition_key` is supplied for a `Procedure` or a connection-scoped `Subscription`
- **THEN** an error SHALL be raised rejecting the combination

### Requirement: Contract schema modules shall import only client-safe core [REQ-RPCCON-010]

- **Boundary**: `contract`

Contract objects SHALL be defined in dependency-neutral schema modules inside the app package that import only client-safe core modules, dataclasses, typing, and sibling schema modules. Schema modules SHALL NOT import server-only modules or server frameworks; server implementations SHALL live in separate server-only modules importing the schema module.

#### Scenario: [Contract] Schema module imports only client-safe core

- **WHEN** a schema module containing only contract definitions and core imports is shipped to the browser bundle
- **THEN** the module SHALL import successfully in the browser
- **AND** the bundle SHALL NOT include server-only dependencies

### Requirement: Contracts shall not require a DI scope or app context [REQ-RPCCON-011]

- **Boundary**: `contract`

Contract construction and invocation SHALL NOT require an active DI scope or app instance. Contract objects SHALL be constructible at module import time and SHALL delegate all environment-dependent work to the explicitly passed transport; the app registry and ports SHALL be resolved inside the transport layer, not inside contracts.

#### Scenario: [Contract] Contracts are constructible at module import time

- **WHEN** a schema module is imported before any app or DI scope exists
- **THEN** `Procedure`, `StreamingProcedure`, and `Subscription` objects SHALL construct without error

## REMOVED Requirements

### Requirement: Procedure contracts shall declare a typed single-result RPC call

### Requirement: StreamingProcedure contracts shall declare a call-scoped typed stream

### Requirement: Subscription contracts shall declare a shared infinite event stream

### Requirement: notify shall send RpcCalls as fire-and-forget notifications

### Requirement: RpcTransport shall define the transport surface consumed by contracts

### Requirement: RpcHttpClient shall provide an HTTP transport for browser and server

### Requirement: RpcCall shall be the awaitable unit for Procedure calls, batch and notify

### Requirement: batch shall execute multiple RpcCalls in one round-trip

### Requirement: bind shall register contract implementations with signature validation

### Requirement: Contract schema modules shall import only client-safe core

### Requirement: Contracts shall not require a DI scope or app context
