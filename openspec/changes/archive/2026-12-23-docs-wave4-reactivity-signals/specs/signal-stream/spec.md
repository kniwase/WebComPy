# Spec Delta

## ADDED Requirements

### Requirement: to_signal shall bridge an iterable source into a Signal with a mandatory initial value [REQ-SIGSTR-001]

- **Boundary**: `api`

`to_signal(source, initial)` SHALL accept an async or plain iterable and return a result whose value signal starts at the mandatory `initial`, whose error signal starts as `None`, and whose finished signal starts as `False`. Consumption SHALL start at creation, and each item SHALL be assigned to the value signal.

#### Scenario: [API] Bridging an async generator into a signal

- **WHEN** a component creates `to_signal` over a source yielding `1`, `2`, `3` with initial `0`
- **THEN** the value signal SHALL be `0` immediately and SHALL become `1`, `2`, then `3` as items arrive

#### Scenario: [API] Equal consecutive items are not re-notified

- **WHEN** a source yields two consecutive equal items
- **THEN** the second assignment SHALL NOT notify consumers
- **AND** callers needing every occurrence SHALL use `to_reactive_list` or `to_async_iter`

#### Scenario: [API] Source exhaustion marks finished

- **WHEN** the source is exhausted without error
- **THEN** the finished signal SHALL be `True` and the error signal SHALL remain `None`

#### Scenario: [API] Plain sync iterable is accepted

- **WHEN** `to_signal([1, 2, 3], 0)` consumes a plain iterable
- **THEN** consumption SHALL yield control between items and the value signal SHALL settle at `3` with finished `True`

### Requirement: to_signal shall surface pump errors via an AsyncResult-style error signal [REQ-SIGSTR-002]

- **Boundary**: `api`

When the source raises, `to_signal` SHALL store the exception on the error signal, set finished to `True`, and stop consuming without propagating the exception. Cancellation through `aclose()` or component destroy SHALL stop consumption without setting the error signal.

#### Scenario: [API] Source raises mid-stream

- **WHEN** a source yields `1` and then raises `ValueError`
- **THEN** the value signal SHALL be `1`, the error signal SHALL hold that exception, and finished SHALL be `True`

#### Scenario: [API] Cancellation stops without error

- **WHEN** `aclose()` is called while consumption is waiting on the source
- **THEN** consumption SHALL stop, the error signal SHALL remain `None`, finished SHALL remain `False`, and no exception SHALL propagate

### Requirement: to_reactive_list shall accumulate items with optional drop-oldest capping [REQ-SIGSTR-003]

- **Boundary**: `api`

`to_reactive_list(source, maxlen=None)` SHALL accept an async or plain iterable and return a result whose items list appends every item in arrival order, preserving duplicates. With an integer `maxlen`, only the newest `maxlen` items SHALL be retained. Error, finished, and cancellation behavior SHALL match `to_signal`.

#### Scenario: [API] Accumulating a chat log

- **WHEN** a source yields `"hi"`, `"hi"`, `"bye"`
- **THEN** the items list SHALL equal `["hi", "hi", "bye"]`

#### Scenario: [API] maxlen keeps the newest items

- **WHEN** `to_reactive_list(source, maxlen=2)` consumes `1`, `2`, `3`
- **THEN** the items list SHALL equal `[2, 3]`

### Requirement: to_async_iter shall bridge signal updates into an async iterator [REQ-SIGSTR-004]

- **Boundary**: `api`

`to_async_iter(sig, emit_initial=False, maxlen=None)` SHALL yield signal updates in order, one item per notified update, with subscription beginning at creation. With `emit_initial=True` the first item SHALL be the current value when iteration begins. With an integer `maxlen`, a full pending queue SHALL drop its oldest item.

#### Scenario: [API] Consuming signal updates with async for

- **WHEN** a consumer iterates `to_async_iter(sig)` while the signal is set to `1`, then `2`
- **THEN** the consumer SHALL receive `1` and then `2`, in order

#### Scenario: [API] Equal consecutive writes produce no item

- **WHEN** the signal is set to the same value twice in a row
- **THEN** the iterator SHALL yield at most one item for those writes

#### Scenario: [API] emit_initial delivers the current value first

- **WHEN** `to_async_iter(sig, emit_initial=True)` is iterated while the signal value is `5`
- **THEN** the first item SHALL be `5`

#### Scenario: [API] Slow consumer with maxlen drops oldest

- **WHEN** `to_async_iter(sig, maxlen=2)` buffers updates `1`, `2`, `3` before the consumer awaits
- **THEN** the consumer SHALL receive `2` and then `3`

### Requirement: Bridges created in component setup shall be torn down on component destroy [REQ-SIGSTR-005]

- **Boundary**: `contract`

A bridge created during component setup SHALL register teardown on the component destroy lifecycle, cancelling consumption or removing the subscription. A bridge created outside setup SHALL remain active until `aclose()` is called, and no module-level registry SHALL retain it.

#### Scenario: [Contract] Component destroy cancels the bridge

- **WHEN** a bridge is created in setup and the component is destroyed
- **THEN** the bridge teardown SHALL run and no further updates SHALL be delivered

#### Scenario: [Contract] Standalone usage requires explicit aclose

- **WHEN** a bridge is created outside any component context over an infinite source
- **THEN** the bridge SHALL remain active until `aclose()` is called

### Requirement: Bridged results shall not participate in hydration transfer [REQ-SIGSTR-006]

- **Boundary**: `contract`

Signals and lists produced by these bridges are client-side derived views and SHALL NOT be collected into the hydration transfer payload during server-side rendering or static generation.

#### Scenario: [Contract] SSG output contains no bridged state

- **WHEN** a page using `to_signal` is statically generated
- **THEN** the hydration payload SHALL NOT contain the bridged value as transferable state

## REMOVED Requirements

### Requirement: to_signal shall bridge an iterable source into a Signal with a mandatory initial value
**Reason**: Replaced by the refreshed `REQ-SIGSTR-001` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-001` in ADDED Requirements above.

### Requirement: to_signal shall surface pump errors via an AsyncResult-style error signal
**Reason**: Replaced by the refreshed `REQ-SIGSTR-002` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-002` in ADDED Requirements above.

### Requirement: to_reactive_list shall accumulate items with optional drop-oldest capping
**Reason**: Replaced by the refreshed `REQ-SIGSTR-003` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-003` in ADDED Requirements above.

### Requirement: to_async_iter shall bridge signal updates into an async iterator
**Reason**: Replaced by the refreshed `REQ-SIGSTR-004` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-004` in ADDED Requirements above.

### Requirement: Bridges created in component setup shall be torn down on component destroy
**Reason**: Replaced by the refreshed `REQ-SIGSTR-005` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-005` in ADDED Requirements above.

### Requirement: Bridged results shall not participate in hydration transfer
**Reason**: Replaced by the refreshed `REQ-SIGSTR-006` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-SIGSTR-006` in ADDED Requirements above.
