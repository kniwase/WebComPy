# Component System

## Purpose

Components are the primary abstraction for building UIs. A component encapsulates a piece of the interface — its structure, behavior, and styling — into a reusable unit. This enables developers to decompose a complex page into manageable pieces, compose those pieces together, and reason about each piece independently.

WebComPy uses function-style components defined with `@define_component`. A setup function receives a `ComponentContext` and returns an element tree. Standalone lifecycle decorators (`@on_before_rendering`, `@on_after_rendering`, `@on_before_destroy`) register hooks without requiring explicit context access. Composables like `use_async_result` and `use_async` encapsulate stateful logic for reuse across components.

Components also provide recursive `cls` / `ClassValue` styling hooks, `display=` zero-specificity host rules, and `webcompy.css` declarative/utility styling collected into per-`RenderContext` critical CSS, plus document head management so that each page component can declare its own title and meta tags.

**What WebComPy does not yet provide:** Component IDs are generated via MD5 hash, which is not collision-proof for very large applications.

## Requirements

### Requirement: Components shall be defined as reusable, self-contained units [REQ-COMP-001]

- **Boundary**: `api`

`define_component` SHALL turn a setup function into a reusable component whose setup receives a `ComponentContext` exposing `props`, `slots()`, lifecycle registration, and head helpers. Calling the component SHALL render one custom-element wrapper node containing the returned element tree.

#### Scenario: [API] Creating a function-style component

- **WHEN** a developer decorates a setup function with `@define_component("my-widget")`
- **THEN** the function SHALL receive a `ComponentContext` with `props`, `slots()`, lifecycle hooks, and head management
- **AND** uses of the component SHALL render a `<my-widget>` wrapper containing the returned tree

#### Scenario: [API] Registering lifecycle hooks via standalone decorators

- **WHEN** a developer uses `@on_after_rendering` inside a function-style component setup
- **THEN** the decorated function SHALL be registered as an after-rendering hook
- **AND** the behavior SHALL be equivalent to `context.on_after_rendering(func)`

### Requirement: Components shall receive data via props [REQ-COMP-002]

- **Boundary**: `api`

A parent SHALL pass data by calling a component with props; the child's setup SHALL receive that value through `context.props`, including reactive values usable in its template.

#### Scenario: [API] Passing user data to a profile component

- **WHEN** a parent renders `UserProfile(user_data)`
- **THEN** the `UserProfile` component SHALL receive `user_data` as `context.props`
- **AND** the component SHALL be able to use reactive values from props in its template

### Requirement: Components shall support slots for content projection [REQ-COMP-003]

- **Boundary**: `api`

`context.slots(name, fallback)` SHALL return the parent-provided content for `name` when present and SHALL render the fallback callable's result when no content is provided for that name.

#### Scenario: [API] Using a named slot with provided content

- **WHEN** a parent provides content for the `"header"` slot and the component calls `context.slots("header", fallback=fallback)`
- **THEN** the parent's content SHALL be rendered

#### Scenario: [API] Using a named slot fallback

- **WHEN** no content is provided for the `"header"` slot
- **THEN** the fallback result SHALL be rendered

### Requirement: Components shall manage their lifecycle [REQ-COMP-010]

- **Boundary**: `api`

Components SHALL support `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` hooks, registrable via context methods or standalone decorators with equivalent effect. Destroy hooks SHALL run when the component is removed and registered cleanups SHALL run exactly once.

#### Scenario: [API] Using standalone lifecycle decorators in a function-style component

- **WHEN** a developer uses `@on_after_rendering` or `@on_before_destroy` inside a `@define_component` setup
- **THEN** the hooks SHALL fire at the same points as the corresponding context methods
- **AND** the hooks SHALL be cleaned up when the component is destroyed

#### Scenario: [API] Cleaning up before destruction

- **WHEN** a component is removed from the tree
- **THEN** its `on_before_destroy` callback SHALL fire exactly once

