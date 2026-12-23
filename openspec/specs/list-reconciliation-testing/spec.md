# list-reconciliation-testing Specification

## Purpose

Verification specification for `list-reconciliation`: each requirement traces exactly one `REQ-LIST-*` requirement to deterministic tier-3 pass criteria based on exact DOM node identity, reuse, removal, and ordering assertions, exercisable without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: keyed reconciliation reuse verification [TEST-LIST-001]
- **Traces**: `REQ-LIST-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `end-user`; keyed list append, keyed list middle removal, dict entry addition, dict entry deletion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after append, the first three nodes SHALL be identical (`is`) to pre-mutation nodes and the fourth SHALL be new; after middle removal, survivors SHALL be identical and the removed node absent from the parent; dict addition and deletion SHALL hold the same identity and absence results.

#### Scenario: Traced requirement 001 holds
- **WHEN** a keyed list repeat and a dict repeat are each mutated by one addition and one removal
- **THEN** every stated identity, creation, and absence criterion SHALL hold with exact node-object equality

### Requirement: unkeyed full rebuild verification [TEST-LIST-002]
- **Traces**: `REQ-LIST-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `end-user`; unkeyed list initial render, post-mutation full node replacement, ordered content equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after mutating a list rendered by `repeat()` without `key`, every child DOM node SHALL NOT be identical (`is not`) to any pre-mutation node, and the rendered contents SHALL equal the mutated list contents in order.

#### Scenario: Traced requirement 002 holds
- **WHEN** an unkeyed list repeat renders items and the list is mutated
- **THEN** every stated pass criterion SHALL hold with exact node-object non-identity and exact content equality

### Requirement: duplicate key error verification [TEST-LIST-003]
- **Traces**: `REQ-LIST-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; unique initial keys, post-update duplicate key raising `WebComPyException` with key value
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an update that adds an item whose key duplicates an existing key SHALL raise `WebComPyException`, and the exception message SHALL contain the duplicate key value.

#### Scenario: Traced requirement 003 holds
- **WHEN** a rendered keyed repeat receives an update introducing a duplicate key
- **THEN** the raised exception SHALL be a `WebComPyException` naming the duplicate key value

### Requirement: reused node state preservation verification [TEST-LIST-004]
- **Traces**: `REQ-LIST-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `end-user`; keyed list input preservation on append, dict repeat input preservation on entry addition
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after `"hello"` is set as an input value and the collection mutates (list append and dict entry addition cases), that input node SHALL be identical (`is`) to its pre-mutation node and its value SHALL equal `"hello"` exactly.

#### Scenario: Traced requirement 004 holds
- **WHEN** list and dict repeats render inputs, one input value is set to `"hello"`, and each collection gains one entry
- **THEN** the affected input node SHALL retain identical object identity and exact value `"hello"` in both cases

### Requirement: key callable verification [TEST-LIST-005]
- **Traces**: `REQ-LIST-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; string `key` callable, integer `key` callable, `(item, key)` template arguments, keyed item with nested `switch`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: string and integer `key` results SHALL be passed as `(item, key)` to templates and SHALL match pre-existing identical (`is`) nodes after append; a keyed `switch` item SHALL keep its identical node after append.

#### Scenario: Traced requirement 005 holds
- **WHEN** repeats are constructed with a string-returning `key`, an integer-returning `key`, and a keyed `switch` item, and each list is appended to
- **THEN** every stated template-argument, key-matching, and node-identity criterion SHALL hold exactly

### Requirement: dict repeat template verification [TEST-LIST-006]

- **Traces**: `REQ-LIST-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; two-arg `(value, key)` dict template, one-arg `(value)` runtime `TypeError`, `key` argument with dict raising `ValueError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dict repeat with a two-argument `(value, key)` template SHALL pass `(value, key)` sequences; dict repeat with a one-argument `(value)` template SHALL raise `TypeError` at runtime; passing `key` with a dict sequence SHALL raise `ValueError` naming `key`.

#### Scenario: Traced requirement 006 holds
- **WHEN** dict repeats run with a value-key template, with a one-arg template, and with `key` supplied on a dict
- **THEN** `(value, key)` invocation, `TypeError` on 1-arg runtime execution, and `ValueError` naming `key` SHALL hold with exact equality

### Requirement: dict ordering verification [TEST-LIST-007]
- **Traces**: `REQ-LIST-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: `end-user`; dict iteration reorder, `pop` single-entry removal, `clear` zero-child empty state
- **Pass-Criteria**: The traced behavior SHALL hold exactly: reordering dict iteration from A, B, C to C, A, B SHALL leave parent child nodes identical (`is`) to their pre-mutation nodes in order C, A, B; `pop` of B SHALL remove only B's node; `clear` SHALL leave zero child nodes for the repeat.

#### Scenario: Traced requirement 007 holds
- **WHEN** a dict repeat is reordered, then an entry is popped, then the dict is cleared
- **THEN** node identity, parent order, single-node removal, and zero-child results SHALL each hold exactly

### Requirement: dict mutation recording verification [TEST-LIST-008]
- **Traces**: `REQ-LIST-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; `set`/`delete`/`pop` `DictMutation` fields, `clear` with `None` key/value, `on_after_updating` full-dict callback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: set records `op` `set` with the exact key and value, delete records `op` `delete` with the removed value, `pop` records `op` `pop` with the returned value, and `clear` records `op` `clear` with key `None` and value `None`; an `on_after_updating` callback SHALL receive exactly the full dict value and SHALL NOT receive a `DictMutation`.

#### Scenario: Traced requirement 008 holds
- **WHEN** set, delete, pop, and clear operations run on a `ReactiveDict` with a registered `on_after_updating` callback
- **THEN** every recorded field SHALL equal its exact expected value and the callback argument SHALL equal the full dict value
