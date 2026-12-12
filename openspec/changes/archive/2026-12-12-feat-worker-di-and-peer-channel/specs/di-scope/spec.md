# Spec Delta

## MODIFIED Requirements

### Requirement: DIScope dispose shall invalidate the scope and its children
`DIScope.dispose()` SHALL be idempotent, mark the scope as invalid (preventing further resolution through its local providers), detach the scope from its parent's `_children` collection when the parent is not already disposed, and recursively dispose all child scopes while preserving insertion order on active children. Provided values SHALL NOT be automatically cleaned up.

#### Scenario: Disposing a component's DI scope
- **WHEN** a component with a child DI scope is destroyed
- **THEN** the child scope SHALL be disposed and detached from its parent scope's `_children` collection
- **AND** `inject()` from descendant scopes SHALL skip the disposed scope

#### Scenario: Disposing does not clean up provided values
- **WHEN** a scope provides a `DatabaseConnection` and is then disposed
- **THEN** the `DatabaseConnection` SHALL NOT be automatically closed
- **AND** the developer SHALL be responsible for cleanup via `on_before_destroy` or a per-call `AsyncExitStack`

#### Scenario: Repeated child scope creation and disposal on a long-lived parent leaves zero retained children
- **WHEN** a long-lived parent `DIScope` (such as a `WorkerServer.di_scope` or server scope) repeatedly executes `child = parent.create_child()` followed by `child.dispose()` across thousands of cycles
- **THEN** each `child.dispose()` call SHALL remove `child` from `parent._children`
- **AND** `len(parent._children)` SHALL equal `0` once all active child scopes have been disposed