### Requirement: Component after-rendering lifecycle hook shall be deferred when triggered by reactive navigation [REQ-COMP-011]

- **Boundary**: `api`

When a reactive update or route change triggers `on_after_rendering`, the hook SHALL run only after reactive propagation and the DOM update complete, never synchronously inside the triggering reactive callback.

#### Scenario: [API] Navigating to a page that starts async operations in on_after_rendering

- **WHEN** a user navigates to a new page whose component starts an async operation in `on_after_rendering`
- **THEN** the operation SHALL run without error after the component is mounted in the DOM

#### Scenario: [API] Direct URL access to a page with on_after_rendering

- **WHEN** a page with an `on_after_rendering` hook is loaded directly by URL
- **THEN** the hook SHALL fire after the component is fully rendered, consistent with navigation

### Requirement: Component setup shall integrate with DI scope [REQ-COMP-012]

- **Boundary**: `api`

Component setup SHALL run with the enclosing DI scope active. Calling `provide()` during setup SHALL create a child scope for descendant resolution, and leaving setup SHALL restore the previously active scope.

#### Scenario: [API] Component provides a value during setup

- **WHEN** a component setup calls `provide(ThemeKey, dark_theme)`
- **THEN** `ThemeKey` SHALL be available to descendant components via `inject(ThemeKey)`

#### Scenario: [API] Component injects a value during setup

- **WHEN** a component setup calls `inject(RouterKey)` and an ancestor scope provides `RouterKey`
- **THEN** the component SHALL receive the provided value

#### Scenario: [API] Component setup restores DI scope on exit

- **WHEN** a component setup completes or raises
- **THEN** the previously active DI scope SHALL be active again

### Requirement: Component destruction shall dispose DI scope [REQ-COMP-013]

- **Boundary**: `contract`

Destroying a component that created a child DI scope during setup SHALL dispose that scope and descendant scopes; destroying a component without such a scope SHALL dispose no DI scope.

#### Scenario: [Contract] Destroying a component with a DI scope

- **WHEN** a component that called `provide()` during setup is destroyed
- **THEN** its child DI scope and descendant scopes SHALL be disposed

#### Scenario: [Contract] Destroying a component without a DI scope

- **WHEN** a component that did not call `provide()` during setup is destroyed
- **THEN** no DI scope disposal SHALL occur

### Requirement: Context shall provide a provide method [REQ-COMP-014]

- **Boundary**: `api`

The component context SHALL provide `provide(key, value)` equivalent to calling the module-level `provide(key, value)` during setup.

#### Scenario: [API] Using context.provide in a component

- **WHEN** a developer calls `context.provide(ThemeKey, theme)` inside a component setup
- **THEN** descendants SHALL resolve `ThemeKey` exactly as with module-level `provide(ThemeKey, theme)`

### Requirement: Components shall manage document head properties [REQ-COMP-015]

- **Boundary**: `api`

A component SHALL set document title and meta through its context (`set_title`, `set_meta`) into its app's head store. The most recently rendered title SHALL win, and destroying the component SHALL remove its title and meta entries without affecting other apps.

#### Scenario: [API] Setting the page title from a component

- **WHEN** a component calls `context.set_title("My Page")`
- **THEN** the document title SHALL update to `"My Page"` in that app's scope
- **AND** destroying the component SHALL remove its title entry from the store

#### Scenario: [API] Multiple apps with independent head management

- **WHEN** two `WebComPyApp` instances exist simultaneously
- **THEN** each app SHALL have its own head store and title or meta changes in one app SHALL NOT affect the other

### Requirement: Component detachment shall dispose DI scope and effect scope when the node is adopted [REQ-COMP-016]

- **Boundary**: `contract`

When a component subtree is replaced and its root DOM node is adopted by a new component, the old component's destroy cleanup SHALL run, disposing its effect scope and child DI scope and clearing its head entries, without removing the adopted node.

