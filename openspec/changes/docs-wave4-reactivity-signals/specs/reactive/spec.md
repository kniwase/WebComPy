# Spec Delta

## ADDED Requirements

### Requirement: Primitive signal values shall notify dependents on change [REQ-REACT-001]

- **Boundary**: `api`

A `Signal` SHALL hold one value. Setting a value different from the current value under identity or equality SHALL store it and notify dependents; setting an equal value SHALL NOT notify any dependent or mark any derived value stale.

#### Scenario: [API] Updating a signal value

- **WHEN** a developer sets `my_signal.value = "new value"`
- **THEN** any `Computed` or UI element that previously read `my_signal.value` SHALL be notified with the new value

#### Scenario: [API] Reading a signal value registers dependency

- **WHEN** a `Computed` function reads `my_signal.value` during its calculation
- **THEN** that `Computed` SHALL be subscribed to `my_signal` and later changes SHALL trigger its recalculation on read

#### Scenario: [API] Setting the same value does not trigger notifications

- **WHEN** a developer sets `my_signal.value = "same"` where `my_signal.value` already equals `"same"`
- **THEN** no after-update callbacks SHALL be invoked and no downstream dependent SHALL be notified or marked stale

#### Scenario: [API] Setting a different but equal object

- **WHEN** `my_signal = Signal([1, 2, 3])` and then `my_signal.value = [1, 2, 3]` with equal contents
- **THEN** the equality check SHALL treat the values as equal and no notifications SHALL be triggered

### Requirement: Computed values shall derive from other signals automatically [REQ-REACT-002]

- **Boundary**: `api`

A `Computed` SHALL track every signal value its function reads, re-track dependencies on each evaluation, and recompute lazily only when read after a dependency changed. An unchanged recomputed result SHALL NOT increase its version or notify downstream dependents.

#### Scenario: [API] Creating a computed full name

- **WHEN** a developer creates `Computed(lambda: f"{first_name.value} {last_name.value}")`
- **THEN** the computed SHALL track `first_name` and `last_name` as dependencies

#### Scenario: [API] Computed updates on dependency change

- **WHEN** `first_name.value` is set to a new value
- **THEN** the computed SHALL be marked stale, the next read of `computed.value` SHALL return the updated result, and the function SHALL execute at most once for that read

#### Scenario: [API] Computed does not recompute when unread

- **WHEN** a computed depends on `a` and `b` and `a.value` changes multiple times without any read of `computed.value`
- **THEN** the computation function SHALL NOT execute and the next read SHALL return the correct result after a single recomputation

#### Scenario: [API] Computed does not propagate when result is unchanged

- **WHEN** `Computed(lambda: abs(x.value))` is read, then `x` changes from `-5` to `5`, then the computed is read again
- **THEN** its version SHALL NOT increase and downstream dependents SHALL NOT be notified

#### Scenario: [API] Dynamic dependency tracking with conditional branching

- **WHEN** `Computed(lambda: a.value if flag.value else b.value)` is evaluated with `flag.value == True`, then `flag.value` is set to `False`
- **THEN** the next evaluation SHALL read `b.value`, `b` SHALL become a dependency, `a` SHALL cease to be a dependency, and later changes to `a.value` SHALL NOT trigger recomputation

#### Scenario: [API] Computed without dependencies returns its cached value

- **WHEN** a developer creates `Computed(lambda: 42)` and reads `computed.value` repeatedly with no signal change
- **THEN** every read SHALL return `42` and the function SHALL execute only at construction

### Requirement: Computed values shall be created via use_computed() [REQ-REACT-003]

- **Boundary**: `api`

`use_computed(factory)` SHALL return a `Computed` whose factory runs eagerly at construction and tracks its reads; it SHALL be importable from `webcompy` and `webcompy.signal`, while `Computed` SHALL remain importable from `webcompy.signal` for annotations. A non-callable factory SHALL raise `TypeError`.

#### Scenario: [API] Creating a computed value with use_computed()

- **WHEN** a developer writes `doubled = use_computed(lambda: count.value * 2)` inside a component setup function
- **THEN** a `Computed[int]` SHALL be returned and the factory SHALL execute eagerly during construction, establishing `count` as a tracked dependency

#### Scenario: [API] use_computed() is importable from webcompy top-level

- **WHEN** a developer writes `from webcompy import use_computed`
- **THEN** `use_computed` SHALL be available and `computed` SHALL NOT be available from `webcompy` or `webcompy.signal`

