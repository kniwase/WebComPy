# Spec Delta

## ADDED Requirements

### Requirement: Key-based reconciliation shall reuse existing DOM elements for list items or dict entries with matching keys [REQ-LIST-001]

- **Boundary**: `end-user`

When `repeat()` has a `key` function or receives a `ReactiveDict`, each child SHALL be mapped to its key (the dict key itself for dicts). After a mutation, a persisted key SHALL reuse the same DOM node, a removed key SHALL be removed, and a new key SHALL create a node at its iteration position.

#### Scenario: [EndUser] Appending an item to a keyed list

- **WHEN** `repeat(items, template, key=lambda item: item.id)` renders 3 items and a 4th item is appended
- **THEN** the 3 existing DOM nodes SHALL be the identical node objects in the same positions
- **AND** a new DOM node SHALL be appended for the 4th item

#### Scenario: [EndUser] Removing an item from a keyed list

- **WHEN** a keyed `repeat()` renders items A, B, C and item B is removed
- **THEN** the DOM nodes for A and C SHALL be the identical node objects
- **AND** the DOM node for B SHALL be removed from the parent

#### Scenario: [EndUser] Dict entry addition with keyed reconciliation

- **WHEN** `repeat(my_dict, template)` renders 3 entries and a 4th entry is added
- **THEN** the 3 existing DOM nodes SHALL be the identical node objects
- **AND** a new DOM node SHALL be created for the new entry

#### Scenario: [EndUser] Dict entry removal with keyed reconciliation

- **WHEN** `repeat(my_dict, template)` renders entries A, B, C and entry B is deleted
- **THEN** the DOM nodes for A and C SHALL be the identical node objects
- **AND** the DOM node for B SHALL be removed

### Requirement: repeat without a key shall fall back to full rebuild [REQ-LIST-002]

- **Boundary**: `end-user`

When `repeat()` receives a list without a `key` function, each mutation SHALL remove every current child DOM node and regenerate each child from the template; no existing DOM node SHALL be reused.

#### Scenario: [EndUser] Existing repeat usage without key

- **WHEN** `repeat(items, template)` without a `key` parameter renders items and the list mutates
- **THEN** every rendered DOM node SHALL be a new node object
- **AND** the rendered content SHALL match the mutated list, including the new item

### Requirement: Duplicate keys shall raise an error [REQ-LIST-003]

- **Boundary**: `api`

When an update to a keyed `repeat()` presents the same key for two or more items, reconciliation SHALL raise `WebComPyException` naming the duplicate key value, before reusing or removing any node for that update.

#### Scenario: [API] Key function returns duplicate keys

- **WHEN** a keyed `repeat()` renders with unique keys and an update adds an item whose key duplicates an existing item's key
- **THEN** a `WebComPyException` SHALL be raised with a message including the duplicate key value

### Requirement: Reused elements shall preserve their state [REQ-LIST-004]

- **Boundary**: `end-user`

When reconciliation reuses a DOM node for a persisted key, state held only by that node SHALL persist unchanged, including a typed input value and focus, because the node undergoes no removal or re-creation.

#### Scenario: [EndUser] Input value preserved on list mutation

- **WHEN** a keyed list renders an input for each item, `"hello"` is typed into the input for item B, and a new item is appended
- **THEN** the input for item B SHALL be the identical node object and SHALL still contain `"hello"`

#### Scenario: [EndUser] Input value preserved on dict mutation

- **WHEN** a dict repeat renders an input for each entry, `"hello"` is typed into the input for entry `item-b`, and a new entry is added
- **THEN** the input for entry `item-b` SHALL be the identical node object and SHALL still contain `"hello"`

### Requirement: Key function shall accept a callable extracting a string or int identifier [REQ-LIST-005]

- **Boundary**: `api`

The `key` parameter of `repeat()` SHALL be a `Callable[[item], str | int]`; when `key` is given, the template SHALL receive `(item, key)` and the returned string or integer SHALL identify the item across updates.

#### Scenario: [API] Using a string key

- **WHEN** `repeat(users, template, key=lambda u: u.id)` is used where `u.id` is a string, and the list updates
- **THEN** the string ids SHALL match existing children to list items

#### Scenario: [API] Using an integer key

- **WHEN** `repeat(rows, template, key=lambda r: r.pk)` is used where `r.pk` is an integer, and the list updates
- **THEN** the integer keys SHALL match existing children to list items

#### Scenario: [API] Keyed list with switch inside each item

- **WHEN** a keyed `repeat()` renders a `switch` inside each item and an item is appended
- **THEN** existing items with their `switch` elements SHALL be reused
- **AND** the new item's `switch` SHALL react to its own reactive condition independently

### Requirement: repeat() with a ReactiveDict shall accept value-only and value-key templates [REQ-LIST-006]

- **Boundary**: `api`

`repeat()` SHALL accept a `ReactiveDict[K, V]` where `K` is `str | int`, with a `(V)` template or a `(V, K)` template, using the dict key as the key; passing `key` with a dict sequence SHALL raise `ValueError`.

#### Scenario: [API] Rendering a ReactiveDict with a value-only template

