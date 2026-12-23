# Effect

## Purpose

An effect is a side-effecting function that automatically tracks its reactive dependencies and re-executes when they change. Effects replace manual `on_after_updating` / `on_before_updating` callback registration for the common case of reacting to state changes, providing automatic dependency tracking, lifecycle-bound cleanup, and consistent execution ordering. Effects are the foundation for composable stateful logic in WebComPy.

## Requirements

### Requirement: Effect shall automatically track reactive dependencies [REQ-EFFECT-001]

- **Boundary**: `api`

`effect(fn)` SHALL run `fn` immediately, track every reactive value read during that run, and re-run `fn` when a tracked value changes. Dependencies SHALL be re-tracked on each run, so values no longer read SHALL NOT trigger later runs.

#### Scenario: [API] Basic effect tracks a reactive value

- **WHEN** `count = Signal(0)` is created and an effect records `count.value`
- **THEN** the effect SHALL execute immediately with `0`
- **AND** when `count.value` is set to `1`, the effect SHALL re-execute with `1`

#### Scenario: [API] Effect tracks dynamic dependencies

- **WHEN** an effect reads `a.value` while `flag.value` is `True` and `b.value` while it is `False`, and `flag.value` is set to `False`
- **THEN** the effect SHALL re-execute reading `b.value`
- **AND** later changes to `a.value` SHALL NOT trigger the effect
- **AND** later changes to `b.value` SHALL trigger the effect

### Requirement: Effect shall support cleanup callbacks [REQ-EFFECT-002]

- **Boundary**: `api`

An effect function MAY return a cleanup callable; `on_cleanup` SHALL be used when the return value is not callable. The cleanup SHALL run before each re-execution and once on disposal, and `handle.dispose()` SHALL stop all later re-executions.

#### Scenario: [API] Cleanup on re-execution

- **WHEN** an effect registers a cleanup callback and a tracked dependency changes
- **THEN** the cleanup callback SHALL run before the effect re-executes
- **AND** the effect function SHALL execute after the cleanup

#### Scenario: [API] Cleanup on scope destruction

- **WHEN** the scope owning an effect is disposed
- **THEN** the pending cleanup callback SHALL run exactly once
- **AND** later dependency changes SHALL NOT re-run the disposed effect

### Requirement: Effect shall support scoped lifecycle management [REQ-EFFECT-003]

- **Boundary**: `api`

`EffectScope` (exported from `webcompy.signal`) SHALL collect effects created while active in that scope, and `scope.dispose()` SHALL run each collected effect's pending cleanup once, remove its reactive subscriptions, and stop further re-executions. Effects created under a nested scope SHALL belong to the innermost active scope. (`effect_scope`/`create_effect_scope` helpers are internal, and `EffectScope` has no context-manager methods.)

#### Scenario: [API] Component-scoped effect cleanup

- **WHEN** effects are created inside an active effect scope during component initialization and `scope.dispose()` is called
- **THEN** every pending cleanup callback SHALL run exactly once
- **AND** later dependency changes SHALL NOT re-run the disposed effects

#### Scenario: [API] Nested effect scopes

- **WHEN** an effect is created inside a nested scope within an outer scope
- **THEN** the effect SHALL belong to the innermost active scope
- **AND** disposing the outer scope alone SHALL NOT dispose the nested effect

### Requirement: Effect execution shall be batched in browser context [REQ-EFFECT-004]

- **Boundary**: `contract`

In a browser environment, dependency changes SHALL be queued on the host scheduler and flushed as one macro task, so multiple synchronous changes SHALL cause one re-run observing the final values. Without a host scheduler, each change SHALL re-run effects synchronously.

#### Scenario: [Contract] Multiple synchronous changes batched

- **WHEN** a developer sets `a.value = 1`, then `a.value = 2` in the same synchronous block in a browser environment
- **THEN** after the queued flush, the effect SHALL have re-run once for those changes, observing `a.value == 2`
- **AND** the effect SHALL NOT have run for the intermediate value `1`

#### Scenario: [Contract] Synchronous execution without a host scheduler

- **WHEN** effects run with no host scheduler available, as in SSG or server rendering
- **THEN** each dependency change SHALL re-run the effect synchronously
- **AND** no macro-task batching SHALL be applied
