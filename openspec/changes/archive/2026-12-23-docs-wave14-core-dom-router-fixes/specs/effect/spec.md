# Delta for effect

## MODIFIED Requirements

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
