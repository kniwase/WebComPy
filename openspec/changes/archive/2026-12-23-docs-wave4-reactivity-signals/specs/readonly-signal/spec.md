# Spec Delta

## ADDED Requirements

### Requirement: use_readonly_signal shall construct a read-only signal with an external-only update channel [REQ-ROSIG-001]

- **Boundary**: `api`

`use_readonly_signal(initial)` SHALL return a `(ReadonlySignal[T], update)` pair and SHALL work outside component setup with no `UserWarning`. `update` SHALL be the sole write path: it SHALL store the value and notify consumers on change, SHALL NOT notify on an equal value, and SHALL return the current value. A callable `initial` SHALL be stored as a plain value.

#### Scenario: [API] Initial value is readable immediately

- **WHEN** a caller writes `view, update = use_readonly_signal(10)`
- **THEN** `view.value` SHALL be `10` before `update` is ever called

#### Scenario: [API] update is the only write path

- **WHEN** `update(42)` is called
- **THEN** `view.value` SHALL become `42`
- **AND** reactive consumers of `view` SHALL be notified of the change

#### Scenario: [API] update returns the current value

- **WHEN** `update(42)` is called on a signal whose value becomes `42`
- **THEN** the return value SHALL be `42`
- **AND** calling `update(42)` again SHALL return `42` without notifying consumers

#### Scenario: [API] Equal consecutive updates are not re-notified

- **WHEN** the signal value is `5` and `update(5)` is called
- **THEN** `view.value` SHALL remain `5`
- **AND** consumers SHALL NOT be notified

#### Scenario: [API] ReadonlySignal exposes no write access

- **WHEN** a consumer attempts `view.value = 0` or `view.set_value(0)` on the returned `ReadonlySignal`
- **THEN** an `AttributeError` SHALL be raised

#### Scenario: [API] Standalone usage outside component setup

- **WHEN** `use_readonly_signal(0)` is called outside component setup
- **THEN** a working `(ReadonlySignal, update)` pair SHALL be returned
- **AND** no `UserWarning` SHALL be emitted

### Requirement: use_readonly_signal shall not participate in hydration transfer [REQ-ROSIG-002]

- **Boundary**: `api`

Values created by `use_readonly_signal` SHALL NOT be collected into the hydration transfer payload. SSR and SSG SHALL render the `initial` value, and the browser SHALL keep `initial` until `update` is called.

#### Scenario: [API] SSG output contains no readonly state

- **WHEN** a page using `use_readonly_signal` is statically generated
- **THEN** the hydration payload SHALL NOT contain the read-only signal's value
- **AND** the rendered output SHALL show `initial`

### Requirement: use_window_event shall bridge window state events into a read-only signal [REQ-ROSIG-003]

- **Boundary**: `api`

`use_window_event(event_type, initial, transform=None)` SHALL return a `(ReadonlySignal[T], update)` pair. Inside setup with a listener available, each event SHALL pass through `transform` (identity when `None`) into `update`; destroy SHALL remove the listener. With no listener available the signal SHALL stay at `initial`; outside setup it SHALL emit a `UserWarning` and attach nothing.

#### Scenario: [API] Resize events update the signal through a transform

- **WHEN** a component calls `use_window_event("resize", 0, transform=...)` and a `resize` event with a new width fires
- **THEN** the signal value SHALL become the transformed width
- **AND** reactive consumers SHALL be notified

#### Scenario: [API] Repeating width produces no notification

- **WHEN** a second `resize` event transforms to the same value as the current signal value
- **THEN** the value SHALL stay the same and consumers SHALL NOT be notified

#### Scenario: [API] Component destroy removes the listener

- **WHEN** the owning component is destroyed
- **THEN** the window listener SHALL be unsubscribed and no further events SHALL update the signal

#### Scenario: [API] Called outside component setup attaches nothing

- **WHEN** `use_window_event` is called with no active component setup context
- **THEN** a `UserWarning` SHALL be emitted
- **AND** no listener SHALL be attached and the signal SHALL stay at `initial`

#### Scenario: [API] Transform error is contained

- **WHEN** a fired event causes `transform` to raise
- **THEN** a warning SHALL be logged, the signal SHALL remain unchanged, and the exception SHALL NOT propagate

### Requirement: use_document_event shall bridge document state events into a read-only signal [REQ-ROSIG-004]

- **Boundary**: `api`

`use_document_event(event_type, initial, transform=None)` SHALL mirror `use_window_event` for document events: `transform` identity when `None`, a `UserWarning` and no listener outside setup, no listener when none is available, removal on destroy, equal values SHALL NOT notify, and a `transform` exception SHALL be logged and swallowed.

