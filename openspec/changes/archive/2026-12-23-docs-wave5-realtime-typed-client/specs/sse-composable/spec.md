# Spec Delta

## ADDED Requirements

### Requirement: use_event_source shall return a connection handle that is an async iterator of SSEvent [REQ-SSE-001]

- **Boundary**: `api`

`use_event_source` SHALL be importable from `webcompy` and `webcompy.realtime` and SHALL return a handle that is an `AsyncIterator[SSEvent]`, preserves duplicates in arrival order, exposes `state` as a `Signal[ConnectionState]` (`CONNECTING`/`OPEN`/`RECONNECTING`/`CLOSED`), and exposes `close()`. It SHALL NOT register a hydration-transfer entry.

#### Scenario: [API] Iterating received events

- **WHEN** a component calls `es = use_event_source("/events")` and the server sends two identical `message` events with data `"ping"`
- **THEN** `async for ev in es:` SHALL yield both events
- **AND** each yielded item SHALL be an `SSEvent`

#### Scenario: [API] State is a signal

- **WHEN** the underlying connection opens
- **THEN** `es.state.value` SHALL become `ConnectionState.OPEN`
- **AND** subscribers of `es.state` SHALL be notified

#### Scenario: [API] Import paths

- **WHEN** a developer imports `use_event_source`
- **THEN** it SHALL be importable from both `webcompy` and `webcompy.realtime`

### Requirement: SSEvent shall carry event type, data, and last event id [REQ-SSE-002]

- **Boundary**: `api`

`SSEvent` SHALL be a frozen dataclass with `event: str`, `data: str`, and `last_event_id: str` fields. The `events` argument SHALL select delivered event types, defaulting to `("message",)`; events outside that set SHALL NOT be delivered.

#### Scenario: [API] Default delivers message events

- **WHEN** `use_event_source("/events")` is called without `events`
- **AND** the server sends a `message` event with data `"hello"` and id `"7"`
- **THEN** the iterator SHALL yield `SSEvent(event="message", data="hello", last_event_id="7")`

#### Scenario: [API] Named event types are selectable

- **WHEN** `use_event_source("/events", events=("status",))` is called
- **AND** the server sends a `status` event and a `message` event
- **THEN** only the `status` event SHALL be delivered

### Requirement: A shared connection registry shall multiplex subscribers per app DI scope [REQ-SSE-003]

- **Boundary**: `contract`

A per-app-DI-scope registry SHALL be keyed by `(transport, url)` (GET) or `(transport, (url, method, body, headers))` (non-GET), header names lower-cased; `None` headers equal `{}`. The first subscriber SHALL open one connection; later subscribers SHALL share it, GET reopening once with the union on new types and fetch never reopening, closing only at last detach.

#### Scenario: [Contract] Two consumers share one connection

- **WHEN** two components call `use_event_source("/events")` within the same app DI scope
- **THEN** exactly one underlying `EventSource` connection SHALL be opened
- **AND** both iterators SHALL receive every event independently

#### Scenario: [Contract] Last detach closes the connection

- **WHEN** two subscribers share a connection and both call `.close()`
- **THEN** the underlying connection SHALL remain open after the first `.close()`
- **AND** it SHALL be closed after the second `.close()`

#### Scenario: [Contract] Different URLs do not share

- **WHEN** `use_event_source("/a")` and `use_event_source("/b")` are called
- **THEN** two separate underlying connections SHALL be opened

#### Scenario: [Contract] New event types reopen the shared connection with the union

- **WHEN** subscriber A calls `use_event_source("/events", events=("message",))` and subscriber B then calls `use_event_source("/events", events=("status",))` within the same app DI scope
- **THEN** the first call SHALL open one underlying connection
- **AND** the second call SHALL close that connection and open a new one whose listeners cover both `message` and `status`
- **AND** both subscribers SHALL receive only the event types they requested

#### Scenario: [Contract] Non-GET connections with different bodies do not share