#### Scenario: [Contract] Detaching a component whose node is adopted during patching

- **WHEN** a component's DOM node is adopted by a new component while the old subtree is patched
- **THEN** the old component's destroy cleanup SHALL dispose its effect scope and child DI scope
- **AND** the adopted DOM node SHALL remain in the document

### Requirement: Async component setup failure shall run hooks registered inside the async body [REQ-COMP-017]

- **Boundary**: `api`

If an async setup registers destroy hooks and then raises or is cancelled, destruction SHALL run the hooks registered inside the async body exactly once, remove the component without re-running setup, and preserve cleanup-before-user-hook order on success.

#### Scenario: [API] Listener cleanup registered in a failed async setup

- **WHEN** an async setup body registers a `use_window_event` cleanup and then raises
- **THEN** the cleanup registered inside the async body SHALL run exactly once
- **AND** the component SHALL be removed from its parent without re-running the failed setup

#### Scenario: [API] Existing cleanup ordering is preserved on success

- **WHEN** an async setup registers both an effect and a user `on_before_destroy` hook and the component is destroyed normally
- **THEN** framework cleanup SHALL run before the async-body-registered user hook

### Requirement: Component registration shall enforce unique names with per-app stores [REQ-COMP-018]

- **Boundary**: `contract`

Each app SHALL own a component registry keyed by component name and custom-element name. A duplicate name or tag within one app SHALL raise `WebComPyComponentException`. Import-time registration without an app scope SHALL defer to the first activated app scope and SHALL NOT register into a second app.

#### Scenario: [Contract] Registering duplicate component names within the same app

- **WHEN** a developer defines two components with the same name in one application
- **THEN** `WebComPyComponentException` SHALL be raised naming the duplicate

#### Scenario: [Contract] Registering colliding custom-element names within the same app

- **WHEN** two distinct generators in one app resolve to the same custom-element name
- **THEN** `WebComPyComponentException` SHALL be raised identifying the colliding custom-element name

#### Scenario: [Contract] Per-app component store isolation

- **WHEN** two `WebComPyApp` instances exist with different component sets
- **THEN** each app's registry SHALL contain only its own components and `webcompy.css` Critical CSS collection SHALL be isolated per app

#### Scenario: [Contract] Import-time registration without DI scope

- **WHEN** a `@define_component` function is defined at module level before any app exists
- **THEN** registration information SHALL be retained locally and the component SHALL register into the first app whose scope becomes active
- **AND** it SHALL NOT also register into a second app's registry

### Requirement: Components shall restore Signal values via factory-skip during setup [REQ-COMP-022]

- **Boundary**: `contract`

During hydration, `use_state`, `use_reactive_list`, and `use_reactive_dict` SHALL check the hydration payload provided through DI before running their factory; a transferred value SHALL skip the factory and initialize the signal before first render. Signals created outside composables SHALL NOT be transferred or restored.

#### Scenario: [Contract] Factory-skip restores value before first render

- **WHEN** a component is hydrated and the payload contains a value for this composable's key
- **THEN** the factory SHALL be skipped and the restored value SHALL be available before template evaluation

#### Scenario: [Contract] Component without transfer data runs factory

- **WHEN** a component is hydrated and the payload lacks a value for this composable's key
- **THEN** the composable SHALL run its factory and SHALL register the signal for future transfer

#### Scenario: [Contract] Signals created outside composables are not restored

- **WHEN** a component creates a signal directly rather than via a composable
- **THEN** the signal SHALL NOT be collected for transfer and SHALL NOT be restored from the payload

### Requirement: Components shall support an on_error_captured setup hook [REQ-COMP-027]

- **Boundary**: `api`

`context.on_error_captured(fn)` SHALL register a hook receiving a descendant's raised exception; returning `False` SHALL mark it handled and stop boundary engagement. Registration outside setup SHALL raise `LookupError`, and hooks SHALL be released on destroy.