#### Scenario: [API] Document-level event updates the signal

- **WHEN** a component calls `use_document_event("visibilitychange", "visible", transform=...)` and a matching document event fires
- **THEN** the signal SHALL update to the transformed value and consumers SHALL be notified

#### Scenario: [API] Component destroy removes the document listener

- **WHEN** the owning component is destroyed
- **THEN** the document listener SHALL be unsubscribed and no further document events SHALL update the signal

### Requirement: Event source composables shall attach listeners only with lifecycle cleanup [REQ-ROSIG-005]

- **Boundary**: `api`

`use_window_event` and `use_document_event` SHALL attach a listener only inside component setup, where destroy removal is registered at attach time. The removal SHALL run exactly once on destroy, including when an async setup body later raises or is cancelled.

#### Scenario: [API] Listener registration pairs with a single guaranteed removal

- **WHEN** a component uses `use_window_event` and is destroyed after many re-renders
- **THEN** exactly one unsubscribe SHALL run and no duplicate listeners SHALL accumulate

#### Scenario: [API] Async setup failure still runs the registered cleanup

- **WHEN** an async setup body registers a `use_window_event` listener and then raises or is cancelled
- **THEN** the destroy path SHALL run the listener unsubscribe so the listener SHALL NOT leak
- **AND** the component SHALL be removed from its parent without re-running the failed setup

### Requirement: Readonly-signal composables shall be importable from the webcompy top-level package [REQ-ROSIG-006]

- **Boundary**: `api`

`use_readonly_signal` SHALL be importable from `webcompy` and `webcompy.signal`; `use_window_event` and `use_document_event` SHALL be importable from `webcompy` and `webcompy.events`. `ReadonlySignal` SHALL be importable from `webcompy.signal` and SHALL NOT be importable from `webcompy`.

#### Scenario: [API] Top-level imports resolve

- **WHEN** a developer writes `from webcompy import use_readonly_signal, use_window_event, use_document_event`
- **THEN** all three imports SHALL succeed and be callable

#### Scenario: [API] Feature-package imports resolve

- **WHEN** a developer writes `from webcompy.signal import use_readonly_signal` and `from webcompy.events import use_window_event, use_document_event`
- **THEN** the imports SHALL succeed and refer to the same objects as the top-level imports

#### Scenario: [API] ReadonlySignal is usable as a type annotation

- **WHEN** a developer writes `view: ReadonlySignal[int]` with `from webcompy.signal import ReadonlySignal`
- **THEN** the import SHALL succeed and the annotation SHALL be valid
- **AND** `ReadonlySignal` SHALL NOT be importable from `webcompy`

## REMOVED Requirements

### Requirement: use_readonly_signal shall construct a read-only signal with an external-only update channel
**Reason**: Refreshed with a REQ-ROSIG identifier, a single `api` Boundary, and a body under 400 characters; internal construction details were replaced with the observable sole-write contract.
**Migration**: Replaced by REQ-ROSIG-001 in the ADDED Requirements of this delta.

### Requirement: use_readonly_signal shall not participate in hydration transfer
**Reason**: Refreshed with a REQ-ROSIG identifier and a single `api` Boundary; cross-spec rationale was removed from the body.
**Migration**: Replaced by REQ-ROSIG-002 in the ADDED Requirements of this delta.

### Requirement: use_window_event shall bridge window state events into a read-only signal
**Reason**: Refreshed with a REQ-ROSIG identifier, a single `api` Boundary, and a body under 400 characters; per-case behavior is stated in scenarios.
**Migration**: Replaced by REQ-ROSIG-003 in the ADDED Requirements of this delta.

### Requirement: use_document_event shall bridge document state events into a read-only signal
**Reason**: Refreshed with a REQ-ROSIG identifier and a single `api` Boundary, stating the shared event-bridge contract compactly.
**Migration**: Replaced by REQ-ROSIG-004 in the ADDED Requirements of this delta.

### Requirement: Event source composables shall attach listeners only with lifecycle cleanup
**Reason**: Refreshed with a REQ-ROSIG identifier and a single `api` Boundary; implementation registry wording was replaced with the observable exactly-once removal contract.
**Migration**: Replaced by REQ-ROSIG-005 in the ADDED Requirements of this delta.

### Requirement: Readonly-signal composables shall be importable from the webcompy top-level package
**Reason**: Refreshed with a REQ-ROSIG identifier and a single `api` Boundary; precedent rationale was removed from the body.
**Migration**: Replaced by REQ-ROSIG-006 in the ADDED Requirements of this delta.