- **WHEN** `use_event_source("/query", method="POST", body="a")` and `use_event_source("/query", method="POST", body="b")` are called within the same app DI scope
- **THEN** two separate underlying fetch connections SHALL be opened

#### Scenario: [Contract] Identical non-GET requests share

- **WHEN** two components call `use_event_source("/query", method="POST", body="a")` within the same app DI scope
- **THEN** exactly one underlying fetch connection SHALL be opened

#### Scenario: [Contract] Non-GET connections with different headers do not share

- **WHEN** `use_event_source("/query", method="POST", body="a", headers={"Authorization": "x"})` and `use_event_source("/query", method="POST", body="a", headers={"Authorization": "y"})` are called within the same app DI scope
- **THEN** two separate underlying fetch connections SHALL be opened

#### Scenario: [Contract] Non-GET connections with equivalent headers share

- **WHEN** `use_event_source("/query", method="POST", body="a", headers={"Content-Type": "application/json"})` and `use_event_source("/query", method="POST", body="a", headers={"content-type": "application/json"})` are called within the same app DI scope
- **THEN** exactly one underlying fetch connection SHALL be opened

### Requirement: Subscriber queues shall be unbounded by default with opt-in drop-oldest capping [REQ-SSE-004]

- **Boundary**: `api`

Each subscriber queue SHALL be unbounded when `max_queue` is `None`. When `max_queue` is an `int`, that subscriber's queue SHALL retain only the newest `max_queue` events, dropping oldest first; capping SHALL NOT affect other subscribers.

#### Scenario: [API] Unbounded default preserves every event

- **WHEN** a subscriber consumes slowly and 100 events arrive before first consumption
- **THEN** all 100 events SHALL be delivered in order

#### Scenario: [API] max_queue drops oldest

- **WHEN** `use_event_source("/events", max_queue=2)` is used and three events arrive before consumption
- **THEN** the iterator SHALL yield only the second and third events

### Requirement: close() shall detach only the caller's own subscription [REQ-SSE-005]

- **Boundary**: `api`

`close()` SHALL detach only the caller's subscription, leaving the underlying connection open while other subscribers remain. The caller's iterator SHALL then finish, and repeated `close()` calls SHALL NOT raise.

#### Scenario: [API] Close detaches self only

- **WHEN** subscribers A and B share a connection and A calls `.close()`
- **THEN** A's iterator SHALL finish
- **AND** B SHALL keep receiving events
- **AND** the underlying connection SHALL remain open

#### Scenario: [API] Close is idempotent

- **WHEN** `.close()` is called twice on the same handle
- **THEN** no exception SHALL be raised

### Requirement: Absence of an app DI scope shall degrade to a private connection with a warning [REQ-SSE-006]

- **Boundary**: `api`

When no app DI scope is available, `use_event_source` SHALL emit a `UserWarning`. With a resolvable non-noop port it SHALL open a dedicated non-shared connection behaving identically otherwise, whose `close()` closes that private connection directly; without a resolvable port it SHALL return an empty handle with `state` equal to `CLOSED` and open no connection.

#### Scenario: [API] Standalone usage warns and still works

- **WHEN** `use_event_source("/events")` is called outside any app DI scope
- **THEN** a `UserWarning` SHALL be emitted
- **AND** a working connection handle SHALL be returned
- **AND** a second such call SHALL open a second, independent connection

#### Scenario: [API] No port and no scope returns an empty closed handle

- **WHEN** `use_event_source("/events")` is called where neither an `EventSourcePort` nor an app DI scope is resolvable
- **THEN** a `UserWarning` SHALL be emitted
- **AND** a handle with an immediately-finished empty iterator and `state` equal to `ConnectionState.CLOSED` SHALL be returned
- **AND** no connection SHALL be opened

### Requirement: URLs shall be passed through to the browser-native EventSource without base_url prefixing [REQ-SSE-007]

- **Boundary**: `contract`

