# sse-composable-testing Specification

## Purpose

Verification specification for `sse-composable`: each requirement traces exactly one `REQ-SSE-*` requirement to deterministic pass criteria. Tier-1 cases run on CPython with fake EventSource and fake fetch ports and fake scheduler counts, without a browser, network access, or wall-clock thresholds. `TEST-SSE-007` is tier-2 because recording the native `EventSource` constructor argument requires a real browser.

## Requirements

### Requirement: connection handle async iterator verification [TEST-SSE-001]

- **Traces**: `REQ-SSE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; duplicate event preservation and SSEvent equality, state notification sequence, dual import identity, ConnectionState member set
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two identical emitted events are collected as two equal `SSEvent` values in order, `state` notifications equal `[ConnectionState.OPEN]`, the two import paths resolve to the identical object, and `ConnectionState` members equal the four stated values.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fake EventSource port emits two identical `message` events and then an open signal
- **THEN** the collected list SHALL equal two equal `SSEvent` values, notified states SHALL equal `[OPEN]`, and both imports SHALL be the identical object

### Requirement: SSEvent fields and event selection verification [TEST-SSE-002]

- **Traces**: `REQ-SSE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default message event selection, named event type filtering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with no `events` argument only the emitted `message` event is collected as `SSEvent(event="message", data="hello", last_event_id="7")`, and with `events=("status",)` only the emitted `status` event is collected.

#### Scenario: Traced requirement 002 holds

- **WHEN** a fake port emits `message`, `status`, and `message` events to a default subscriber and to a `status` subscriber
- **THEN** each collected list SHALL equal the single matching `SSEvent` value with exact field values

### Requirement: shared registry multiplexing verification [TEST-SSE-003]

- **Traces**: `REQ-SSE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; same-URL GET multiplexing, different URL isolation, GET reopen with event union, non-GET body and header equivalence, last-detach connection close
- **Pass-Criteria**: The traced behavior SHALL hold exactly: fake port open counts equal `1` for two same-URL GET subscribers, `2` for different URLs, `2` for a GET reopen with the union, `2` for different non-GET bodies, `1` for identical non-GET requests, `2` for different header values, and `1` for header names differing only in case; open connections become empty only after the last detach.

#### Scenario: Traced requirement 003 holds

- **WHEN** same-URL, different-URL, new-type, different-body, identical, and header-variant subscribers attach to fake ports and then detach in order
- **THEN** recorded open counts SHALL equal the stated counts and the open-connection list SHALL become empty only after the final detach

### Requirement: subscriber queue capping verification [TEST-SSE-004]

- **Traces**: `REQ-SSE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unbounded queue preserves all events in order, max_queue drops oldest, capped subscriber isolation from uncapped
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an unbounded subscriber collects all 100 buffered events in order, a `max_queue=2` subscriber given three events collects only the second and third, and a capped subscriber beside an uncapped subscriber retains only its newest events while the uncapped subscriber retains all events.

#### Scenario: Traced requirement 004 holds

- **WHEN** a fake port emits 100 events before consumption, three events to a capped subscriber, and five events to capped and uncapped subscribers on one connection
- **THEN** collected data lists SHALL equal the exact expected sequences for each subscriber

### Requirement: close detach semantics verification [TEST-SSE-005]

- **Traces**: `REQ-SSE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; closed subscriber finishes iteration, shared connection survives single detach, repeat close idempotent, final detach closes connection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after subscriber A closes, A raises `StopAsyncIteration` on the next read, B collects the next emitted event, exactly one underlying connection stays open, a second A `close()` raises nothing, and after B closes zero connections stay open.

#### Scenario: Traced requirement 005 holds

- **WHEN** subscribers A and B share a fake-port connection, A closes twice, an event is emitted, and B closes
- **THEN** A reads SHALL finish with no exception from the repeated close, B SHALL collect the event, and open-connection count SHALL equal `1` then `0`

### Requirement: no-scope private fallback verification [TEST-SSE-006]

- **Traces**: `REQ-SSE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; standalone fake port warns and opens separate connections, missing port and scope returns closed empty handle
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a fake port and no app DI scope, two calls record two `UserWarning` values and two separate port opens and both collect the emitted event; with no resolvable port and no scope, one `UserWarning` is recorded, the collected list equals `[]`, `state` equals `CLOSED`, and recorded opens equal `[]`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `use_event_source` is called twice with a fake port and no scope, and once with no port and no scope
- **THEN** warning counts, open counts, collected values, and final `state` SHALL equal the stated exact values

### Requirement: native EventSource URL pass-through verification [TEST-SSE-007]

- **Traces**: `REQ-SSE-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; main-context relative URL passthrough, worker-context URL location resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a real browser main context on a page served at `/app/`, the recorded native `EventSource` constructor argument equals `"/events"`; in a worker context, the recorded argument equals the URL resolved against the worker location.

#### Scenario: Traced requirement 007 holds

- **WHEN** `use_event_source("/events")` runs in a real browser main context and in a real browser worker context
- **THEN** recorded constructor arguments SHALL equal `"/events"` in the main context and the worker-location resolution in the worker context, with no `base_url` prefix in either argument

### Requirement: SSR empty handle verification [TEST-SSE-008]

- **Traces**: `REQ-SSE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; SSR no-op port returns closed empty handle with warning, SSR payload omits realtime entry, non-noop fake port outside browser opens connection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a no-op server port during static generation, recorded opens equal `[]`, warnings equal one `UserWarning`, collected values equal `[]`, `state` equals `CLOSED`, and the generated payload contains no realtime entry; with a non-noop fake port outside the browser, one connection opens through the fake and events are collected.

