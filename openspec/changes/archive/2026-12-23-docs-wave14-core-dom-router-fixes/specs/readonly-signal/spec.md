# Delta for readonly-signal

## MODIFIED Requirements

### Requirement: use_window_event shall bridge window state events into a read-only signal [REQ-ROSIG-003]

- **Boundary**: `api`

`use_window_event(event_type, initial, *, transform=None)` SHALL return a `(ReadonlySignal[T], update)` pair. Inside setup with a listener available, each event SHALL pass through `transform` (identity when `None`) into `update`; destroy SHALL remove the listener. With no listener available the signal SHALL stay at `initial`; outside setup it SHALL emit a `UserWarning` and attach nothing.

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

`use_document_event(event_type, initial, *, transform=None)` SHALL mirror `use_window_event` for document events: `transform` identity when `None`, a `UserWarning` and no listener outside setup, no listener when none is available, removal on destroy, equal values SHALL NOT notify, and a `transform` exception SHALL be logged and swallowed.

#### Scenario: [API] Document-level event updates the signal

- **WHEN** a component calls `use_document_event("visibilitychange", "visible", transform=...)` and a matching document event fires
- **THEN** the signal SHALL update to the transformed value and consumers SHALL be notified

#### Scenario: [API] Component destroy removes the document listener

- **WHEN** the owning component is destroyed
- **THEN** the document listener SHALL be unsubscribed and no further document events SHALL update the signal