`use_event_source` SHALL pass the URL unchanged to the EventSource port and SHALL NOT prepend `AppConfig.base_url`. The browser port SHALL pass a relative URL unchanged to the native `EventSource` constructor in the main context and SHALL resolve it against the worker location in a worker context.

#### Scenario: [Contract] Relative URL resolves against the document

- **WHEN** `use_event_source("/events")` is called on a page served at `/app/`
- **THEN** the native `EventSource` SHALL be constructed with the string `"/events"` unchanged

### Requirement: SSR shall return an empty finished handle with a warning and no hydration transfer [REQ-SSE-008]

- **Boundary**: `contract`

Outside a live client, when no applicable port resolves or the resolved port is no-op, `use_event_source` SHALL emit a warning, SHALL NOT open a connection, and SHALL return a handle whose iterator finishes immediately, whose `state` is `CLOSED`, with no hydration-transfer entry. A non-noop port resolved outside the browser SHALL open a connection through that port.

#### Scenario: [Contract] SSG produces no connection

- **WHEN** a page using `use_event_source` is statically generated
- **THEN** no `EventSource` SHALL be constructed
- **AND** the handle's iterator SHALL be empty with `state` equal to `ConnectionState.CLOSED`
- **AND** the hydration payload SHALL contain no entry for the handle

#### Scenario: [Contract] Non-noop port outside the browser is not SSR

- **WHEN** `use_event_source` is called outside the browser where a non-noop `EventSourcePort` (a testing fake) resolves
- **THEN** the composable SHALL NOT return the SSR empty handle
- **AND** it SHALL open a connection through the resolved port

### Requirement: Component-scoped subscriptions shall be detached on component destroy [REQ-SSE-009]

- **Boundary**: `api`

When `use_event_source` is called inside an active component setup, the subscription SHALL detach on component destroy through `on_before_destroy` cleanup chained with any existing hook. An abandoned handle that is garbage-collected SHALL also detach, so early iteration exit SHALL NOT leave the shared connection open.

#### Scenario: [API] Component destroy detaches the subscription

- **WHEN** a component using `use_event_source` is destroyed
- **THEN** its subscriber queue SHALL be removed from the registry
- **AND** if it was the last subscriber, the underlying connection SHALL be closed

#### Scenario: [API] Abandoned iterator does not leak the reference count

- **WHEN** a consumer exits an `async for` loop via `break` without calling `.close()` and the handle is garbage-collected
- **THEN** the subscription SHALL be detached as if `.close()` had been called

### Requirement: use_event_source shall reject invalid events and max_queue arguments [REQ-SSE-010]

- **Boundary**: `api`

Validation SHALL precede port resolution, connection opening, and warnings. A bare-string `events`, or a non-string or empty element, SHALL raise `TypeError`; `events=()` SHALL raise `ValueError`. `max_queue` SHALL be `None` or an `int` excluding `bool`, of at least 1: other types SHALL raise `TypeError` and values below 1 SHALL raise `ValueError`.

#### Scenario: [API] Bare string events is rejected

- **WHEN** a developer calls `use_event_source("/events", events="message")`
- **THEN** a `TypeError` SHALL be raised
- **AND** no connection SHALL be opened

#### Scenario: [API] Empty events is rejected

- **WHEN** a developer calls `use_event_source("/events", events=())`
- **THEN** a `ValueError` SHALL be raised
- **AND** no connection SHALL be opened

#### Scenario: [API] max_queue below the minimum is rejected

- **WHEN** a developer calls `use_event_source("/events", max_queue=0)`, `max_queue=-1`, `max_queue=True`, or `max_queue="5"`
- **THEN** values below 1 SHALL raise `ValueError` and `bool` or string values SHALL raise `TypeError`
- **AND** no connection SHALL be opened

### Requirement: use_event_source shall support non-GET requests through a fetch-based transport [REQ-SSE-011]

- **Boundary**: `api`