#### Scenario: [API] Computed class remains for type annotations

- **WHEN** a developer writes `doubled: Computed[int] = use_computed(lambda: count.value * 2)`
- **THEN** the type annotation SHALL be valid and `Computed` SHALL remain importable from `webcompy.signal`

#### Scenario: [API] Non-callable factory is rejected

- **WHEN** a developer calls `use_computed(42)`
- **THEN** `TypeError` SHALL be raised and no `Computed` SHALL be returned

### Requirement: Signal and Computed classes are internal types [REQ-REACT-004]

- **Boundary**: `api`

`Signal` and `Computed` SHALL be internal types accessible through `webcompy.signal` without emitting a warning or deprecation notice on direct construction. `use_state()` and `use_computed()` SHALL be the public creation APIs.

#### Scenario: [API] Signal() constructor is not warned

- **WHEN** framework internal or extension code calls `Signal(0)`
- **THEN** the `Signal` SHALL be created without any warning

#### Scenario: [API] Computed() constructor is not warned

- **WHEN** framework internal or extension code calls `Computed(fn)`
- **THEN** the `Computed` SHALL be created without any warning

### Requirement: Computed properties shall cache lazily on class instances [REQ-REACT-005]

- **Boundary**: `api`

A `computed_property` SHALL create one `Computed` per class instance on first access, cache it on that instance, and return the cached instance on later accesses without re-creating it or re-running the method.

#### Scenario: [API] Using computed_property in a class-style component

- **WHEN** a developer accesses `self.full_name` for the first time on a component instance, then accesses it again on the same instance
- **THEN** a `Computed` SHALL be created and cached on first access, and the cached `Computed` SHALL be returned without re-creation on later accesses

#### Scenario: [API] Distinct instances cache distinct Computeds

- **WHEN** two instances of the same class each access the computed property for the first time
- **THEN** each instance SHALL own a distinct cached `Computed` and the method SHALL run once per instance

### Requirement: Signal collections shall propagate changes [REQ-REACT-006]

- **Boundary**: `api`

`ReactiveList` and `ReactiveDict` SHALL behave as their standard counterparts for reads and mutations, and every mutation SHALL notify dependents. `ReactiveDict` SHALL also record the most recent mutation, describing the operation, key, and value.

#### Scenario: [API] Appending to a ReactiveList used in a repeat template

- **WHEN** a developer calls `my_list.append(item)` on a `ReactiveList` used in a `repeat()` template
- **THEN** dependents SHALL be notified, the list rendering SHALL update, and the list SHALL contain `item`

#### Scenario: [API] Setting a key in a ReactiveDict

- **WHEN** a developer calls `my_dict["key"] = value` on a `ReactiveDict`
- **THEN** any computed or UI element that read from `my_dict` SHALL be notified

#### Scenario: [API] ReactiveDict mutation record for set

- **WHEN** a developer calls `my_dict["key1"] = "value1"` on a `ReactiveDict`
- **THEN** the last-mutation record SHALL describe a `set` operation with key `"key1"` and value `"value1"`

### Requirement: ReactiveList shall expose mutation metadata after each mutating operation [REQ-REACT-007]

- **Boundary**: `api`

Each `ReactiveList` mutating method (`append`, `extend`, `pop`, `insert`, `sort`, `remove`, `clear`, `reverse`, item assignment) SHALL update the last-mutation record with the operation name, affected index or `None`, and involved value or `None`.

#### Scenario: [API] Fresh list has no mutation record

- **WHEN** a developer creates `ReactiveList([1, 2])` and performs no mutation
- **THEN** the last-mutation record SHALL be `None`

#### Scenario: [API] Append mutation metadata

- **WHEN** a developer calls `items.append("new_item")` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"append"`, the index of the appended item, and value `"new_item"`

#### Scenario: [API] Pop mutation metadata

- **WHEN** a developer calls `items.pop(1)` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"pop"`, index `1`, and the popped item as value

#### Scenario: [API] Insert mutation metadata

- **WHEN** a developer calls `items.insert(0, "first")` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"insert"`, index `0`, and value `"first"`

#### Scenario: [API] Clear mutation metadata

- **WHEN** a developer calls `items.clear()` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"clear"`, index `None`, and value `None`

#### Scenario: [API] Reverse mutation metadata