#### Scenario: Traced requirement 008 holds

- **WHEN** a page using `use_event_source` is statically generated with a no-op port and the call is repeated with a non-noop fake port
- **THEN** opens, warnings, collected values, `state`, and payload keys SHALL equal the stated exact values

### Requirement: component destroy detach verification [TEST-SSE-009]

- **Traces**: `REQ-SSE-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; component destroy chains user hook and detaches, abandoned handle garbage collection detaches
- **Pass-Criteria**: The traced behavior SHALL hold exactly: destroying the component runs the pre-existing user hook exactly once and closes the sole underlying connection, and garbage-collecting an abandoned handle after a `break` exit closes the sole underlying connection with no further opens.

#### Scenario: Traced requirement 009 holds

- **WHEN** a component with a recording destroy hook is destroyed, and a second handle is abandoned after `break` and garbage-collected
- **THEN** the hook record SHALL equal `["user"]`, open connections SHALL equal `[]` after each case, and recorded opens SHALL gain no new entries

### Requirement: argument validation verification [TEST-SSE-010]

- **Traces**: `REQ-SSE-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; events bare string and element TypeError, empty events ValueError, max_queue non-positive ValueError, max_queue bool and string TypeError, validation precedes opens and warnings
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bare-string `events`, a non-string element, and an empty element raise `TypeError`; `events=()` and `max_queue` values `0` and `-1` raise `ValueError`; `max_queue` values `True` and `"5"` raise `TypeError`; recorded opens and warnings both equal `[]` after every invalid call.

#### Scenario: Traced requirement 010 holds

- **WHEN** each stated invalid `events` and `max_queue` value is passed to a fake-port-backed call
- **THEN** the raised exception type SHALL equal the stated type for that value and recorded opens and warnings SHALL equal `[]`

### Requirement: fetch-based transport verification [TEST-SSE-011]

- **Traces**: `REQ-SSE-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; POST fetch transport request recording and event delivery, GET native EventSource path, GET body and empty method validation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fake fetch port records exactly `[("/query", "POST", {"Content-Type": "application/json"}, '{"q":"x"}')]` and delivers the emitted `result` event as an `SSEvent`; the default GET call records one EventSource open and zero fetch opens; GET with `body` raises `ValueError` and an empty `method` raises `TypeError` with recorded opens equal `[]`.

#### Scenario: Traced requirement 011 holds

- **WHEN** a fake fetch port streams one `result` event to a POST subscriber, a default GET subscriber is created, and the two invalid calls are made
- **THEN** recorded fetch and EventSource opens, the collected `SSEvent`, and the raised exception types SHALL equal the stated exact values

### Requirement: fetch reconnect verification [TEST-SSE-012]

- **Traces**: `REQ-SSE-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; stream end reconnect state sequence, scheduler retry increment with Last-Event-ID, 500 handshake retry loop, close stops retries while reconnecting
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after an id `"7"` stream ends, states equal `[CONNECTING, OPEN, RECONNECTING]`, one fake-scheduler step raises request count from `1` to `2` with `Last-Event-ID` equal to `"7"` and state `OPEN`; a `500` handshake adds one request per step until close, then zero per step with state `CLOSED`.

#### Scenario: Traced requirement 012 holds

- **WHEN** a fake fetch stream carrying id `"7"` ends, the fake scheduler advances one retry step, a `500` handshake repeats across scheduler steps, and the handle is closed during `RECONNECTING`
- **THEN** state sequences, per-step request counts, recorded reconnect headers, and the post-close count SHALL equal the stated exact values

### Requirement: fetch per-subscriber filtering verification [TEST-SSE-013]

- **Traces**: `REQ-SSE-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; shared fetch connection per-subscriber event filtering, no reopen on new subscriber event type, SSR non-GET empty handle warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two subscribers with `events=("a",)` and `events=("b",)` on one fake fetch connection record exactly one fetch open, subscriber A collects only the `a` event, subscriber B collects only the `b` event, and a non-GET call during SSR records one `UserWarning`, collected values `[]`, `state` equal to `CLOSED`, and zero fetch opens.

#### Scenario: Traced requirement 013 holds

- **WHEN** A and B attach to the same fake fetch request in that order and a POST call runs during SSR with a no-op fetch port
- **THEN** fetch open count SHALL stay `1`, collected lists SHALL equal the single matching event each, and the SSR collect, warning count, state, and open count SHALL equal the stated values

### Requirement: non-GET URL pass-through verification [TEST-SSE-014]

- **Traces**: `REQ-SSE-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-GET URL unchanged without base_url prefix, single fake fetch open record for POST
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fake fetch port records exactly one open with URL equal to `"/query"` for a POST call made on a page served at `/app/`, with no `base_url` prefix in the recorded URL.

#### Scenario: Traced requirement 014 holds

- **WHEN** `use_event_source("/query", method="POST", body="{}")` is called through a fake fetch port in an `/app/` page context
- **THEN** the recorded open URL list SHALL equal `["/query"]`
