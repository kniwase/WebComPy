# Spec Delta

## ADDED Requirements

### Requirement: Component setup functions may be async def [REQ-ASETUP-001]

- **Boundary**: `api`

A setup function decorated with `define_component` MAY be `async def`. Creation SHALL store its coroutine without executing the body; the first render SHALL await it and render the returned template. A synchronous setup SHALL execute and initialize at creation.

#### Scenario: [API] Defining an async component

- **WHEN** a developer decorates an `async def` setup function with `define_component` and creates an instance in a rendering context
- **THEN** a component generator SHALL be returned without error
- **AND** creating an instance SHALL return a component instance whose setup body has not executed yet
- **AND** the component SHALL render its returned template when awaited during the first render

#### Scenario: [API] Awaiting an async operation during setup

- **WHEN** an `async def` setup body awaits an operation that resolves to a value and returns a template containing that value
- **THEN** the awaited operation SHALL execute during the first render
- **AND** the resolved value SHALL be present in the rendered DOM content

#### Scenario: [API] Sync component continues to work unchanged

- **WHEN** a developer decorates a synchronous setup function and creates an instance
- **THEN** the setup body SHALL execute at creation
- **AND** the rendered content SHALL equal the synchronous template returned by the body

### Requirement: Two-phase initialization for async components [REQ-ASETUP-002]

- **Boundary**: `contract`

For an `async def` setup, creation SHALL retain the unresolved coroutine and SHALL NOT initialize template content. The first render SHALL await it, initialize the component from the resolved template, then render lifecycle and children. Later renders SHALL NOT await setup again.

#### Scenario: [Contract] Async initialization deferred until render

- **WHEN** an async component is created
- **THEN** its setup coroutine SHALL be retained unresolved and its body SHALL NOT have executed an awaited operation
- **AND** no template DOM content SHALL exist for the component
- **AND** the unresolved setup SHALL be discoverable by a Suspense ancestor before rendering begins

#### Scenario: [Contract] Async component resolved during render

- **WHEN** the first render runs on an async component that has no Suspense ancestor
- **THEN** the setup coroutine SHALL be awaited to obtain the template
- **AND** the component SHALL initialize from that template and proceed with lifecycle hooks and child rendering

#### Scenario: [Contract] Async component under Suspense boundary

- **WHEN** an async component is a descendant of a Suspense boundary
- **THEN** the boundary SHALL collect the unresolved setup and show fallback content while it is pending
- **AND** the boundary SHALL await the setup and then render the component content in place of the fallback
- **AND** the component SHALL NOT await the same setup a second time during its own render

#### Scenario: [Contract] Async component renders only once

- **WHEN** an already-resolved async component is rendered a second time
- **THEN** the setup body SHALL NOT execute again
- **AND** the component SHALL proceed directly to normal rendering

### Requirement: SUSPENSE_RESOLVING_KEY shall enable Suspense to own async resolution [REQ-ASETUP-003]

- **Boundary**: `contract`

`SUSPENSE_RESOLVING_KEY` SHALL be provided as `True` in a child DI scope while a Suspense boundary resolves descendants on the server and during browser resolution. A descendant render SHALL skip its own setup await when the value is `True`; otherwise it SHALL await setup itself.

#### Scenario: [Contract] Resolving key is True during Suspense resolution

- **WHEN** a server Suspense render resolves descendants, or a browser Suspense resolution task executes
- **THEN** descendant renders SHALL observe `SUSPENSE_RESOLVING_KEY` as `True`
- **AND** descendant renders SHALL skip awaiting a setup that the boundary is resolving

#### Scenario: [Contract] Resolving key is absent outside Suspense

- **WHEN** a component render runs without a Suspense ancestor
- **THEN** `SUSPENSE_RESOLVING_KEY` SHALL be `False` or absent
- **AND** the component render SHALL await its own unresolved setup

#### Scenario: [Contract] Nested Suspense boundaries each provide their own scope

- **WHEN** an inner Suspense boundary wraps an async component inside an outer Suspense boundary
- **THEN** the inner boundary SHALL provide a new scope with `SUSPENSE_RESOLVING_KEY` as `True`
- **AND** components inside the inner boundary SHALL observe `True`
- **AND** after the inner boundary completes, its scope SHALL be disposed and components remaining in the outer boundary SHALL observe the outer scope value

