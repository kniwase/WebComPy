## MODIFIED Requirements

### Requirement: Subscription contracts shall declare a shared infinite event stream

`Subscription(name, params_type, event_type, replay_size=256, *, scope="shared", partition_key=None)` SHALL validate dataclass `params_type`, `replay_size >= 1` (`bool` rejected), `scope` in `("shared", "connection")`, and `partition_key` as `None` or callable, raising `ValueError` when `scope="connection"` is combined with `partition_key`. Calling `subscription(transport, params)` SHALL invoke `transport.subscribe(name, params, event_type=event_type)` and return `RpcSubscription[E]`.

#### Scenario: replay_size declared on the contract

- **WHEN** `ticker = Subscription("ticker", TickerParams, Tick, replay_size=10)` is constructed
- **THEN** the contract SHALL store `replay_size=10`, `scope="shared"`, and `partition_key=None`
- **AND** binding it SHALL create a subscription buffer of size 10

#### Scenario: Subscription through a contract

- **WHEN** `ticker = Subscription("ticker", TickerParams, Tick)` and `sub = ticker(client, TickerParams("a"))` is evaluated with a conforming transport
- **THEN** `sub` SHALL be an `RpcSubscription[Tick]` produced by `client.subscribe("ticker", TickerParams("a"), event_type=Tick)`

#### Scenario: Declaring connection-scoped or partitioned Subscription contracts

- **WHEN** `priv = Subscription("inbox", InboxParams, Msg, scope="connection")` and `part = Subscription("feed", FeedParams, Item, partition_key=get_tenant)` are constructed
- **THEN** `priv.scope` SHALL be `"connection"` and `part.partition_key` SHALL be `get_tenant`
- **WHEN** `Subscription("bad", InboxParams, Msg, scope="connection", partition_key=get_tenant)` is constructed
- **THEN** `ValueError` SHALL be raised rejecting the contradictory combination

### Requirement: bind shall register contract implementations with signature validation

`ProcedureRegistry.bind(contract, impl=None, *, partition_key=None)` SHALL register (or return a decorator for) `Procedure`, `StreamingProcedure`, or `Subscription` implementations, requiring a single parameter matching `params_type`, non-generator return `result_type` for `Procedure`, generator element `result_type` for `StreamingProcedure`, and async-generator `AsyncIterator[T]`/`AsyncGenerator[T, None]` matching `event_type` for `Subscription`, flowing `replay_size`, `scope`, and `partition_key` to `SubscriptionInfo`.

#### Scenario: bind registers a matching implementation

- **WHEN** `app.rpc.bind(add, _add)` is called where `_add(p: AddParams) -> int` matches the contract
- **THEN** the procedure SHALL be registered and callable through the dispatcher

#### Scenario: Parameter mismatch is rejected at registration

- **WHEN** a `Procedure("add", AddParams, int)` is bound to a function taking a different parameter type
- **THEN** `bind` SHALL raise an error naming the offending parameter

#### Scenario: Result mismatch is rejected at registration

- **WHEN** a `Procedure("add", AddParams, int)` is bound to a function returning `str`
- **THEN** `bind` SHALL raise an error naming the return annotation

#### Scenario: Generator bound to a Procedure is rejected

- **WHEN** a generator function is bound to a `Procedure` contract
- **THEN** `bind` SHALL raise an error directing to `StreamingProcedure`

#### Scenario: Non-generator bound to a StreamingProcedure is rejected

- **WHEN** a plain function is bound to a `StreamingProcedure` contract
- **THEN** `bind` SHALL raise an error stating streaming contracts require generator functions

#### Scenario: Subscription element mismatch is rejected at registration

- **WHEN** a `Subscription("ticker", TickerParams, Tick)` is bound to an async generator annotated `-> AsyncIterator[Other]`
- **THEN** `bind` SHALL raise an error naming the element type

#### Scenario: Unannotated subscription element is rejected at registration

- **WHEN** a `Subscription` contract is bound to an async generator whose return annotation is missing, bare, or `object`
- **THEN** `bind` SHALL raise an error requiring a subscripted element annotation

#### Scenario: Decorator form binds the decorated function

- **WHEN** `@app.rpc.bind(produce)` decorates an async generator function matching the contract
- **THEN** the function SHALL be registered exactly as with the two-argument form

#### Scenario: Server-side partition_key supplied at bind time keeps shared contract module pure

- **WHEN** a shared schema module declares `feed = Subscription("feed", FeedParams, FeedEvent)` without importing server auth logic and the server binds `@app.rpc.bind(feed, partition_key=resolve_tenant)`
- **THEN** `app.rpc.get_subscription("feed").partition_key` SHALL be `resolve_tenant`
- **WHEN** `app.rpc.bind(add, _add, partition_key=resolve_tenant)` or `app.rpc.bind(conn_sub, _sub, partition_key=resolve_tenant)` (where `conn_sub.scope == "connection"`) is called
- **THEN** `WebComPyException` SHALL be raised