#### Scenario: [API] Registration during setup

- **WHEN** a setup calls `context.on_error_captured(lambda err: False)` and a descendant later raises
- **THEN** the hook SHALL be invoked with the exception and returning `False` SHALL prevent boundary engagement

#### Scenario: [API] Registration outside setup raises

- **WHEN** `on_error_captured` registration is attempted outside a component setup
- **THEN** `LookupError` SHALL be raised

#### Scenario: [API] Hooks released on destroy

- **WHEN** a component with captured-error hooks is destroyed
- **THEN** its hooks SHALL no longer be invoked for subsequent errors

### Requirement: define_component shall support an optional custom-element-name argument with derivation [REQ-COMP-028]

- **Boundary**: `api`

`define_component` SHALL be a called decorator factory accepting optional `custom_element_name`. Provided tags SHALL be validated as lowercase, hyphenated, and non-reserved; omitted tags SHALL be derived in kebab-case from the function name and validated, with no round-trip check. Bare use or re-decoration SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Derived name from multi-word function

- **WHEN** a developer decorates `def UserCard(context)` with `@define_component()`
- **THEN** definition SHALL succeed and the generator SHALL retain `user-card`

#### Scenario: [API] Non-round-tripping acronym is accepted in derived form

- **WHEN** a developer decorates `def HTTPRequest(context)` with `@define_component()`
- **THEN** definition SHALL succeed with `http-request` while the function keeps the name `HTTPRequest`

#### Scenario: [API] Derived name without hyphen fails with guidance

- **WHEN** a developer decorates `def App(context)` with `@define_component()`
- **THEN** `WebComPyComponentException` SHALL be raised because `app` has no hyphen, guiding toward renaming or an explicit tag

#### Scenario: [API] Reserved derived name fails

- **WHEN** a developer decorates `def FontFace(context)` with `@define_component()`
- **THEN** `WebComPyComponentException` SHALL be raised because `font-face` is reserved, guiding toward renaming or an explicit tag

#### Scenario: [API] Explicit tag decoupled from function name

- **WHEN** a developer decorates `def Card(context)` with `@define_component("user-card")`
- **THEN** definition SHALL succeed retaining `user-card` and `Card` with no mismatch error

#### Scenario: [API] Explicit tag passed by keyword

- **WHEN** a developer decorates a setup function with `@define_component(custom_element_name="user-card")`
- **THEN** definition SHALL behave identically to the positional form

#### Scenario: [API] Invalid explicit tag rejected

- **WHEN** a developer supplies an explicit tag that is not lowercase, lacks a hyphen, or is reserved
- **THEN** `WebComPyComponentException` SHALL be raised and the component SHALL not be registered

#### Scenario: [API] Bare undecorator form guides toward calling the factory

- **WHEN** a developer applies `define_component` directly as `@define_component` without calling it
- **THEN** definition SHALL fail directing the developer to `@define_component(...)` with parentheses

#### Scenario: [API] Re-decorating a component definition is rejected

- **WHEN** a developer applies `@define_component(...)` a second time to an already-defined component
- **THEN** `WebComPyComponentException` SHALL identify the object as already a component definition

### Requirement: Component setup functions may return multiple renderable roots [REQ-COMP-030]

- **Boundary**: `api`

A setup function MAY return a single renderable, a list or tuple of renderables, text, a reactive value, or `None`, normalized by child-rendering rules and rendered in order inside the wrapper. A fragment result SHALL be accepted as one child, and the component SHALL report exactly one parent-facing node.

#### Scenario: [API] Returning multiple roots

- **WHEN** a component returns `[html.HEADER({}, "Title"), html.MAIN({}, "Body"), html.FOOTER({}, "Footer")]`
- **THEN** all three SHALL render as ordered children of the wrapper and the parent SHALL treat the component as one node

#### Scenario: [API] Returning a fragment result