`method="GET"` SHALL use the EventSource transport; any other non-empty `method` SHALL open a fetch connection sending `body`/`headers`, parsing SSE into `SSEvent` items. Passing `body` or `headers` with GET SHALL raise `ValueError`; a non-string or empty `method` SHALL raise `TypeError`. Validation SHALL precede any connection, port resolution, or warning.

#### Scenario: [API] POST request with a body is sent via fetch

- **WHEN** `use_event_source("/query", method="POST", body='{"q":"x"}', headers={"Content-Type": "application/json"}, events=("result",))` is called in the browser
- **THEN** a fetch-based connection SHALL be opened with `POST /query`, the given body and headers
- **AND** `result` events from the SSE response SHALL be delivered as `SSEvent` items

#### Scenario: [API] GET with body is rejected

- **WHEN** `use_event_source("/events", body="x")` is called
- **THEN** a `ValueError` SHALL be raised
- **AND** no connection SHALL be opened

#### Scenario: [API] GET path remains native EventSource

- **WHEN** `use_event_source("/events")` is called in the browser
- **THEN** the connection SHALL be opened through the native `EventSource` API

### Requirement: Fetch-based SSE connections shall reconnect with Last-Event-ID until explicitly closed [REQ-SSE-012]

- **Boundary**: `contract`

A fetch-based connection SHALL expose `CONNECTING`, then `OPEN`, then `RECONNECTING` after any handshake or stream failure, retrying with exponential backoff (base 1 second, cap 30 seconds, jitter in [0.5, 1.0], unlimited attempts) and sending `Last-Event-ID` once an event id is received. Only explicit close SHALL terminate retries with `CLOSED`.

#### Scenario: [Contract] Body stream end triggers reconnect, not close

- **WHEN** a fetch-based connection's response body stream ends
- **THEN** `state` SHALL become `RECONNECTING`
- **AND** a new fetch request SHALL be issued after a backoff delay
- **AND** `state` SHALL return to `OPEN` once that request's response starts streaming

#### Scenario: [Contract] Reconnect carries the last event id

- **WHEN** a fetch-based connection has received an event with id `"7"` and the stream then ends
- **THEN** the reconnect request SHALL include the header `Last-Event-ID: 7`

#### Scenario: [Contract] Unsuccessful handshake enters the retry loop

- **WHEN** the initial fetch request of a fetch-based connection receives a `500` status
- **THEN** `state` SHALL become `RECONNECTING` and retries SHALL be scheduled
- **AND** the retry loop SHALL continue until the connection is closed

#### Scenario: [Contract] Close terminates the retry loop

- **WHEN** `.close()` is called on a fetch-based connection handle while it is `RECONNECTING`
- **THEN** no further fetch requests SHALL be issued
- **AND** `state` SHALL be `CLOSED`

### Requirement: Fetch-based SSE connections shall filter events per subscriber without reopening [REQ-SSE-013]

- **Boundary**: `contract`

Fetch-based connections SHALL read the stream once per underlying connection and deliver each event only to subscribers whose `events` set contains its type, so a subscriber requesting new types SHALL NOT reopen the connection. Queue, close, destroy, abandoned-handle, and SSR behavior SHALL match GET connections.

#### Scenario: [Contract] Event types are filtered per subscriber on a shared fetch connection

- **WHEN** subscriber A uses `events=("a",)` and subscriber B then uses `events=("b",)` on the same non-GET request
- **THEN** one underlying fetch connection SHALL be opened
- **AND** an event of type `a` SHALL be delivered only to A
- **AND** an event of type `b` SHALL be delivered only to B
- **AND** the connection SHALL NOT reopen when B attaches

#### Scenario: [Contract] SSR degradation applies to non-GET requests

- **WHEN** `use_event_source("/query", method="POST", body="{}")` is called during SSR/SSG
- **THEN** a `UserWarning` SHALL be emitted
- **AND** an immediately-finished empty handle with `state` equal to `ConnectionState.CLOSED` SHALL be returned
- **AND** no fetch request SHALL be issued

