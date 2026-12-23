# Delta for async-component-setup

## MODIFIED Requirements

### Requirement: FuncComponentDef type shall accept async callables [REQ-ASETUP-005]

- **Boundary**: `api`

Component setup typing (using the internal `FuncComponentDef` union type, not exported at `webcompy.components` top level) SHALL accept a callable returning `ComponentTemplateResult` and a callable returning a coroutine of `ComponentTemplateResult`. `define_component` SHALL accept both forms and SHALL return a `ComponentGenerator` for each.

#### Scenario: [API] Async definition accepted by decorator factory

- **WHEN** a developer applies `define_component` to an `async def` setup function
- **THEN** the decorator SHALL accept the callable
- **AND** the result SHALL be a `ComponentGenerator` whose instances render in a rendering context

#### Scenario: [API] Async definition recognized as a component definition

- **WHEN** the framework checks whether a callable is a function-style component definition
- **THEN** an `async def` definition decorated with `define_component` SHALL be recognized
- **AND** the component-definition marker SHALL be present on the original callable, as for a synchronous definition
