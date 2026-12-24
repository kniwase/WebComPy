# signal-value-transfer-testing Specification

## Purpose

Verification specification for `signal-value-transfer`: each requirement traces exactly one `REQ-SIGXFER-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython with constructed components, fake hydration payloads, and in-process payload serialization, without a real browser or network access.

## Requirements


### Requirement: signal collection during SSR verification [TEST-SIGXFER-001]

- **Traces**: `REQ-SIGXFER-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; auto-key and explicit-key signal entries, `None` value preservation without warning, list and dict value entries, computed and non-encodable exclusion warnings, no-composable absence, duplicate-instance distinct ids
- **Pass-Criteria**: SHALL hold with payload-value equality: collected entries equal the expected mapping for auto-key, explicit-key, `None`, list, and dict values.

#### Scenario: Traced requirement 001 holds

- **WHEN** SSR collection and serialization run in-process over components using auto-key, explicit-key, `None`, list, dict, computed, non-encodable, no-composable, and duplicate-instance setups
- **THEN** the serialized payload `signals` mapping SHALL equal the expected mapping exactly, including key absence and per-instance values
- **AND** `None` values are preserved with zero warnings; computed and non-encodable keys are absent, with a warning for unencodable drops; no-composable components have no entry; duplicate instances keep distinct ids and values.

### Requirement: signal restoration on the browser verification [TEST-SIGXFER-002]

- **Traces**: `REQ-SIGXFER-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; hydration-window factory skip, non-hydration factory execution, outside-setup warning, restored-value copy isolation without notifications, distinct same-line auto keys
- **Pass-Criteria**: SHALL hold with restored-value equality: factory count is `0` on a window-open match and `1` otherwise (no entry, server, closed window, outside setup with warning); restored values equal payload values.

#### Scenario: Traced requirement 002 holds

- **WHEN** composables run in-process against fake hydration payloads covering window-open match, no entry, closed window, outside setup, post-render hook, mutation, notification, and same-line auto-key cases
- **THEN** factory invocation counts, restored values, payload contents, warnings, and callback counts SHALL match expectations exactly
- **AND** Payloads stay unchanged after mutation; no update callbacks fire; same-line keys are distinct without absolute paths.

### Requirement: collection timing verification [TEST-SIGXFER-003]

- **Traces**: `REQ-SIGXFER-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; render-to-collection phase order, post-settlement signal value capture
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the recorded order of render completion, pending-work settlement, transfer collection, and render-context disposal equals the stated sequence, and collected Signal values equal the post-settlement values.

#### Scenario: Traced requirement 003 holds

- **WHEN** SSR HTML generation runs in-process with a Signal whose value is set by pending async work
- **THEN** the recorded phase order SHALL equal the stated sequence and the collected value SHALL equal the settled value exactly

### Requirement: payload version 3 structure verification [TEST-SIGXFER-004]

- **Traces**: `REQ-SIGXFER-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; version 3 payload structure, version 1 backward-compatible empty signals, version 2 signals preservation
- **Pass-Criteria**: SHALL hold: a produced payload parses with `__webcompy_transfer_version__` equal to `3` and a `signals` key whose decoded values equal the original Signal values; a version `1` payload deserializes with `signals` equal to `{}`.

#### Scenario: Traced requirement 004 holds

- **WHEN** payloads containing Signal values are serialized, and literal version `1` and version `2` JSON payloads are deserialized in-process
- **THEN** the version field, the `signals` presence, and every deserialized signals mapping SHALL match expectations exactly
- **AND** A version `2` payload deserializes with its signals entries preserved exactly.

### Requirement: per-instance transfer identity verification [TEST-SIGXFER-005]

- **Traces**: `REQ-SIGXFER-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; creation-order same-name restoration, ordinal-free scoped-style attribute, bare-id fallback without render context
- **Pass-Criteria**: SHALL hold exactly: two same-name instances restore values `1` and `2` in creation order; the scoped-style attribute equals `webcompy-cid-<md5(name)>` with no ordinal suffix; a component built without a render context has transfer id equal to `webcompy-cid-<md5(name)>`.

#### Scenario: Traced requirement 005 holds

- **WHEN** two same-name instances are collected and restored in-process in creation order, a scoped-style component is rendered, and a component is constructed with no render context
- **THEN** restored values, the scoped-style attribute, and the fallback transfer id SHALL match expectations exactly
