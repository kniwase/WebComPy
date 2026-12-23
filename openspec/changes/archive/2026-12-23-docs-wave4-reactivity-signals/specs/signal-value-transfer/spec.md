# Spec Delta

## ADDED Requirements

### Requirement: Signal values shall be collected during SSR [REQ-SIGXFER-001]

- **Boundary**: `contract`

After the rendered tree completes on the server, collection SHALL place each transfer-registered `Signal`, `ReactiveList`, and `ReactiveDict` value in the hydration payload under that component instance's transfer id and signal key. Computed values SHALL NOT be collected. Encoding to the `__webcompy_`-tagged JSON form SHALL occur during payload serialization.

#### Scenario: [Contract] Collecting a Signal value created via use_state()

- **WHEN** SSR renders a component whose setup called `count = use_state(lambda: 5)` with no explicit key
- **THEN** the payload `signals` section SHALL contain `{transfer_id: {"<auto-key>": 5}}` for that instance

#### Scenario: [Contract] Collecting a Signal value with an explicit key

- **WHEN** a component setup called `count = use_state("count", lambda: 5)`
- **THEN** the payload `signals` section SHALL contain `{transfer_id: {"count": 5}}`

#### Scenario: [Contract] Collecting a ReactiveList value created via use_reactive_list()

- **WHEN** a component setup called `items = use_reactive_list(lambda: [1, 2, 3])`
- **THEN** the payload `signals` section SHALL include `{transfer_id: {"<key>": [1, 2, 3]}}`

#### Scenario: [Contract] Collecting a ReactiveDict value created via use_reactive_dict()

- **WHEN** a component setup called `settings = use_reactive_dict(lambda: {"theme": "dark"})`
- **THEN** the payload `signals` section SHALL include `{transfer_id: {"<key>": {"theme": "dark"}}}`

#### Scenario: [Contract] Computed cached values are not collected

- **WHEN** a component setup called `doubled = use_computed(lambda: count.value * 2)` where `count` is `5` and the computed value `10` was evaluated during render
- **THEN** the payload `signals` section SHALL NOT include the computed entry

#### Scenario: [Contract] Non-serializable Signal value is dropped with a warning

- **WHEN** a Signal holds a value that transfer encoding cannot encode, such as a file handle, and payload serialization processes it
- **THEN** the Signal SHALL be excluded from the serialized payload
- **AND** a warning SHALL be logged

#### Scenario: [Contract] Component with no composable calls has no payload entry

- **WHEN** a component has no `use_state()`, `use_reactive_list()`, or `use_reactive_dict()` calls in its setup
- **THEN** the payload `signals` section SHALL NOT contain an entry for that component's transfer id

#### Scenario: [Contract] Two instances of the same component are collected independently

- **WHEN** one rendered tree contains two instances of a component whose setup called `use_state("count", ...)` with values `1` and `2`
- **THEN** the payload `signals` section SHALL contain two entries with distinct transfer ids, each holding its own instance's value

### Requirement: Signal values shall be restored on the browser after component setup [REQ-SIGXFER-002]

- **Boundary**: `contract`

During the initial hydration window only, a transfer composable call SHALL restore the payload value for the component instance's transfer id and signal key without invoking its factory, yielding an independent copy. Outside that window, on the server, or when no matching entry exists, the factory SHALL run.

#### Scenario: [Contract] Factory skip eliminates the flash of the default value

- **WHEN** a setup calls `count = use_state(lambda: 0)`, the payload contains a value for that instance and key, and setup runs during the initial hydration window
- **THEN** the factory SHALL NOT be invoked, the `Signal` SHALL hold the restored value, and the first render SHALL read the restored value

#### Scenario: [Contract] Factory runs on the server

- **WHEN** `use_state(lambda: read_cookie("theme"))` is called during SSR with no hydration payload provided
- **THEN** the factory SHALL run and the resulting `Signal` SHALL hold the cookie value

#### Scenario: [Contract] Factory runs on browser client-side navigation

- **WHEN** `use_state(lambda: read_cookie("theme"))` is called during client-side navigation after the initial hydration window has closed
- **THEN** the factory SHALL run and the `Signal` SHALL hold the browser-computed value, even if the initial payload contains an entry for the same component name

#### Scenario: [Contract] Restoring a signal whose auto key matches across environments

- **WHEN** a setup called `count = use_state(lambda: 0)` during SSR in module `mypkg.components.counter`, the browser loads the same call site from a different filesystem path under the same module name, and the payload contains a value for that key
- **THEN** the factory SHALL NOT be invoked and the signal SHALL be created with the restored value

#### Scenario: [Contract] Auto key does not embed the filesystem path

- **WHEN** an auto transfer key is generated for a `use_state()` call site
- **THEN** the key SHALL be based on the call site's module name and line/column position and SHALL NOT contain the absolute filesystem path of the source file

#### Scenario: [Contract] Two call sites on the same line produce distinct keys

- **WHEN** a setup function calls `use_state()` twice on the same source line
- **THEN** the two signals SHALL receive distinct transfer keys and both values SHALL be transferred and restored independently

#### Scenario: [Contract] ReactiveList factory skip

- **WHEN** a setup calls `items = use_reactive_list(lambda: [])` and the payload contains `{"<key>": [1, 2, 3]}` for that instance
- **THEN** the factory SHALL NOT be invoked, a `ReactiveList` SHALL be created with `[1, 2, 3]`, and mutation methods such as `append` and `pop` SHALL work on the restored instance

#### Scenario: [Contract] Mutating a restored collection does not corrupt the payload

- **WHEN** a `ReactiveList` restored from a payload entry containing `[1, 2]` has `append(3)` called on it
- **THEN** the payload entry SHALL still contain `[1, 2]` and restoring from the same entry again SHALL yield `[1, 2]`