- **WHEN** a developer calls `items.reverse()` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"reverse"`, index `None`, and value `None`

#### Scenario: [API] Sort mutation metadata

- **WHEN** a developer calls `items.sort()` on a `ReactiveList`
- **THEN** the last-mutation record SHALL have operation `"sort"`, index `None`, and value `None`

### Requirement: on_after_updating callbacks shall receive the current signal value [REQ-REACT-008]

- **Boundary**: `api`

`on_after_updating` callbacks SHALL receive the current value after a change. The last-mutation record on collections SHALL be a separate side channel and SHALL NOT be passed as a callback argument.

#### Scenario: [API] on_after_updating callback receives the current value

- **WHEN** a developer registers `my_list.on_after_updating(lambda val: print(val))` on a `ReactiveList` and calls `my_list.append("new")`
- **THEN** the callback SHALL receive the current list value and SHALL NOT receive a mutation record as its argument

### Requirement: Readonly views shall prevent external mutation of signal values [REQ-REACT-009]

- **Boundary**: `api`

`readonly()` SHALL return a read-only view that tracks its source value and exposes no setter; writing through the view SHALL raise `AttributeError` and leave the source value unchanged.

#### Scenario: [API] Passing signal state to a child component

- **WHEN** a parent passes `readonly(my_state)` to a child component and the child reads and then writes `value` through the view
- **THEN** the child SHALL read the current source value and track later source changes, the write SHALL raise `AttributeError`, and `my_state.value` SHALL be unchanged

### Requirement: SignalReceivable shall track signal members by attribute name [REQ-REACT-010]

- **Boundary**: `contract`

A signal assigned to a `SignalReceivable` attribute SHALL be registered in the instance signal-member registry under that attribute name; a non-signal value SHALL NOT be registered. Elements SHALL NOT claim caller-supplied signals implicitly, SHALL register only framework-owned signals explicitly, and `computed_property` SHALL register by method name.

#### Scenario: [Contract] Signal assigned to self is tracked by name

- **WHEN** a non-element `SignalReceivable` instance executes `self.count = Signal(0)`
- **THEN** the signal-member registry SHALL map `"count"` to that `Signal` instance

#### Scenario: [Contract] Computed property is tracked by name

- **WHEN** a `SignalReceivable` instance has a `@computed_property` method named `doubled` and the property is accessed
- **THEN** the signal-member registry SHALL map `"doubled"` to the created `Computed` instance

#### Scenario: [Contract] Reassigning a Signal attribute updates the registry

- **WHEN** a non-element `SignalReceivable` instance executes `self.count = Signal(0)` then `self.count = Signal(5)`
- **THEN** the registry SHALL map `"count"` to the second `Signal(5)` instance and the first `Signal(0)` instance SHALL no longer be registered

#### Scenario: [Contract] Non-Signal attributes are not tracked

- **WHEN** a `SignalReceivable` instance executes `self.name = "Alice"` with a plain string
- **THEN** the signal-member registry SHALL NOT contain `"name"`

#### Scenario: [Contract] Virtual DOM elements opt out of implicit attribute claiming

- **WHEN** an element instance assigns a caller-supplied signal to an instance attribute
- **THEN** the signal-member registry SHALL NOT register that borrowed signal unless it is explicitly claimed as framework-owned

### Requirement: Signal graph nodes shall support deterministic cleanup [REQ-REACT-011]

- **Boundary**: `contract`

Destroying a graph consumer node SHALL remove all of its subscriptions so later producer changes produce no computation or callback for that node. Destroying a component SHALL remove every subscription its nodes made.

#### Scenario: [Contract] Destroying a computed removes all graph edges

- **WHEN** a `Computed` instance `c` depends on `a` and `b` and `c` is destroyed
- **THEN** later changes to `a` and `b` SHALL NOT trigger any computation on `c`

#### Scenario: [Contract] Destroying a component cleans up all subscriptions

- **WHEN** a component that subscribed to `Signal` values through an effect or an after-update callback is destroyed
- **THEN** all subscriptions from that component SHALL be removed and it SHALL NOT receive notifications from previously subscribed values

#### Scenario: [Contract] Destroying a consumer twice is a no-op

- **WHEN** the same consumer node is destroyed twice and its producer then changes
- **THEN** the second destroy SHALL NOT raise and the consumer SHALL NOT be notified

### Requirement: The signal system shall support before-update and after-update callbacks [REQ-REACT-012]

- **Boundary**: `api`

`on_before_updating` callbacks SHALL fire with the old value before a change commits, and `on_after_updating` callbacks SHALL fire with the new value after it commits; neither SHALL fire when the new value equals the current value.

#### Scenario: [API] Logging state changes

- **WHEN** a developer registers `my_signal.on_after_updating(lambda new_val: print(f"Changed to {new_val}"))`
- **THEN** each time `my_signal.value` is set to a different value, the callback SHALL fire with the new value

#### Scenario: [API] Before-update callback receives the old value

- **WHEN** a developer registers `my_signal.on_before_updating(callback)` and sets `my_signal.value` to a different value
- **THEN** the callback SHALL fire once with the old value before the new value is committed

### Requirement: CallbackConsumerNode shall bind to a SignalBase producer [REQ-REACT-013]

- **Boundary**: `api`

Callback registration SHALL accept any value-bearing producer — a `Signal`, a `Computed`, or a reactive collection — and dispatch SHALL deliver that producer's current value, with no requirement on the producer kind beyond holding a value.

#### Scenario: [API] Callback bound to a Signal fires with the new value

- **WHEN** an after-update callback is registered on a `Signal` and the signal value changes
- **THEN** the callback SHALL fire once with the new signal value

#### Scenario: [API] Callback bound to a Computed fires with the recomputed value

- **WHEN** an after-update callback is registered on a `Computed` and a source signal changes its recomputed value
- **THEN** the callback SHALL fire once with the recomputed value

#### Scenario: [API] Callback bound to a collection fires with the current collection

- **WHEN** an after-update callback is registered on a `ReactiveList` and the list is mutated
- **THEN** the callback SHALL fire once with the current list contents

### Requirement: A producer cleaned within the current epoch SHALL NOT retain a stale dirty flag [REQ-REACT-014]

- **Boundary**: `contract`

A derived node brought current during a sweep and marked stale again by a second producer path in the same sweep SHALL remain eligible for the next mutation: the next sweep SHALL collect it and propagate to its consumers, in diamond and single-producer topologies alike.

#### Scenario: [Contract] Cleaned-then-remarked Computed is notified on the next mutation

- **WHEN** a `Computed` `C` has two producers `A` and `B` and a downstream consumer `D`, `C` is brought current and then marked stale again within one sweep, and the next mutation occurs
- **THEN** that mutation SHALL propagate through `C` to `D` and `D` SHALL observe the updated value of `C`

#### Scenario: [Contract] Stale flag does not strand a diamond consumer

- **WHEN** two rapid mutations occur across sweeps on the shared root of a diamond whose middle node was brought current and re-marked within the first sweep
- **THEN** the downstream consumer `D` SHALL receive an update for every subsequent mutation that reaches the diamond root

#### Scenario: [Contract] Single-producer Computed is unaffected

- **WHEN** a `Computed` has exactly one producer and is brought current within a sweep
- **THEN** observable propagation SHALL be unchanged on that sweep and on later mutations

### Requirement: The notification sweep SHALL NOT re-mark a consumer already clean for the current epoch [REQ-REACT-015]

- **Boundary**: `contract`

A notification sweep SHALL NOT re-mark or re-dispatch a consumer already brought current for that sweep, SHALL add no duplicate dispatch, and SHALL perform no recomputation; consumers of such a node SHALL still receive the sweep update exactly once.

#### Scenario: [Contract] Nested Computed chain updates a downstream callback on every mutation

- **WHEN** a source `Signal` feeds two `Computed` producers (`left`, `right`), which feed an `inner` `Computed`, which feeds an `outer` `Computed` with a subscribed callback, and the source is mutated across two sweeps without reading `outer.value` in between
- **THEN** the callback SHALL fire exactly once per mutation, observe the updated value for both mutations, and every node in the chain SHALL be clean after each sweep

#### Scenario: [Contract] Cleaned-then-remarked node is not re-marked mid-sweep

- **WHEN** a consumer in a diamond is brought current for the current sweep during the first producer path and reached again by the second producer path in the same sweep
- **THEN** the consumer SHALL NOT be marked stale again or dispatched a second time for that mutation

#### Scenario: [Contract] Consumer of a mid-sweep-cleaned node still receives the notification

- **WHEN** a node `C` in a diamond is recomputed and brought current during the first producer path of a sweep and its value changes, and a consumer `E` depends only on `C`
- **THEN** the sweep SHALL dispatch `E` exactly once with the updated value and `C` SHALL remain clean for the rest of the sweep

#### Scenario: [Contract] Sweep performs no recomputation

- **WHEN** a notification sweep processes a graph containing stale `Computed` nodes
- **THEN** the sweep SHALL NOT execute any computation function and values SHALL recompute only when read

#### Scenario: [Contract] Mid-sweep-registered consumer is not notified for the in-flight mutation

- **WHEN** a consumer is registered on a producer while a notification sweep for that producer is in progress, and the producer then mutates again
- **THEN** the consumer SHALL NOT fire for the in-flight mutation and SHALL receive notifications for subsequent mutations

### Requirement: Computed SHALL notify every callback consumer whose last-notified value changed after recompute [REQ-REACT-016]

- **Boundary**: `api`

`Computed` after-update dispatch SHALL compare the recomputed value with the value last delivered to each consumer separately: every consumer whose last-delivered value differs SHALL fire, and a consumer whose value is equal SHALL NOT fire.

#### Scenario: [API] Multiple consumers of one Computed all receive a changed value

- **WHEN** a `Computed` has two after-update consumers and its source signal mutates so the recomputed value changes
- **THEN** BOTH consumers' callbacks SHALL fire with the new value, even though only the first consumer's dispatch recomputed the `Computed`

#### Scenario: [API] Equal recomputed value does not dispatch any consumer

- **WHEN** a `Computed` source mutates but the recomputed value equals the value last delivered to each consumer
- **THEN** NO consumer callback SHALL fire

### Requirement: A detached callback consumer SHALL NOT be dispatched during an in-flight notification sweep [REQ-REACT-017]

- **Boundary**: `contract`

A callback consumer detached during an in-flight sweep SHALL NOT be marked or dispatched for that mutation, even when the sweep collected it before detachment; this SHALL hold for before-update and after-update dispatch alike.

#### Scenario: [Contract] A callback destroys a later consumer during dispatch

- **WHEN** two consumers are registered on one `Computed` and the earlier-dispatched consumer's callback destroys the later-dispatched consumer during a mutation
- **THEN** the destroyed consumer's callback SHALL NOT fire for that mutation

#### Scenario: [Contract] A before-update callback destroys a later before-update consumer

- **WHEN** two `on_before_updating` consumers are registered on a `Signal` and the earlier-notified consumer's callback destroys the later-notified consumer
- **THEN** the destroyed consumer's callback SHALL NOT fire for that mutation

### Requirement: Registering an after-update callback on a dirty Computed SHALL use the current value as the baseline [REQ-REACT-018]

- **Boundary**: `api`

Registering an after-update callback on a stale `Computed` SHALL first bring its value current and use that value as the consumer baseline, without invoking the callback at registration; later equal results SHALL NOT fire and differing results SHALL fire.

#### Scenario: [API] Registering on a dirty Computed does not false-fire on an equal result

- **WHEN** `a` mutates so `Computed(lambda: abs(a.value))` becomes stale, then a callback is registered, then `a` mutates again so `abs(a.value)` equals the registration-time value
- **THEN** the callback SHALL NOT fire, because the registration-time value is the baseline

#### Scenario: [API] Registering on a dirty Computed fires on return to the initial value

- **WHEN** `a` mutates so `Computed(lambda: a.value)` becomes stale, then a callback is registered, then `a` returns to the value it had before the mutating change
- **THEN** the callback SHALL fire, because the recomputed value differs from the registration-time baseline

### Requirement: Consumer notification shall be isolated per consumer [REQ-REACT-019]

- **Boundary**: `api`

During after-update notification, an exception from one consumer SHALL NOT prevent notification of the remaining consumers, SHALL NOT roll back the producer value, and SHALL be reported through the error-handling pipeline instead of propagating to the setter caller.

#### Scenario: [API] Failing consumer does not block siblings

- **WHEN** a signal has three subscribers and the first subscriber's callback raises during a set
- **THEN** the second and third subscribers SHALL still be notified with the new value, the setter SHALL return normally, and the error SHALL be reported through the error-handling pipeline

#### Scenario: [API] Producer state consistency

- **WHEN** a consumer raises during notification
- **THEN** the producer value SHALL remain the newly set value and subsequent reads of sibling `Computed` consumers SHALL recompute correctly

#### Scenario: [API] Notification resumes normally after a failing consumer

- **WHEN** a consumer raises during notification and the producer is mutated again
- **THEN** non-failing consumers SHALL be notified normally for the later mutation

## REMOVED Requirements

### Requirement: Primitive signal values shall notify dependents on change
**Reason**: Refreshed in place with `[REQ-REACT-001]`, a single `api` boundary, and a body under 400 characters.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-001`).