#### Scenario: [Contract] Suspense removed before browser resolution completes

- **WHEN** a Suspense element is removed while browser-side resolution is still pending
- **THEN** pending resolution tasks SHALL be cancelled before element removal returns
- **AND** the resolution scope SHALL be disposed after the cancelled task unwinds
- **AND** fallback content SHALL NOT be replaced with children content after removal

#### Scenario: [Contract] Suspense resolves async descendants before descendant render

- **WHEN** a Suspense boundary renders async descendants
- **THEN** the boundary SHALL traverse the subtree and collect each unresolved setup
- **AND** the boundary SHALL await the collected setups concurrently
- **AND** each component SHALL initialize from its resolved template before its content replaces the fallback

#### Scenario: [Contract] Async component without Suspense resolves in own render

- **WHEN** an async component has no Suspense ancestor and its first render runs
- **THEN** the render SHALL await the unresolved setup directly
- **AND** the component SHALL initialize from the resolved template and render its content

### Requirement: Unresolved async setup is safe for tree traversal [REQ-ASETUP-004]

- **Boundary**: `contract`

Between creation and first render, an async component SHALL have no materialized template content. Traversal collecting pending setup SHALL read only pending state and SHALL NOT interpret tag, attributes, children, or template fields until resolution.

#### Scenario: [Contract] Suspense traversal during unresolved window

- **WHEN** a Suspense boundary traverses the subtree before rendering and encounters an unresolved async component
- **THEN** traversal SHALL collect the pending setup
- **AND** traversal SHALL NOT read uninitialized tag, attribute, child, or template values as template content
- **AND** traversal SHALL return without `AttributeError` or `TypeError` and fallback rendering SHALL proceed

#### Scenario: [Contract] Non-Suspense traversal during unresolved window

- **WHEN** traversal inspects an async component before its first render
- **THEN** the observed tag, attribute, and child values SHALL be the element defaults
- **AND** interpretation of template-dependent values SHALL be deferred until the pending setup resolves

#### Scenario: [Contract] Template absent until resolution

- **WHEN** an async component is created
- **THEN** the component SHALL have no template content
- **AND** when its first render completes, the resolved template content SHALL be present

### Requirement: FuncComponentDef type shall accept async callables [REQ-ASETUP-005]

- **Boundary**: `api`

`FuncComponentDef` SHALL accept a callable returning `ComponentTemplateResult` and a callable returning a coroutine of `ComponentTemplateResult`. `define_component` SHALL accept both forms and SHALL return a `ComponentGenerator` for each.

#### Scenario: [API] Async definition accepted by decorator factory

- **WHEN** a developer applies `define_component` to an `async def` setup function
- **THEN** the decorator SHALL accept the callable
- **AND** the result SHALL be a `ComponentGenerator` whose instances render in a rendering context

#### Scenario: [API] Async definition recognized as a component definition

- **WHEN** the framework checks whether a callable is a function-style component definition
- **THEN** an `async def` definition decorated with `define_component` SHALL be recognized
- **AND** the component-definition marker SHALL be present on the original callable, as for a synchronous definition

### Requirement: Context, lifecycle hooks, and DI scope shall work for async definitions [REQ-ASETUP-006]

- **Boundary**: `api`

At creation, the component context and effect scope SHALL be activated for the synchronous prefix of setup. During the awaited body, the same context, effect scope, and parent DI scope SHALL be re-activated; hooks, async results, and transferable signals registered in the body SHALL be captured after resolution.

#### Scenario: [API] Sync component hooks extracted during setup

- **WHEN** a sync component registers an `on_before_rendering` hook during setup
- **THEN** the hook SHALL be captured at creation
- **AND** the hook SHALL fire during render

#### Scenario: [API] Async component context and DI scope active in body

- **WHEN** an async setup body reads the active component context and injects a parent-provided DI value during its first render
- **THEN** the active context SHALL be the component's own context and SHALL NOT be `None`
- **AND** the injected value SHALL equal the parent-provided value

#### Scenario: [API] Async component effect scope active in body

