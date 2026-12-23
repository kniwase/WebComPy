# readonly-signal-testing Specification

## Purpose

Verification specification for `readonly-signal`: each requirement traces exactly one `REQ-ROSIG-*` requirement to deterministic, environment-independent pass criteria. All cases are `tier-1`: fake host and DOM ports dispatch events in-process, so no real browser event source is required.

## Requirements

### Requirement: read-only signal construction verification [TEST-ROSIG-001]

- **Traces**: `REQ-ROSIG-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial read and callable initial storage, external `update` write and return value, equal update notification suppression, read-only assignment and `set_value` `AttributeError`, standalone no-warning use
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `initial` is readable immediately, `update` stores and returns the current value, an equal update does not notify, a callable `initial` is stored as a plain value, value assignment and `set_value` raise `AttributeError`, and a standalone call emits no `UserWarning`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `use_readonly_signal` runs standalone with scalar and callable initial values and a recording consumer
- **THEN** values, return values, notifications, and raised `AttributeError` values SHALL match expectations exactly

### Requirement: hydration transfer exclusion verification [TEST-ROSIG-002]

- **Traces**: `REQ-ROSIG-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; SSR and SSG initial rendering, hydration payload value exclusion, browser retention of initial before `update`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: SSR and SSG render `initial`, the hydration payload contains no read-only signal value, and the value stays at `initial` until `update` is called.

#### Scenario: Traced requirement 002 holds

- **WHEN** a page using `use_readonly_signal` is rendered on the server and statically generated
- **THEN** rendered output SHALL show `initial` and the payload SHALL contain no read-only value

### Requirement: window event bridging verification [TEST-ROSIG-003]

- **Traces**: `REQ-ROSIG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; transformed `resize` event update, equal transformed value suppression, destroy listener removal, outside-setup warning with no attachment, transform exception containment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a transformed event updates and notifies, an equal transformed value does not notify, destroy unsubscribes and blocks later updates, outside setup emits one `UserWarning` and attaches nothing, no listener available keeps `initial`, and a `transform` exception is logged and swallowed with the signal unchanged.

#### Scenario: Traced requirement 003 holds

- **WHEN** a fake host port dispatches `resize` events inside setup, outside setup, with no listener, and with a raising `transform`
- **THEN** signal values, notifications, warnings, and listener counts SHALL match expectations exactly

### Requirement: document event bridging verification [TEST-ROSIG-004]

- **Traces**: `REQ-ROSIG-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; transformed `visibilitychange` event update, equal transformed value suppression, destroy listener removal, outside-setup warning with no attachment, transform exception containment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a transformed document event updates and notifies, an equal transformed value does not notify, destroy unsubscribes and blocks later updates, outside setup emits one `UserWarning` and attaches nothing, and a `transform` exception is logged and swallowed with the signal unchanged.

#### Scenario: Traced requirement 004 holds

- **WHEN** a fake DOM port dispatches `visibilitychange` events inside setup, outside setup, and with a raising `transform`
- **THEN** signal values, notifications, warnings, and listener counts SHALL match expectations exactly

### Requirement: lifecycle-bound listener cleanup verification [TEST-ROSIG-005]

- **Traces**: `REQ-ROSIG-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; setup-only listener attachment, single unsubscribe across re-renders, failed async setup cleanup, cancelled async setup cleanup and parent removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: listeners attach only inside setup, exactly one unsubscribe runs per registration on destroy regardless of re-renders, and a failed or cancelled async setup still runs the unsubscribe and removes the component from its parent.

#### Scenario: Traced requirement 005 holds

- **WHEN** a component registers event listeners across re-renders, is destroyed, and async setups raise or are cancelled after registering
- **THEN** unsubscribe counts, remaining listener counts, and parent child lists SHALL match expectations exactly

### Requirement: readonly-signal import paths verification [TEST-ROSIG-006]

- **Traces**: `REQ-ROSIG-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; top-level and feature-package import identity, `ReadonlySignal` annotation validity, top-level `ReadonlySignal` import `ImportError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all three composables import from `webcompy` and from their feature packages as identical objects, `ReadonlySignal` imports from `webcompy.signal` and is usable as an annotation, and importing `ReadonlySignal` from `webcompy` raises `ImportError`.

#### Scenario: Traced requirement 006 holds

- **WHEN** each name is imported from the top-level package and from its feature package, and `ReadonlySignal` is imported from `webcompy`
- **THEN** import success, object identity, annotation validity, and the `ImportError` SHALL match expectations exactly