- **WHEN** a component returns the fragment produced by `render_markdown("# Title\n\nText.", ctx)`
- **THEN** the fragment's children SHALL render inside the wrapper with no root type error

### Requirement: ComponentContext shall provide document-connection hooks for named components [REQ-COMP-031]

- **Boundary**: `api`

`ComponentContext.on_mounted` and `on_unmounted` SHALL accept synchronous or asynchronous callbacks, store them per instance, invoke them at custom-element connection and disconnection, and release them with the component binding without altering existing lifecycle hooks.

#### Scenario: [API] Registering document-connection hooks

- **WHEN** a named component calls `context.on_mounted(on_mount)` and `context.on_unmounted(on_unmount)` during setup
- **THEN** both callbacks SHALL be invoked at the custom-element document-connection points

#### Scenario: [API] Keeping existing lifecycle hooks

- **WHEN** a component registers `on_before_rendering`, `on_after_rendering`, or `on_before_destroy` alongside connection hooks
- **THEN** each existing hook SHALL retain its trigger and ordering

### Requirement: Document-connection hooks shall be available as standalone decorators [REQ-COMP-032]

- **Boundary**: `api`

Standalone `@on_mounted` and `@on_unmounted` decorators SHALL be usable inside setup equivalently to context methods; use outside setup SHALL raise `LookupError`.

#### Scenario: [API] Registering hooks via standalone decorators

- **WHEN** a named component applies `@on_mounted` and `@on_unmounted` inside setup
- **THEN** both callbacks SHALL be registered for that instance equivalently to the context methods

#### Scenario: [API] Using a standalone decorator outside setup

- **WHEN** `@on_mounted` or `@on_unmounted` is applied outside a component setup
- **THEN** `LookupError` SHALL be raised indicating required setup context

### Requirement: Components shall support zero-argument and keyword-argument props invocation [REQ-COMP-034]

- **Boundary**: `api`

Calling a component with zero arguments (`MyComponent()`) SHALL pass `None` as `context.props`, and keyword arguments (`MyComponent(title="Tasks", count=2)`) SHALL pass a `dict[str, Any]`. The keywords `slots` and `key` SHALL be reserved (slot dictionary and reconciliation key) and never become props; props using those names SHALL use the positional form. Passing a positional `props` together with keyword props SHALL raise `TypeError`.

#### Scenario: [API] Zero-argument call on a component with no props

- **WHEN** a parent invokes `ThemeToggle()` with no positional arguments
- **THEN** `ThemeToggle` setup SHALL receive `context.props is None` and render its wrapper and children

#### Scenario: [API] Keyword-argument props invocation and positional mixing rejection

- **WHEN** a parent invokes `GreetingCard(name="Alice", count=3)`
- **THEN** `GreetingCard` setup SHALL receive `{"name": "Alice", "count": 3}` in `context.props`
- **AND** invoking `GreetingCard({"name": "Alice"}, count=3)` SHALL raise `TypeError`

#### Scenario: [API] Reserved keyword names stay available through the positional form

- **WHEN** a parent invokes `Pager(key="p1", page=2)` and `Pager({"key": "p1", "slots": 3})`
- **THEN** the first call SHALL receive `{"page": 2}` as props with `"p1"` as reconciliation key, and the second SHALL receive `{"key": "p1", "slots": 3}` unchanged as props

### Requirement: Components shall support subscript slot projection [REQ-COMP-035]

- **Boundary**: `api`

Indexing a not-yet-set-up `Component` (`MyComponent(...)[...]`) or a `ComponentGenerator` (`MyComponent[...]`, equivalent to `MyComponent()[...]`) SHALL return a new not-yet-set-up `Component` whose `"default"` slot renders the regular child items and whose named slots come from `slot(...)` entries. Duplicate slot names, or combining subscript slots with a non-empty `slots=` argument, SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Projecting default and named slots via subscript syntax