### Requirement: Non-GET URLs shall not be prefixed with base_url [REQ-SSE-014]

- **Boundary**: `contract`

For fetch-based connections, `use_event_source` SHALL pass the URL unchanged to the streaming fetch port and SHALL NOT prepend `AppConfig.base_url` or rewrite it; relative URLs SHALL resolve against the document URL in the main context.

#### Scenario: [Contract] Relative POST URL resolves against the document

- **WHEN** `use_event_source("/query", method="POST", body="{}")` is called on a page served at `/app/`
- **THEN** the fetch request SHALL be issued in the main context for the string `"/query"` unchanged

## REMOVED Requirements

### Requirement: use_event_source shall return a connection handle that is an async iterator of SSEvent
**Reason**: Refreshed in place with `[REQ-SSE-001]`, a single `api` boundary, and a body under 400 characters.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-001`).

### Requirement: SSEvent shall carry event type, data, and last event id
**Reason**: Refreshed in place with `[REQ-SSE-002]` and a single `api` boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-002`).

### Requirement: A shared connection registry shall multiplex subscribers per app DI scope
**Reason**: Refreshed in place with `[REQ-SSE-003]`, a single `contract` boundary, and keying and reopen rules stated as observable port and queue behavior.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-003`).

### Requirement: Subscriber queues shall be unbounded by default with opt-in drop-oldest capping
**Reason**: Refreshed in place with `[REQ-SSE-004]` and a single `api` boundary, stated through retained newest events instead of a queue implementation type.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-004`).

### Requirement: close() shall detach only the caller's own subscription
**Reason**: Refreshed in place with `[REQ-SSE-005]` and a single `api` boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-005`).

### Requirement: Absence of an app DI scope shall degrade to a private connection with a warning
**Reason**: Refreshed in place with `[REQ-SSE-006]`, a single `api` boundary, and the no-port fallback folded into the same requirement body.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-006`).

### Requirement: URLs shall be passed through to the browser-native EventSource without base_url prefixing
**Reason**: Refreshed in place with `[REQ-SSE-007]`, a single `contract` boundary, and the worker-location resolution stated separately from the main-context pass-through.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-007`).

### Requirement: SSR shall return an empty finished handle with a warning and no hydration transfer
**Reason**: Refreshed in place with `[REQ-SSE-008]` and a single `contract` boundary, scoped to resolvable and no-op ports outside a live client.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-008`).

### Requirement: Component-scoped subscriptions shall be detached on component destroy
**Reason**: Refreshed in place with `[REQ-SSE-009]`, a single `api` boundary, and abandoned-handle detachment stated through garbage collection instead of a finalizer mechanism name.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-009`).

### Requirement: use_event_source shall reject invalid events and max_queue arguments
**Reason**: Refreshed in place with `[REQ-SSE-010]`, a single `api` boundary, and `bool` and string `max_queue` rejection stated explicitly.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-010`).

### Requirement: use_event_source shall support non-GET requests through a fetch-based transport
**Reason**: Refreshed in place with `[REQ-SSE-011]` and a single `api` boundary, with method validation timing stated in the body.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-011`).

### Requirement: Fetch-based SSE connections shall reconnect with Last-Event-ID until explicitly closed
**Reason**: Refreshed in place with `[REQ-SSE-012]`, a single `contract` boundary, and backoff parameters retained in a body under 400 characters.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-012`).

### Requirement: Fetch-based SSE connections shall filter events per subscriber without reopening
**Reason**: Refreshed in place with `[REQ-SSE-013]` and a single `contract` boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-013`).

### Requirement: Non-GET URLs shall not be prefixed with base_url
**Reason**: Refreshed in place with `[REQ-SSE-014]`, a single `contract` boundary, and the pass-through scoped to the streaming fetch port.
**Migration**: See the ADDED requirement with the same title (`REQ-SSE-014`).