### Requirement: Computed values shall derive from other signals automatically
**Reason**: Refreshed in place with `[REQ-REACT-002]`, a single `api` boundary, and lazy recomputation stated without stale-flag internals.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-002`).

### Requirement: Computed values shall be created via use_computed()
**Reason**: Refreshed in place with `[REQ-REACT-003]`, a single `api` boundary, and the non-callable factory case stated explicitly.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-003`).

### Requirement: Signal and Computed classes are internal types
**Reason**: Refreshed in place with `[REQ-REACT-004]` and a single `api` boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-004`).

### Requirement: Computed properties shall cache lazily on class instances
**Reason**: Refreshed in place with `[REQ-REACT-005]`, a single `api` boundary, and per-instance caching stated without instance-dictionary internals.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-005`).

### Requirement: Signal collections shall propagate changes
**Reason**: Refreshed in place with `[REQ-REACT-006]`, a single `api` boundary, and the mutation record described without its private attribute name.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-006`).

### Requirement: ReactiveList shall expose mutation metadata after each mutating operation
**Reason**: Refreshed in place with `[REQ-REACT-007]`, a single `api` boundary, and operation, index, and value stated as observable record fields.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-007`).

### Requirement: on_after_updating callbacks shall receive the current signal value
**Reason**: Refreshed in place with `[REQ-REACT-008]` and a single `api` boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-008`).

### Requirement: Readonly views shall prevent external mutation of signal values
**Reason**: Refreshed in place with `[REQ-REACT-009]`, a single `api` boundary, and the write attempt stated as raising `AttributeError`.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-009`).

