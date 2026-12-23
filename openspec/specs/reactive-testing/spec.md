# reactive-testing Specification

## Purpose

Verification specification for the reactive signal graph: each requirement traces exactly one `REQ-REACT-*` requirement to deterministic tier-3 pass criteria with exact value and sequence equality, exercisable in pure Python without a browser and without wall-clock thresholds.

## Requirements

### Requirement: Primitive signal notification verification [TEST-REACT-001]

- **Traces**: `REQ-REACT-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; different value single notification, equal value and distinct equal list suppression, `Computed` read subscription and recomputation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a different set fires each dependent once with the new value, an equal set (including a distinct equal list) fires zero times, and a read inside a `Computed` subscribes it so a later change recomputes it.

#### Scenario: Traced requirement 001 holds

- **WHEN** a signal is set to a different value, to an equal value, and to a distinct equal list, with a `Computed` reading it
- **THEN** callback sequences SHALL equal the different values only and the `Computed` SHALL recompute exactly on reads after different sets

### Requirement: Computed lazy derivation verification [TEST-REACT-002]

- **Traces**: `REQ-REACT-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; lazy unread change deferral, single recomputation on read, unchanged result version and downstream stability, conditional branch dependency switching, constant computed construction-only execution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unread changes execute the factory zero times, the next read executes it exactly once with the updated result, an unchanged result leaves version and downstream callbacks unchanged, conditional branches switch dependencies exactly, and a dependency-free computed returns its constant with one construction-time execution.

#### Scenario: Traced requirement 002 holds

- **WHEN** dependencies change repeatedly unread, a result stays unchanged, a flag branch switches, and a constant computed is read repeatedly
- **THEN** factory execution counts, versions, callback sequences, and returned values SHALL match those exact expectations

### Requirement: use_computed creation verification [TEST-REACT-003]

- **Traces**: `REQ-REACT-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; `use_computed` eager factory execution, top-level and signal-module import surface, annotation usability, non-callable `TypeError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use_computed` returns a `Computed` with the factory executed once at construction, the name imports from `webcompy` and `webcompy.signal`, `computed` is absent from both modules, `Computed` imports from `webcompy.signal` for annotation, and a non-callable factory raises `TypeError`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `use_computed` creates a value, both modules are inspected for `computed`, and `use_computed(42)` is called
- **THEN** the factory count SHALL be `1`, the annotation SHALL resolve, and the non-callable call SHALL raise `TypeError`

### Requirement: Internal Signal and Computed construction verification [TEST-REACT-004]

- **Traces**: `REQ-REACT-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; `Signal` direct construction warning absence, `Computed` direct construction warning absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: constructing `Signal(0)` and `Computed(fn)` records zero warnings of any category.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Signal(0)` and `Computed(fn)` are constructed recording all warnings
- **THEN** the recorded warnings list SHALL equal `[]` and both values SHALL be readable

### Requirement: computed_property per-instance caching verification [TEST-REACT-005]

- **Traces**: `REQ-REACT-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; per-instance single method execution, distinct cached `Computed` per instance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the method executes exactly once per instance across repeated accesses on that instance, each instance holding a distinct cached `Computed`.

#### Scenario: Traced requirement 005 holds

- **WHEN** two instances each access the computed property three times
- **THEN** the method execution count SHALL be `2`, the two cached instances SHALL be distinct, and returned values SHALL equal the expected per-instance results

### Requirement: Signal collection propagation verification [TEST-REACT-006]

- **Traces**: `REQ-REACT-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; list append notification and contents, dict key set notification, dict set mutation record
- **Pass-Criteria**: The traced behavior SHALL hold exactly: appending to a `ReactiveList` and setting a key on a `ReactiveDict` each notify dependents once per mutation with exact resulting contents, and the dict mutation record equals a `set` operation with the exact key and value.

#### Scenario: Traced requirement 006 holds

- **WHEN** a list append and a dict key set run with subscribed dependents
- **THEN** callback sequences and collection contents SHALL equal the exact expected values and the dict record fields SHALL equal `("set", key, value)`

### Requirement: ReactiveList mutation record verification [TEST-REACT-007]

- **Traces**: `REQ-REACT-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; fresh list `None` record, append pop insert tuple records, clear reverse sort `None` index and value
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fresh list record is `None`, and append, pop, insert, clear, reverse, and sort each leave the exact `(op, index, value)` tuple specified for that operation, including `None` index and value for clear, reverse, and sort.

#### Scenario: Traced requirement 007 holds

- **WHEN** each listed mutating method runs on a known list in turn
- **THEN** the record tuple after each operation SHALL equal the exact expected `(op, index, value)` for that operation

### Requirement: After-update callback argument verification [TEST-REACT-008]