- **WHEN** a parent renders `PanelCard(title="Summary")[slot("header")[strong["Top"]], p["Body"], slot("footer", lambda: span["End"])]`
- **THEN** `context.slots("header")`, `context.slots("default")`, and `context.slots("footer")` SHALL render the projected header, body, and lazy footer content respectively

#### Scenario: [API] Duplicate slot names or mixing slots= with subscript raises an exception

- **WHEN** a parent evaluates `PanelCard(slots={"default": lambda: p["A"]})[p["B"]]` or `PanelCard()[slot("header")[p["A"]], slot("header")[p["B"]]]`
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Component setup shall be deferred until materialization and run exactly once [REQ-COMP-036]

- **Boundary**: `api`

Calling a `ComponentGenerator` SHALL return a `Component` whose setup is deferred until it is adopted as a child, rendered, or mounted as the root, and SHALL then run exactly once inside the DI scope active at the call. A component superseded by `[...]` before materialization SHALL never run setup. Subscripting a component after its setup has run SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Keyword props with subscript slots run setup once

- **WHEN** a parent renders `PanelCard(title="Summary")[p["Body"]]` where `PanelCard` counts setup invocations and reads `context.slots("default")` during setup
- **THEN** the setup count SHALL equal `1` and setup SHALL observe the projected `"default"` slot

#### Scenario: [API] Deferred async setup and SSR-to-hydration transfer stay deterministic

- **WHEN** an async component using `use_state` is rendered via `AsyncPanel(title="A")[p["Body"]]` on the server and then hydrated in the browser
- **THEN** its setup SHALL run once per environment, and the transferred state identifiers SHALL match between SSR output and hydration

#### Scenario: [API] Subscripting an already set-up component is rejected

- **WHEN** a component instance has been mounted and the caller then evaluates `instance[p["Late"]]`
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Component invocation overloads shall preserve static props typing [REQ-COMP-037]

- **Boundary**: `api`

The public type signature of `ComponentGenerator` calls SHALL keep the positional `props: PropsType` overload statically checked, provide a zero-argument overload, and provide a keyword overload whose props are dynamically typed while `slots` and `key` remain typed. Adding the keyword overload SHALL NOT relax type checking of existing positional calls.

#### Scenario: [API] Positional TypedDict props keep their static checks

- **WHEN** a static type checker evaluates `Card({"title": "A"})` and `Card({"title": 1})` for a component declared with a `TypedDict` props type requiring `title: str`
- **THEN** the static type checker SHALL accept the first call and report a type error on the second

### Requirement: define_component shall accept a display keyword argument for the wrapper element [REQ-COMP-038]

- **Boundary**: `api`

`define_component` SHALL accept keyword-only `display` typed as `ComponentDisplay` (`contents`, `block`, `inline`, `inline-block`, `flex`, `inline-flex`, `grid`, `inline-grid`, `flow-root`), raising `WebComPyComponentException` for invalid values. A set value SHALL emit a zero-specificity `@layer app` `:where(.wc-<hash8>)` rule (without `webcompy-cid-*`) so author `cls` rules always win regardless of first-seen order.

#### Scenario: [API] Applying a display value

- **WHEN** a developer writes `@define_component("user-card", display="block")`
- **THEN** the wrapper SHALL receive a deterministic `@layer app` `:where(.wc-<hash8>)` rule setting `display: block;` identically in SSR and runtime output without `webcompy-cid-*`

#### Scenario: [API] Rejecting an invalid display value

- **WHEN** a developer writes `@define_component("user-card", display="bolck")`
- **THEN** `WebComPyComponentException` SHALL be raised listing the valid `ComponentDisplay` values

#### Scenario: [API] Author cls style overrides the kwarg

- **WHEN** a component sets `display="block"` and applies a `cls` rule with `display: flex` (even if the `cls` rule was emitted earlier on the page)
- **THEN** the author `cls` rule SHALL override the zero-specificity `display` kwarg rule and compute to `display: flex`
