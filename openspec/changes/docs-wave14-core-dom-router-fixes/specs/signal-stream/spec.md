# Delta for signal-stream

## MODIFIED Requirements

### Requirement: to_reactive_list shall accumulate items with optional drop-oldest capping [REQ-SIGSTR-003]

- **Boundary**: `api`

`to_reactive_list(source, *, maxlen=None)` SHALL accept an async or plain iterable and return a result whose items list appends every item in arrival order, preserving duplicates. With an integer `maxlen`, only the newest `maxlen` items SHALL be retained. Error, finished, and cancellation behavior SHALL match `to_signal`.

#### Scenario: [API] Accumulating a chat log

- **WHEN** a source yields `"hi"`, `"hi"`, `"bye"`
- **THEN** the items list SHALL equal `["hi", "hi", "bye"]`

#### Scenario: [API] maxlen keeps the newest items

- **WHEN** `to_reactive_list(source, maxlen=2)` consumes `1`, `2`, `3`
- **THEN** the items list SHALL equal `[2, 3]`

### Requirement: to_async_iter shall bridge signal updates into an async iterator [REQ-SIGSTR-004]

- **Boundary**: `api`

`to_async_iter(sig, *, emit_initial=False, maxlen=None)` SHALL yield signal updates in order, one item per notified update, with subscription beginning at creation. With `emit_initial=True` the first item SHALL be the current value when iteration begins. With an integer `maxlen`, a full pending queue SHALL drop its oldest item.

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