- **Traces**: `REQ-REACT-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; current list value callback argument, mutation record non-delivery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the callback argument equals the current list value and is a list, never a mutation record.

#### Scenario: Traced requirement 008 holds

- **WHEN** an after-update callback is registered on a `ReactiveList` and an item is appended
- **THEN** the received sequence SHALL equal exactly one entry equal to the full current list

### Requirement: Readonly view immutability verification [TEST-REACT-009]

- **Traces**: `REQ-REACT-009`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; readonly view source tracking, write `AttributeError`, source value preservation after failed write
- **Pass-Criteria**: The traced behavior SHALL hold exactly: reads through the view equal the source value before and after a source change, a write through the view raises `AttributeError`, and the source value after the failed write equals its prior value.

#### Scenario: Traced requirement 009 holds

- **WHEN** a readonly view is read, its source changes, and a write through the view is attempted
- **THEN** read values SHALL equal the exact source sequence, the write SHALL raise `AttributeError`, and the source SHALL equal its pre-write value

### Requirement: Graph consumer cleanup verification [TEST-REACT-011]

- **Traces**: `REQ-REACT-011`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; computed destroy subscription cleanup, component destroy callback silence, idempotent second destroy
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after destruction a computed executes zero further times and a destroyed component receives zero callbacks, and a second destruction raises nothing and changes no counts.

#### Scenario: Traced requirement 011 holds

- **WHEN** a computed and a subscribed component are destroyed, producers change, and one consumer is destroyed again
- **THEN** factory executions and callback sequences for the destroyed consumers SHALL equal `0` and `[]` exactly

### Requirement: Before and after callback verification [TEST-REACT-012]

- **Traces**: `REQ-REACT-012`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; before callback old value, after callback new value, equal set callback silence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the before callback sequence equals `[old_value]`, the after callback sequence equals `[new_value]`, and an equal set appends to neither sequence.

#### Scenario: Traced requirement 012 holds

- **WHEN** before and after callbacks are registered and the signal is set to a different value and then to an equal value
- **THEN** the two sequences SHALL equal `[old_value]` and `[new_value]` exactly

### Requirement: Cleaned-then-remarked diamond propagation verification [TEST-REACT-014]

- **Traces**: `REQ-REACT-014`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; diamond cleaned-then-remarked propagation, later root mutation propagation, single-producer computed parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a downstream consumer of a diamond middle node receives the updated value on the mutation after the cleaned-then-remarked sweep and on every later root mutation, with the callback sequence equal to the exact list of updated values, and a single-producer computed propagates identically.

#### Scenario: Traced requirement 014 holds

- **WHEN** the diamond root mutates across two sweeps with the middle node cleaned and re-marked in the first, and a single-producer computed mutates in parallel
- **THEN** downstream callback sequences SHALL equal the exact updated values for both mutations in each topology

### Requirement: Notification sweep epoch discipline verification [TEST-REACT-015]

- **Traces**: `REQ-REACT-015`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; nested diamond once-per-mutation callback, zero factory executions during sweep, mid-sweep-cleaned consumer dispatch, mid-sweep registration boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a nested diamond callback fires exactly once per mutation with exact values, factory counts stay at zero during each sweep, a consumer of a mid-sweep-cleaned node fires exactly once, and a mid-sweep-registered consumer fires zero times for the in-flight mutation and once for the next.

#### Scenario: Traced requirement 015 holds

- **WHEN** the nested diamond mutates twice unread, a leaf consumer depends on the cleaned node, and a consumer registers mid-sweep
- **THEN** callback sequences, factory counts, and per-mutation firing counts SHALL equal the exact expectations

### Requirement: Per-consumer Computed dispatch verification [TEST-REACT-016]

- **Traces**: `REQ-REACT-016`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; changed recompute per-consumer delivery, equal recompute notification suppression
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with two consumers and a changed recomputed value both sequences equal `[new_value]`, and with an equal recomputed value both sequences equal `[]`.

#### Scenario: Traced requirement 016 holds

- **WHEN** a two-consumer `Computed` source mutates to a changed result and then to an equal result
- **THEN** the sequences SHALL equal `[new_value], [new_value]` after the first mutation and stay unchanged after the second

### Requirement: Detached consumer sweep verification [TEST-REACT-017]

- **Traces**: `REQ-REACT-017`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; after-update detached consumer suppression, before-update detached consumer suppression, destroying callback single delivery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a consumer destroyed by an earlier-dispatched callback fires zero times for that mutation in both after-update and before-update dispatch, while the destroying callback fires exactly once.

#### Scenario: Traced requirement 017 holds

- **WHEN** the earlier-dispatched after and before callbacks each destroy a later consumer during their mutations
- **THEN** destroyed callback sequences SHALL equal `[]` and destroying sequences SHALL equal exactly one entry each

### Requirement: Dirty Computed registration baseline verification [TEST-REACT-018]

- **Traces**: `REQ-REACT-018`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; stale `Computed` registration baseline, equal result suppression, differing result single delivery on return to prior value
- **Pass-Criteria**: The traced behavior SHALL hold exactly: registration on a stale `Computed` fires zero times, a later result equal to the registration-time value fires zero times, and a result differing from that baseline (including return to the pre-stale value) fires exactly once with the exact value.

#### Scenario: Traced requirement 018 holds

- **WHEN** callbacks register on stale absolute-value and identity computeds and sources then mutate to equal and differing results
- **THEN** sequences SHALL equal `[]` for the equal case and exactly `[expected_value]` for the differing case

### Requirement: Consumer notification isolation verification [TEST-REACT-019]

- **Traces**: `REQ-REACT-019`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; failing subscriber sibling isolation, setter exception suppression and error reporting, producer value consistency, later mutation recovery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a raising first subscriber the remaining subscribers each receive `[new_value]` once, the setter returns normally, the producer value equals the new value, the error is reported exactly once, and a later mutation notifies non-failing consumers exactly once again.

#### Scenario: Traced requirement 019 holds

- **WHEN** three subscribers are notified with the first raising, then the producer mutates again
- **THEN** sibling sequences, producer value, report count, and second-mutation sequences SHALL equal the exact expectations
