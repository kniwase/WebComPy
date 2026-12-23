## MODIFIED Requirements

### Requirement: Signal values shall be collected during SSR [REQ-SIGXFER-001]

- **Boundary**: `contract`

After the rendered tree completes on the server, collection SHALL place each transfer-registered `Signal`, `ReactiveList`, and `ReactiveDict` value (including `None`) in the hydration payload under that component instance's transfer id and signal key. Computed values SHALL NOT be collected. Serialization uses `transfer-codec` rules; only unencodable values failing the codec are dropped with a warning.

#### Scenario: [Contract] Collecting a Signal value created via use_state()

- **WHEN** SSR renders a component whose setup called `count = use_state(lambda: 5)` with no explicit key
- **THEN** the payload `signals` section SHALL contain `{transfer_id: {"<auto-key>": 5}}` for that instance

#### Scenario: [Contract] Collecting a Signal value with an explicit key

- **WHEN** a component setup called `count = use_state("count", lambda: 5)`
- **THEN** the payload `signals` section SHALL contain `{transfer_id: {"count": 5}}`

#### Scenario: [Contract] Collecting a Signal holding None

- **WHEN** a component setup called `selected = use_state("selected", lambda: None)`
- **THEN** the serialized payload `signals` section SHALL retain `{transfer_id: {"selected": None}}` with no encoding-failure warning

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

- **WHEN** a Signal holds a value that fails codec encoding (such as a file handle) and payload serialization processes it
- **THEN** the Signal SHALL be excluded from the serialized payload
- **AND** a warning SHALL be logged

#### Scenario: [Contract] Component with no composable calls has no payload entry

- **WHEN** a component has no `use_state()`, `use_reactive_list()`, or `use_reactive_dict()` calls in its setup
- **THEN** the payload `signals` section SHALL NOT contain an entry for that component's transfer id

#### Scenario: [Contract] Two instances of the same component are collected independently

- **WHEN** one rendered tree contains two instances of a component whose setup called `use_state("count", ...)` with values `1` and `2`
- **THEN** the payload `signals` section SHALL contain two entries with distinct transfer ids, each holding its own instance's value