### Requirement: SignalReceivable shall track signal members by attribute name
**Reason**: Refreshed in place with `[REQ-REACT-010]`, a single `contract` boundary, and registration stated through the signal-member registry.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-010`).

### Requirement: Signal graph nodes shall support deterministic cleanup
**Reason**: Refreshed in place with `[REQ-REACT-011]`, a single `contract` boundary, and cleanup stated as observable absence of later notifications.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-011`).

### Requirement: The signal system shall support before-update and after-update callbacks
**Reason**: Refreshed in place with `[REQ-REACT-012]` and a single `api` boundary covering both callback kinds and the equal-value case.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-012`).

### Requirement: CallbackConsumerNode shall bind to a SignalBase producer
**Reason**: Refreshed in place with `[REQ-REACT-013]` as an observable `api` binding contract; the producer typing mechanism moved to `reactive-invariants`.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-013`) and `INV-REACT-001`.

### Requirement: A producer cleaned within the current epoch SHALL NOT retain a stale dirty flag
**Reason**: Refreshed in place with `[REQ-REACT-014]` as an observable `contract` propagation guarantee; the flag-clearing mechanism moved to `reactive-invariants`.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-014`) and `INV-REACT-002`.

### Requirement: The notification sweep SHALL NOT re-mark a consumer already clean for the current epoch
**Reason**: Refreshed in place with `[REQ-REACT-015]` as observable exactly-once dispatch; the mark-time gate mechanism moved to `reactive-invariants`.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-015`) and `INV-REACT-002`.

### Requirement: Computed SHALL notify every callback consumer whose last-notified value changed after recompute
**Reason**: Refreshed in place with `[REQ-REACT-016]` and a single `api` boundary, with per-consumer comparison stated without last-notified storage internals.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-016`).

### Requirement: A detached callback consumer SHALL NOT be dispatched during an in-flight notification sweep
**Reason**: Refreshed in place with `[REQ-REACT-017]` as an observable `contract` guarantee; the edge snapshot mechanism moved to `reactive-invariants`.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-017`) and `INV-REACT-003`.

### Requirement: Registering an after-update callback on a dirty Computed SHALL use the current value as the baseline
**Reason**: Refreshed in place with `[REQ-REACT-018]` and a single `api` boundary, stated through registration-time baseline values.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-018`).

### Requirement: Consumer notification shall be isolated per consumer
**Reason**: Refreshed in place with `[REQ-REACT-019]`, a single `api` boundary, and phase restoration stated as normal notification on later mutations.
**Migration**: See the ADDED requirement with the same title (`REQ-REACT-019`).