- **WHEN** a developer writes `repeat(my_dict, lambda value: html.LI({}, value))`
- **THEN** one DOM node SHALL be rendered for each value in `my_dict`, in dict order
- **AND** the dict keys SHALL be used as reconciliation identifiers

#### Scenario: [API] Rendering a ReactiveDict with a two-argument template

- **WHEN** a developer writes `repeat(my_dict, lambda value, key: html.LI({}, value))`
- **THEN** each template call SHALL receive its entry value and its dict key

#### Scenario: [API] Passing key with a dict sequence is rejected

- **WHEN** a developer writes `repeat(my_dict, template, key=lambda value: value)`
- **THEN** a `ValueError` SHALL be raised whose message names the `key` argument

### Requirement: Dict repeat shall reuse surviving nodes and match dict iteration order [REQ-LIST-007]

- **Boundary**: `end-user`

`repeat()` over a `ReactiveDict` SHALL reuse the identical DOM node for each persisted key, SHALL remove the node for a deleted key (including `pop` and `clear`), and SHALL order all child nodes to equal dict iteration order.

#### Scenario: [EndUser] Reordering entries in a dict repeat

- **WHEN** a dict repeat renders entries in order A, B, C and dict iteration order becomes C, A, B
- **THEN** the DOM nodes for A, B, and C SHALL be the identical node objects
- **AND** the parent child order SHALL be C, A, B

#### Scenario: [EndUser] Popping an entry removes only its node

- **WHEN** a dict repeat renders entries A, B, C and entry B is removed with `pop`
- **THEN** the DOM nodes for A and C SHALL be the identical node objects
- **AND** the DOM node for B SHALL be removed

#### Scenario: [EndUser] Clearing a dict removes every node

- **WHEN** a dict repeat renders entries and the dict is cleared with `clear`
- **THEN** the parent SHALL contain no child nodes for that repeat

### Requirement: DictMutation recording shall not change the update callback contract [REQ-LIST-008]

- **Boundary**: `api`

Each mutating `ReactiveDict` operation SHALL record a `DictMutation` with `op` (`set`, `delete`, `pop`, or `clear`), the affected `key`, and the set or removed `value` (`clear` records `None` for both); registered `on_after_updating` callbacks SHALL still receive the full dict value.

#### Scenario: [API] Set item mutation record

- **WHEN** a developer calls `my_dict["key1"] = "value1"` on a `ReactiveDict`
- **THEN** the recorded mutation SHALL have `op` `set`, `key` `"key1"`, and `value` `"value1"`

#### Scenario: [API] Clear mutation record

- **WHEN** a developer calls `my_dict.clear()` on a `ReactiveDict`
- **THEN** the recorded mutation SHALL have `op` `clear`, `key` `None`, and `value` `None`

#### Scenario: [API] Existing on_after_updating callback unaffected

- **WHEN** a developer registers `my_dict.on_after_updating(callback)` and calls `my_dict["key1"] = "value1"`
- **THEN** the callback SHALL receive the full dict value as its argument
- **AND** the callback SHALL NOT receive a `DictMutation` as an argument

## REMOVED Requirements

The separately specified dict-repeat contracts are absorbed into the ADDED requirements above: template forms and key rejection in `REQ-LIST-006`, dict ordering and entry removal in `REQ-LIST-007`, and mutation recording with the unchanged callback contract in `REQ-LIST-008`; contracts duplicating keyed reuse, full rebuild, state preservation, and string or integer keys are merged into `REQ-LIST-001`, `REQ-LIST-002`, `REQ-LIST-004`, and `REQ-LIST-005`.

### Requirement: Key-based reconciliation shall reuse existing DOM elements for list items or dict entries with matching keys
**Reason**: Refreshed with a REQ-LIST identifier and a single `end-user` Boundary; reuse is stated as identical DOM node objects for persisted keys, and the unverified index-key claim is removed.
**Migration**: Replaced by REQ-LIST-001 in the ADDED Requirements of this delta.

### Requirement: repeat without a key shall fall back to full rebuild
**Reason**: Refreshed with a REQ-LIST identifier and a single `end-user` Boundary, scoped to list sequences without a `key` function.
**Migration**: Replaced by REQ-LIST-002 in the ADDED Requirements of this delta.

### Requirement: Duplicate keys shall raise an error
**Reason**: Refreshed with a REQ-LIST identifier and a single `api` Boundary; the error is raised when an update presents a duplicate key.
**Migration**: Replaced by REQ-LIST-003 in the ADDED Requirements of this delta.

### Requirement: Reused elements shall preserve their state
**Reason**: Refreshed with a REQ-LIST identifier and a single `end-user` Boundary; preservation is tied to identical node reuse.
**Migration**: Replaced by REQ-LIST-004 in the ADDED Requirements of this delta.

### Requirement: Key function shall accept a callable extracting a string or int identifier
**Reason**: Refreshed with a REQ-LIST identifier and a single `api` Boundary; the template receiving `(item, key)` is stated explicitly.
**Migration**: Replaced by REQ-LIST-005 in the ADDED Requirements of this delta.
