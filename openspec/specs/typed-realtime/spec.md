# Typed Realtime

## Purpose

Realtime applications exchange structured messages (dataclasses), not raw text. WebComPy already owns the serialization stack — schema-driven `from_json`, framework-neutral `encode_with_meta` + body wire mode, and the json-rpc allowlist pattern for safe type-tag decoding — but none of it was wired into the realtime composables. `typed-realtime` layers typed message send/receive onto `use_websocket`: the `message_type` contract, the typed-response body wire envelope, strict-by-default schema reconstruction with skip-on-error `.last_error` surfacing, and an app-scoped realtime type allowlist. SSR and hydration behavior are unchanged from `websocket-composable`.

## Requirements

### Requirement: use_websocket shall support typed messages via message_type [REQ-TREAL-001]

- **Boundary**: `api`

When `message_type=T` is passed to `use_websocket`, the returned handle SHALL be an `AsyncIterator[T]` whose `send()` accepts instances of `T`. Other raw-handle behavior SHALL be unchanged. With `message_type=None` (the default), the handle SHALL behave as the raw text handle. A non-dataclass `message_type` SHALL raise an error at call time.

#### Scenario: [API] Typed iteration

- **WHEN** `ws = use_websocket("/ws", message_type=ChatMessage)` for a dataclass `ChatMessage(user: str, text: str)` and a frame `{"user": "ada", "text": "hi"}` arrives
- **THEN** the iterator SHALL yield a `ChatMessage(user="ada", text="hi")` instance, not a `str` or `dict`

#### Scenario: [API] Typed send

- **WHEN** `ws.send(ChatMessage(user="ada", text="hi"))` is called while connected
- **THEN** exactly one text frame SHALL be sent whose body decodes to the payload fields plus a `__webcompy_transfer_meta__` member (an empty mapping when no field carries type metadata)

#### Scenario: [API] Non-dataclass message_type is rejected

- **WHEN** `use_websocket("/ws", message_type=list[int])` is called
- **THEN** a `TypeError` SHALL be raised stating that typed realtime messages require a dataclass target

### Requirement: Typed frames shall use the typed-response body wire envelope [REQ-TREAL-002]

- **Boundary**: `contract`

Each frame SHALL be one JSON object with payload fields plus a top-level `__webcompy_transfer_meta__` member. On receive the member SHALL be split off, validated against builtin and registered tags only, and the payload reconstructed as `message_type`; restored values SHALL pass through unchanged. `datetime`, `UUID`, `Decimal`, Enum, and registered fields SHALL round-trip as their declared types.

#### Scenario: [Contract] Metadata field round trip

- **WHEN** a dataclass `Event(name: str, at: datetime)` is sent and received through typed handles
- **THEN** the receiver SHALL reconstruct `at` as a `datetime` instance, not a `str`

#### Scenario: [Contract] Envelope shape

- **WHEN** a typed message is sent
- **THEN** the frame SHALL be a single JSON object containing the payload fields and the `__webcompy_transfer_meta__` member

### Requirement: Malformed typed frames shall be skipped and surfaced on last_error without killing the stream [REQ-TREAL-003]

- **Boundary**: `api`

A frame failing JSON parsing, reconstruction, or tag validation SHALL NOT be yielded. The failure SHALL be recorded on `.last_error` and emitted as a warning; the subscription and connection SHALL stay alive, valid frames SHALL still be delivered, and a successful frame SHALL reset `.last_error` to `None`. Decoder errors outside `ValueError`/`TypeError` SHALL propagate to the consumer.

#### Scenario: [API] Bad frame is skipped

- **WHEN** frames `"not json"`, then a valid `ChatMessage` frame arrive on a typed handle
- **THEN** the first frame SHALL set `.last_error` and yield nothing
- **AND** the second frame SHALL be yielded normally and SHALL reset `.last_error` to `None`

#### Scenario: [API] Unknown type tag is rejected, never resolved by name

- **WHEN** a frame's meta member references an unregistered type tag
- **THEN** the frame SHALL be skipped with `.last_error` set
- **AND** no class SHALL be imported or resolved from the wire tag

#### Scenario: [API] Decode-path programming errors surface to the consumer

- **WHEN** a registered decoder raises an exception outside `ValueError`/`TypeError` (such as `RuntimeError`) while decoding a frame
- **THEN** the exception SHALL propagate to the consumer instead of being skipped or recorded on `.last_error`

#### Scenario: [API] Non-mapping meta member is rejected

- **WHEN** a frame's `__webcompy_transfer_meta__` member is a non-mapping value such as `""`, `0`, or `[]`
- **THEN** the frame SHALL be skipped with `.last_error` set

### Requirement: Typed reconstruction shall be strict by default [REQ-TREAL-004]

- **Boundary**: `api`

Receive-side reconstruction SHALL use `strict=True` unless the caller passes `strict=False`. In strict mode, frames with missing declared fields or undeclared extra fields SHALL be skipped via the skip-on-error path. With `strict=False`, reconstruction SHALL use lenient coercion instead.

#### Scenario: [API] Extra field rejected in strict mode

- **WHEN** a frame contains a field not declared on `message_type` and `strict=True`
- **THEN** the frame SHALL be skipped with `.last_error` set

#### Scenario: [API] Lenient mode opts in

- **WHEN** the same frame arrives on a handle created with `strict=False`
- **THEN** the frame SHALL be reconstructed leniently and yielded

### Requirement: The realtime type allowlist shall be app-scoped and follow the json-rpc allowlist pattern [REQ-TREAL-005]

- **Boundary**: `api`

`register_realtime_type_handler(cls, encoder, decoder)` SHALL be importable from `webcompy` and `webcompy.realtime` and SHALL store handlers in the app DI scope registry, never module-global. Encoding SHALL use registered encoders; decoding SHALL accept only builtin and registered tags. With no app DI scope, registration SHALL emit a `UserWarning` and be a no-op.

#### Scenario: [API] Custom type round trip

- **WHEN** `register_realtime_type_handler(Money, encode, decode)` is called within an app DI scope and a dataclass with a `Money` field is sent and received
- **THEN** the field SHALL round-trip as a `Money` instance

#### Scenario: [API] Registration outside a DI scope warns

- **WHEN** `register_realtime_type_handler(...)` is called with no app DI scope
- **THEN** a `UserWarning` SHALL be emitted and the registration SHALL be a no-op

### Requirement: Typed realtime shall not participate in hydration transfer [REQ-TREAL-006]

- **Boundary**: `contract`

Typed messages, `.last_error`, and allowlist registrations SHALL NOT be collected into the hydration transfer payload. During SSR/SSG the typed handle SHALL fall back as the raw handle does: empty iteration, `CLOSED` state, and a warning.

#### Scenario: [Contract] SSG output contains no typed realtime state

- **WHEN** a page using `use_websocket(url, message_type=T)` is statically generated
- **THEN** the hydration payload SHALL contain no typed message, error, or allowlist entry