#### Scenario: [Contract] Restoration does not trigger notifications

- **WHEN** a Signal is created with a restored value
- **THEN** no `on_before_updating` or `on_after_updating` callbacks SHALL fire, no downstream `Computed` SHALL recompute, and no callback consumer SHALL be triggered

#### Scenario: [Contract] Composable outside component setup runs the factory and warns

- **WHEN** `use_state(factory)` is called outside a component setup function
- **THEN** the factory SHALL run, the `Signal` SHALL be created without transfer registration, a `UserWarning` SHALL state that the signal will not be transferred, and no error SHALL be raised

#### Scenario: [Contract] Composable called from a post-render hook warns and runs the factory

- **WHEN** `use_state(factory)` is called inside an `on_after_rendering` hook instead of the setup function
- **THEN** a `UserWarning` SHALL be emitted, a non-transferable `Signal` holding the factory value SHALL be returned, and transferable composables SHALL be called from setup, synchronously or inside an awaited async setup, not from lifecycle hooks

#### Scenario: [Contract] Stale payload value from the initial page is not restored after navigation

- **WHEN** the initial page transferred a component's `use_state()` value and the user navigates client-side to a route whose tree contains a new instance of the same component
- **THEN** the new instance's `use_state()` SHALL run its factory instead of restoring the initial page's value

### Requirement: Signal collection shall occur after pending async work settles and before render-context disposal [REQ-SIGXFER-003]

- **Boundary**: `contract`

On the server, collection SHALL run after scheduled async work has settled, so that async-resolved Signal values are final, and before the render context is disposed, while the rendered component tree is still accessible.

#### Scenario: [Contract] Collection timing in SSR HTML generation

- **WHEN** SSR HTML generation renders the document
- **THEN** the observable order SHALL be: the tree renders, pending async work settles, transfer data is collected, and the render context is disposed

### Requirement: TransferPayload shall include a signals section at version 3 [REQ-SIGXFER-004]

- **Boundary**: `contract`

The transfer payload SHALL include a `signals` mapping from transfer id to `{key: encoded_value}`, with `__webcompy_transfer_version__` equal to `3` in payloads produced by the current serializer. Payload deserialization SHALL accept versions `1`, `2`, and `3`; only versions `2` and above SHALL expose signal entries.

#### Scenario: [Contract] Version 3 payload structure

- **WHEN** payload serialization produces a payload with Signal values
- **THEN** the JSON SHALL include `"__webcompy_transfer_version__": 3` and a `"signals"` key SHALL be present

#### Scenario: [Contract] Version 1 payload backward compatibility

- **WHEN** payload deserialization receives a version `1` JSON string with no `signals` key
- **THEN** the signals mapping SHALL default to `{}` and no Signal restoration SHALL occur
- **AND** a version `2` payload's signals entries SHALL be preserved on deserialization

### Requirement: Per-instance transfer identity [REQ-SIGXFER-005]

- **Boundary**: `contract`

Each component instance SHALL be assigned a transfer id of the form `webcompy-cid-<md5(name)>#<ordinal>`, where `ordinal` is a per-render creation-order counter per component name starting at `0`, assigned before setup runs. Server collection and browser restoration SHALL both key by this id; matching creation order in both environments is required.

#### Scenario: [Contract] Two instances restore their own values

- **WHEN** SSR renders two instances of component `Counter` with `use_state("count", ...)` values `1` and `2` in creation order and the browser hydrates the same tree
- **THEN** the first-created `Counter` instance SHALL restore `1` and the second-created `Counter` instance SHALL restore `2`

#### Scenario: [Contract] Transfer identity does not alter scoped CSS attributes

- **WHEN** a component with scoped styles is rendered
- **THEN** its DOM node SHALL carry the definition-stable `webcompy-cid-<md5(name)>` attribute without any ordinal suffix

#### Scenario: [Contract] Fallback to the bare component id without a render context

- **WHEN** a component is constructed without an active render context, as in a unit test constructing components directly
- **THEN** its transfer id SHALL be `webcompy-cid-<md5(name)>` with no ordinal suffix

## REMOVED Requirements

### Requirement: Signal values shall be collected from __signal_members__ during SSR

**Reason**: Refreshed as REQ-SIGXFER-001 with observable payload wording, serialization-time encoding, and the verified omission of empty entries.
**Migration**: Replaced by REQ-SIGXFER-001 in the ADDED Requirements of this delta.

### Requirement: Signal values shall be restored on the browser after component setup

**Reason**: Refreshed as REQ-SIGXFER-002 with a single Boundary, a shortened body, and observable factory-invocation wording.
**Migration**: Replaced by REQ-SIGXFER-002 in the ADDED Requirements of this delta.

### Requirement: Signal collection shall occur after await_pending and before ctx.dispose

**Reason**: Refreshed as REQ-SIGXFER-003 with observable timing wording and without private call names.
**Migration**: Replaced by REQ-SIGXFER-003 in the ADDED Requirements of this delta.

### Requirement: TransferPayload shall include a signals section at version 2

**Reason**: Refreshed as REQ-SIGXFER-004 to the verified current payload version `3`, with versions `1` and `2` accepted on deserialization.
**Migration**: Replaced by REQ-SIGXFER-004 in the ADDED Requirements of this delta.

### Requirement: Per-instance transfer identity

**Reason**: Refreshed as REQ-SIGXFER-005 with the observable `webcompy-cid-<md5(name)>#<ordinal>` form and the bare-id fallback.
**Migration**: Replaced by REQ-SIGXFER-005 in the ADDED Requirements of this delta.