- **WHEN** an async setup body creates a reactive effect during its first render
- **THEN** the effect SHALL belong to the component effect scope
- **AND** the effect cleanup SHALL run when the component is destroyed

#### Scenario: [API] Composable effects tracked by component effect scope

- **WHEN** a composable creates reactive effects inside an async setup body during its first render
- **THEN** the effects SHALL be tracked by the component effect scope
- **AND** the effects SHALL be cleaned up when the component is destroyed

#### Scenario: [API] Async component hooks registered in body are captured

- **WHEN** an async setup body registers an `on_before_rendering` hook
- **THEN** after the body resolves, the hook SHALL be stored for the component
- **AND** the hook SHALL fire during the rendering phase that follows resolution

#### Scenario: [API] Async component async results captured after body resolution

- **WHEN** an async setup body registers an async result through a composable during its first render
- **THEN** after the body resolves, the async result SHALL be registered on the component
- **AND** the async result SHALL be included in collected transfer data

#### Scenario: [API] Sync component behavior unchanged

- **WHEN** a sync component is rendered
- **THEN** context activation, hook capture, and signal collection SHALL behave as at synchronous creation
- **AND** no deferred setup await SHALL occur during render

### Requirement: ComponentRenderState shall bundle render-time context [REQ-ASETUP-007]

- **Boundary**: `contract`

`ComponentRenderState` SHALL be a dataclass with required `context`, `effect_scope`, and `framework_cleanup` fields. Component creation SHALL store one instance bundling that component context and scope; `framework_cleanup` SHALL dispose the child DI scope and the effect scope.

#### Scenario: [Contract] Render state is created during setup

- **WHEN** a component is created
- **THEN** one render state SHALL bundle its context and effect scope
- **AND** destroying the component SHALL run framework cleanup before the user destroy hook

#### Scenario: [Contract] Render state available for re-activation

- **WHEN** the first render awaits an async setup body
- **THEN** the context and effect scope from the bundled render state SHALL be active in the body
- **AND** effects created in the body SHALL join that effect scope

### Requirement: component_context() shall centralize ContextVar activation [REQ-ASETUP-008]

- **Boundary**: `api`

`component_context(state)` SHALL activate the component context and effect scope from `state` on entry and restore prior values on exit, including on exception. Setup SHALL use it for synchronous execution and the first render SHALL use it to re-activate an async body.

#### Scenario: [API] component_context activates and resets ContextVars

- **WHEN** a `component_context` block for a component state is entered and then exited
- **THEN** inside the block the active component context SHALL be the state context and the active effect scope SHALL be the state effect scope
- **AND** on exit both values SHALL return to their previous values

#### Scenario: [API] component_context resets on exception

- **WHEN** an exception is raised inside a `component_context` block
- **THEN** both active values SHALL be restored before the exception propagates
- **AND** the exception SHALL propagate to the caller

#### Scenario: [API] Nested component_context calls work correctly

- **WHEN** a child component context block is entered inside a parent component context block
- **THEN** the child context and effect scope SHALL be active inside the child block
- **AND** on child exit the parent context and effect scope SHALL be active again

### Requirement: Suspense SHALL activate component context during parallel coroutine resolution [REQ-ASETUP-009]

- **Boundary**: `contract`

When Suspense resolves async descendants concurrently, each setup body SHALL run with its own component context, effect scope, and DI parent scope active. After concurrent resolution, Suspense SHALL refresh each component hooks, async results, and transferable signals before rendering descendants.

#### Scenario: [Contract] Suspense runs each body with its own context

- **WHEN** Suspense resolves async descendant setups concurrently
- **THEN** each body SHALL execute with its own component context active
- **AND** composables called in each body SHALL operate on that component context

#### Scenario: [Contract] Parallel resolution does not cross-contaminate contexts

- **WHEN** multiple async components are resolved in parallel by Suspense
- **THEN** each body SHALL observe its own component identity and its own DI values
- **AND** no body SHALL observe another concurrently resolved component context or provided value

#### Scenario: [Contract] Hooks captured after Suspense resolution

- **WHEN** an async component inside Suspense registers lifecycle hooks during body execution and concurrent resolution completes
- **THEN** the registered hooks SHALL be available for the component rendering and destroy phases
- **AND** the hooks SHALL fire in those phases

