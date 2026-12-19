## ADDED Requirements

### Requirement: [REQ-RHOOK-001] Verb-Named Hook Registration Methods on `Router`

`Router` SHALL provide three verb-named hook registration methods that append to the existing public hook lists (`before_route_change`, `after_route_change`, `on_route_error`) without renaming or removing those attributes:

- `add_before_change_hook(guard)` -> appends `guard` to `self.before_route_change` and returns `guard`
- `add_after_change_hook(callback)` -> appends `callback` to `self.after_route_change` and returns `callback`
- `add_route_error_hook(handler)` -> appends `handler` to `self.on_route_error` and returns `handler`

Each method MUST work both as a decorator (`@router.add_before_change_hook`) and as a direct function call (`router.add_before_change_hook(guard)`), preserving registration order alongside direct `.append(...)` mutations on the public lists.

#### Scenario: Decorator and direct-call hook registration execute in registration order

- **WHEN** `@router.add_before_change_hook` registers `guard_a` and `router.add_before_change_hook(guard_b)` registers `guard_b`, followed by `router.before_route_change.append(guard_c)`
- **THEN** `router.before_route_change` SHALL contain `[guard_a, guard_b, guard_c]` in order, each method SHALL return the exact callable passed to it, and navigation SHALL invoke all three guards sequentially

#### Scenario: After-change and error hooks fire on navigation and guard failure

- **WHEN** callbacks are registered via `@router.add_after_change_hook` and `@router.add_route_error_hook`
- **THEN** successful navigation SHALL invoke the after-change callback and an exception raised inside a navigation guard SHALL cancel navigation and invoke the route error hook

### Requirement: [REQ-RHOOK-002] Request-Scoped Clones Inherit Verb-Registered Hooks

Hooks registered via `add_before_change_hook`, `add_after_change_hook`, and `add_route_error_hook` MUST be inherited by request-scoped router clones created via `_clone_for_request()` without mutating the parent `Router`'s hook lists when the clone is modified.

#### Scenario: Cloned router executes verb-registered hooks in isolation

- **WHEN** a guard is registered via `@router.add_before_change_hook` and a request clone is created via `router._clone_for_request()`
- **THEN** navigation on the cloned router SHALL execute the guard, and appending an extra hook on the clone SHALL NOT mutate the root `router.before_route_change` list