### Requirement: Error handling for failed async setup [REQ-ASETUP-010]

- **Boundary**: `api`

If an awaited async setup raises or is cancelled during first render, the failure SHALL propagate to the render caller. Pending-setup cleanup SHALL run destroy hooks once, dispose effect and DI scopes, detach the component from its parent, and leave no mounted template nodes.

#### Scenario: [API] Async setup failure cleans up and propagates

- **WHEN** an async setup body awaits and then raises an exception during first render
- **THEN** the exception SHALL propagate to the render caller
- **AND** the registered destroy hook SHALL run exactly once, disposing effects, listeners, and scopes
- **AND** the component SHALL be absent from its parent children and no partial template nodes SHALL remain mounted

### Requirement: define_component decorator shall preserve async def [REQ-ASETUP-011]

- **Boundary**: `api`

`define_component` SHALL store the original callable unchanged in the returned `ComponentGenerator` and SHALL set the component-definition marker on that callable. Async detection SHALL use the original callable, so an `async def` setup remains coroutine-function detectable.

#### Scenario: [API] define_component decorates an async function

- **WHEN** `define_component` decorates an `async def` setup function
- **THEN** the component-definition marker SHALL be set on the original callable
- **AND** the original callable SHALL be detectable as a coroutine function
- **AND** the returned generator SHALL NOT itself be a coroutine function
- **AND** calling the generator in a rendering context SHALL return a component instance

## REMOVED Requirements

### Requirement: Component setup functions may be async def
**Reason**: Refreshed with a REQ-ASETUP identifier, a single Boundary, and scrubbed private implementation names.
**Migration**: Replaced by REQ-ASETUP-001 in the ADDED Requirements of this delta.

### Requirement: Two-phase initialization for async components
**Reason**: Refreshed with a contract Boundary and observable deferred-initialization behavior.
**Migration**: Replaced by REQ-ASETUP-002 in the ADDED Requirements of this delta.

### Requirement: SUSPENSE_RESOLVING_KEY shall enable Suspense to own async resolution
**Reason**: Refreshed with verified server and browser scope lifetime and corrected removal ordering.
**Migration**: Replaced by REQ-ASETUP-003 in the ADDED Requirements of this delta.

### Requirement: _pending_async_template observability window is safe for tree traversal
**Reason**: Refreshed without the private pending-state name, as observable unresolved-setup traversal behavior.
**Migration**: Replaced by REQ-ASETUP-004 in the ADDED Requirements of this delta.

### Requirement: FuncComponentDef type shall accept async callables
**Reason**: Refreshed with current public callable and template result type names.
**Migration**: Replaced by REQ-ASETUP-005 in the ADDED Requirements of this delta.

### Requirement: Context, lifecycle hooks, and DI scope shall work for async definitions
**Reason**: Refreshed with verified hook, effect scope, DI, and transfer capture after body resolution.
**Migration**: Replaced by REQ-ASETUP-006 in the ADDED Requirements of this delta.

### Requirement: ComponentRenderState shall bundle render-time context
**Reason**: Refreshed with the required cleanup field and cleanup-before-user-hook ordering.
**Migration**: Replaced by REQ-ASETUP-007 in the ADDED Requirements of this delta.

### Requirement: component_context() shall centralize ContextVar activation
**Reason**: Refreshed as a public API contract for context and effect scope activation.
**Migration**: Replaced by REQ-ASETUP-008 in the ADDED Requirements of this delta.

### Requirement: Suspense SHALL activate component context during parallel coroutine resolution
**Reason**: Refreshed as observable per-component context and DI isolation during concurrent resolution.
**Migration**: Replaced by REQ-ASETUP-009 in the ADDED Requirements of this delta.

### Requirement: Error handling for failed async setup
**Reason**: Refreshed with verified pending-setup cleanup, single destroy-hook execution, and propagation.
**Migration**: Replaced by REQ-ASETUP-010 in the ADDED Requirements of this delta.

### Requirement: define_component decorator shall preserve async def
**Reason**: Refreshed with verified marker and coroutine-function placement on the original callable.
**Migration**: Replaced by REQ-ASETUP-011 in the ADDED Requirements of this delta.
