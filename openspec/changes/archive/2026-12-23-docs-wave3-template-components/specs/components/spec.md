# Spec Delta

## ADDED Requirements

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

### Requirement: Scoped CSS shall prevent style leakage between components [REQ-COMP-004]

- **Boundary**: `api`

Assigning `scoped_style` SHALL scope every selector with `[webcompy-cid-{cid}]` and SHALL mark the component root with `webcompy-cid-{cid}`. Component IDs are derived by MD5 hashing the component name, so styles apply only inside that component.

#### Scenario: [API] Defining scoped styles

- **WHEN** a developer sets `scoped_style = {".btn": {"color": "red"}}`
- **THEN** the generated CSS SHALL be `.btn[webcompy-cid-{cid}] { color: red; }`
- **AND** the component's root element SHALL carry the `webcompy-cid-{cid}` attribute
- **AND** the `.btn` rule SHALL NOT apply to `.btn` elements in other components

#### Scenario: [API] Component ID derivation

- **WHEN** two components are defined with different component names
- **THEN** their IDs SHALL be the MD5 hex digests of their respective component names
- **AND** the two components SHALL carry different `webcompy-cid-{cid}` attributes

### Requirement: Scoped CSS shall support nested dictionary structures for media queries, at-rules, and pseudo-selectors [REQ-COMP-005]

- **Boundary**: `api`

`scoped_style` dictionaries SHALL support nested at-rule, pseudo, and combinator keys recursively: at-rule keys SHALL NOT receive cid scoping, selectors inside shall, pseudo keys SHALL attach without space, and combinator keys SHALL keep space separation.

#### Scenario: [API] Defining a media query within scoped style

- **WHEN** a developer sets `{".button": {"color": "blue", "@media (max-width: 768px)": {"color": "red"}}}`
- **THEN** the generated CSS SHALL be `.button[webcompy-cid-{cid}] { color: blue; }` followed by `@media (max-width: 768px) { .button[webcompy-cid-{cid}] { color: red; } }`

#### Scenario: [API] Defining a pseudo-class selector within scoped style

- **WHEN** a developer sets `{".button": {"color": "blue", ":hover": {"background": "yellow"}}}`
- **THEN** the generated CSS SHALL contain `.button[webcompy-cid-{cid}]:hover { background: yellow; }`

#### Scenario: [API] Defining deeply nested structures

- **WHEN** a developer nests `:hover` inside `@media` inside `.button`
- **THEN** the generated CSS SHALL wrap the nested rules in the `@media` block with cid-scoped selectors

#### Scenario: [API] Using at-rules as top-level keys

- **WHEN** a developer sets `{"@media (max-width: 768px)": {".button": {"color": "red"}}}`
- **THEN** the `@media` key SHALL NOT receive a cid attribute
- **AND** the `.button` selector inside SHALL receive `[webcompy-cid-{cid}]`

#### Scenario: [API] At-rule detection with leading whitespace

- **WHEN** a developer uses `" @media (max-width: 768px)"` as a key
- **THEN** the key SHALL be classified as an at-rule and SHALL NOT receive cid scoping

### Requirement: Nested scoped style shall maintain type safety with recursive type definition [REQ-COMP-006]

- **Boundary**: `api`

The `scoped_style` type SHALL recursively describe nested style dictionaries so a static type checker accepts valid nested and flat definitions and rejects non-string leaf values.

#### Scenario: [API] Type checking nested style definitions

- **WHEN** a developer defines nested styles with a number instead of a string for a CSS value
- **THEN** a type checker SHALL report a type error

#### Scenario: [API] Backward compatibility with flat style definitions

- **WHEN** a developer uses the flat structure `{".button": {"color": "blue"}}`
- **THEN** the code SHALL pass type checking and SHALL generate `.button[webcompy-cid-{cid}] { color: blue; }`

### Requirement: Nested scoped style shall support all CSS at-rules and pseudo-selectors [REQ-COMP-007]

- **Boundary**: `api`

Any string key in a nested style dictionary SHALL be accepted, including `@supports`, `@container`, pseudo-classes, pseudo-elements, and combinator selectors, with cid scoping applied to the resulting selectors.

#### Scenario: [API] Using @supports rule

- **WHEN** a developer sets `{".card": {"padding": "20px", "@supports (display: grid)": {"display": "grid"}}}`
- **THEN** the generated CSS SHALL contain `@supports (display: grid) { .card[webcompy-cid-{cid}] { display: grid; } }`

#### Scenario: [API] Using pseudo-elements

- **WHEN** a developer sets `{".tooltip": {"position": "relative", "::after": {"content": "attr(data-tip)"}}}`
- **THEN** the generated CSS SHALL contain `.tooltip[webcompy-cid-{cid}]::after { content: attr(data-tip); }`

#### Scenario: [API] Using combinator selectors in nested structure

- **WHEN** a developer sets `{".menu": {"color": "black", "> li": {"color": "blue"}}}`
- **THEN** the generated CSS SHALL contain `.menu[webcompy-cid-{cid}] > li { color: blue; }`

### Requirement: Scoped CSS SHALL be injected at browser runtime when SSR is absent [REQ-COMP-008]

- **Boundary**: `contract`

In a live client without server-rendered styles, the document head SHALL contain one `webcompy-scoped-styles` style holding `*[hidden]{display: none;}` and one `style[data-webcompy-cid]` per styled component, skipping identifiers already present. Components registered later SHALL be injected on the next render.

#### Scenario: [Contract] Runtime injection when SSR is absent

- **WHEN** an app runs in a live client with no existing `webcompy-scoped-styles` or `data-webcompy-cid` style elements
- **THEN** the head SHALL gain one `webcompy-scoped-styles` element and one `style[data-webcompy-cid]` per styled component

#### Scenario: [Contract] No duplicate when SSR has already injected styles

- **WHEN** a hydrated page already contains the framework style and per-component `data-webcompy-cid` elements
- **THEN** no duplicate `style` elements SHALL be created for those identifiers

#### Scenario: [Contract] Later-registered component styles injected on next render

- **WHEN** a styled component is registered after the initial render in a live client without SSR styles
- **THEN** its `style[data-webcompy-cid]` element SHALL appear in the head on the next render

### Requirement: AppDocumentRoot SHALL expose scoped_styles as a cid-to-CSS dict [REQ-COMP-009]

- **Boundary**: `contract`

`AppDocumentRoot.scoped_styles` SHALL return a `dict[str, str]` mapping each styled component's cid to its full scoped CSS text, built in sorted component-name order. Components with empty scoped CSS SHALL be excluded.

#### Scenario: [Contract] Accessing scoped_styles

- **WHEN** `scoped_styles` is accessed on the app document root
- **THEN** the result SHALL map each styled component's cid to its CSS string
- **AND** entries SHALL be built in sorted component-name order with empty styles excluded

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
- **THEN** each app's registry SHALL contain only its own components and scoped CSS collection SHALL be isolated per app

#### Scenario: [Contract] Import-time registration without DI scope

- **WHEN** a `@define_component` function is defined at module level before any app exists
- **THEN** registration information SHALL be retained locally and the component SHALL register into the first app whose scope becomes active
- **AND** it SHALL NOT also register into a second app's registry

### Requirement: Scoped CSS SHALL be wrapped in `@layer webcompy-scope` automatically [REQ-COMP-019]

- **Boundary**: `contract`

Every emitted component style element SHALL contain its rules wrapped once in `@layer webcompy-scope { ... }`, in both server-rendered and runtime-injected output, with no developer opt-in.

#### Scenario: [Contract] SSR output wraps scoped_style in @layer

- **WHEN** a component's `scoped_style = {".btn": {"color": "red"}}` is rendered during SSR
- **THEN** the `<style data-webcompy-cid="...">` element SHALL contain `@layer webcompy-scope { .btn[webcompy-cid-{cid}] { color: red; } }`

#### Scenario: [Contract] Runtime injection wraps scoped_style in @layer

- **WHEN** a component's `scoped_style` is injected at browser runtime with no SSR
- **THEN** the injected style element SHALL contain the same `@layer webcompy-scope { ... }` wrapper as SSR

#### Scenario: [Contract] Layer order places components before webcompy-scope

- **WHEN** the framework stylesheet declares its layer order
- **THEN** the `components` layer SHALL be declared before `webcompy-scope`

### Requirement: ComponentContext shall provide use_reactive_scoped_style [REQ-COMP-020]

- **Boundary**: `api`

`ComponentContext.use_reactive_scoped_style(style)` SHALL register a `ReactiveScopedStyle` created by `reactive_scoped_style` during setup for emission in the document head. Calling it without an active component setup SHALL raise `WebComPyException` mentioning `reactive_scoped_style`.

#### Scenario: [API] Calling use_reactive_scoped_style inside a component setup

- **WHEN** a developer calls `context.use_reactive_scoped_style(reactive_scoped_style(lambda: {".x": {"color": "red"}}))` inside setup
- **THEN** the style SHALL be registered with the component and emitted into the document head on the next render

#### Scenario: [API] Calling use_reactive_scoped_style outside a component

- **WHEN** a developer calls `use_reactive_scoped_style` outside an active component setup
- **THEN** `WebComPyException` SHALL be raised mentioning `reactive_scoped_style` and calling from inside a `@define_component` setup

### Requirement: ComponentGenerator shall track reactive styles [REQ-COMP-021]

- **Boundary**: `contract`

A new component generator SHALL start with no reactive styles registered. Each distinct reactive style registered during setup SHALL be retained once, in registration order, for scoped-style emission, and duplicate registration of the same style SHALL NOT add a second entry.

#### Scenario: [Contract] Generator starts with no reactive styles and retains registrations

- **WHEN** a generator is created and a style is registered via `use_reactive_scoped_style`, then the same style is registered again
- **THEN** the generator SHALL initially have zero registered reactive styles and SHALL afterwards retain exactly one entry for that style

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

### Requirement: Selector scoping shall be depth-aware [REQ-COMP-023]

- **Boundary**: `api`

Selector splitting for cid insertion SHALL split only at combinators at depth zero, never inside parentheses, attribute brackets, or quoted strings. Whitespace runs at depth zero SHALL act as descendant combinators.

#### Scenario: [API] Functional pseudo-class preserved

- **WHEN** a scoped style contains `.x:nth-child(2n+1)`
- **THEN** the generated CSS SHALL be `.x:nth-child(2n+1)[webcompy-cid-{cid}]` and the `+` inside SHALL NOT be treated as a combinator

#### Scenario: [API] Attribute selector value preserved

- **WHEN** a scoped style contains `[data-x="a>b"]` or `[title="Hello, World"]`
- **THEN** the attribute value SHALL be preserved verbatim and cid SHALL attach without splitting inside the brackets

#### Scenario: [API] Tilde combinator without spaces

- **WHEN** a scoped style contains `a~b`
- **THEN** the generated CSS SHALL scope both compounds as `a[webcompy-cid-{cid}]~b[webcompy-cid-{cid}]`

#### Scenario: [API] Newline descendant combinator

- **WHEN** a selector contains a newline between two compounds at depth zero
- **THEN** the newline SHALL be treated as a descendant combinator and both compounds SHALL be scoped

### Requirement: Scoped attribute selector shall be inserted before trailing pseudo-elements [REQ-COMP-024]

- **Boundary**: `api`

When a compound selector ends with a pseudo-element chain, the cid attribute SHALL be inserted before that chain, so `.x::before` SHALL become `.x[webcompy-cid-{cid}]::before`.

#### Scenario: [API] Pseudo-element selector

- **WHEN** a scoped style contains the flat selector `.x::before`
- **THEN** the generated CSS selector SHALL be `.x[webcompy-cid-{cid}]::before`

#### Scenario: [API] Pseudo-class then pseudo-element

- **WHEN** a scoped style contains `.x:hover::before`
- **THEN** the generated selector SHALL place the cid attribute before `::before`

### Requirement: Declaration-body at-rules shall be rendered unscoped [REQ-COMP-025]

- **Boundary**: `api`

`@font-face`, `@page`, `@property`, and `@counter-style` SHALL render without cid scoping and without error; keyframes detection SHALL be case-insensitive and SHALL recognize vendor-prefixed `@keyframes` names.

#### Scenario: [API] @font-face rendered unscoped

- **WHEN** a scoped style contains `{"@font-face": {"font-family": "'X'", "src": "url(x.woff2)"}}`
- **THEN** the generated CSS SHALL contain `@font-face { font-family: 'X'; src: url(x.woff2); }` with no cid attribute and no exception

#### Scenario: [API] Vendor-prefixed keyframes

- **WHEN** a scoped style contains `{"@-webkit-keyframes spin": {"0%": {"opacity": "0"}}}`
- **THEN** the inner `0%` key SHALL NOT receive a cid attribute and the generated CSS SHALL be valid

### Requirement: CSS nesting parent selector shall be rejected [REQ-COMP-026]

- **Boundary**: `api`

A selector containing a top-level CSS-nesting parent selector `&` SHALL raise `WebComPyException` stating that `&` nesting is not supported in scoped styles and suggesting the nested dictionary form.

#### Scenario: [API] Ampersand selector rejected

- **WHEN** a scoped style contains `.btn { &:hover { color: red; } }`
- **THEN** `WebComPyException` SHALL be raised naming the `&` selector and suggesting the nested dict form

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

### Requirement: define_component shall accept a display keyword argument for the wrapper element [REQ-COMP-029]

- **Boundary**: `api`

`define_component` SHALL accept keyword-only `display` typed as `ComponentDisplay` (`contents`, `block`, `inline`, `inline-block`, `flex`, `inline-flex`, `grid`, `inline-grid`, `flow-root`). An invalid value SHALL raise `WebComPyComponentException` listing valid values. A set value SHALL emit `{tag}[webcompy-cid-{cid}] { display: <value>; }` as the first scoped rule.

#### Scenario: [API] Applying a display value

- **WHEN** a developer writes `@define_component("user-card", display="block")`
- **THEN** the cid style output SHALL contain `user-card[webcompy-cid-{cid}] { display: block; }` before author scoped rules in both SSR and runtime output

#### Scenario: [API] Rejecting an invalid display value

- **WHEN** a developer writes `@define_component("user-card", display="bolck")`
- **THEN** `WebComPyComponentException` SHALL be raised listing the valid `ComponentDisplay` values

#### Scenario: [API] Author :host style overrides the kwarg

- **WHEN** a component sets `display="block"` and also `scoped_style = {":host": {"display": "flex"}}`
- **THEN** the author `:host` rule SHALL be emitted after the kwarg rule and SHALL compute to `display: flex`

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

### Requirement: Component scoped styles shall support the named host selector [REQ-COMP-033]

- **Boundary**: `api`

Scoped styles SHALL accept `:host` and `:host(<compound>)` as the component's custom-element wrapper, resolved to the wrapper tag with cid scoping in both static and reactive style paths.

#### Scenario: [API] Styling the custom-element wrapper

- **WHEN** a component declares scoped style `{":host": {"display": "block"}}`
- **THEN** the generated CSS SHALL target the wrapper tag and SHALL include the cid attribute

#### Scenario: [API] Styling a host state

- **WHEN** a component declares scoped style `{":host(.compact)": {"padding": "0"}}`
- **THEN** the generated CSS SHALL target the named element with `.compact` and SHALL remain cid-scoped

## REMOVED Requirements

### Requirement: Components shall be defined as reusable, self-contained units
**Reason**: Replaced by the refreshed `REQ-COMP-001` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-001` in ADDED Requirements above.

### Requirement: Components shall receive data via props
**Reason**: Replaced by the refreshed `REQ-COMP-002` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-002` in ADDED Requirements above.

### Requirement: Components shall support slots for content projection
**Reason**: Replaced by the refreshed `REQ-COMP-003` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-003` in ADDED Requirements above.

### Requirement: Scoped CSS shall prevent style leakage between components
**Reason**: Replaced by the refreshed `REQ-COMP-004` with a Boundary declaration, MD5 component ID derivation wording, and observable wording.
**Migration**: See `REQ-COMP-004` in ADDED Requirements above.

### Requirement: Scoped CSS shall support nested dictionary structures for media queries, at-rules, and pseudo-selectors
**Reason**: Replaced by the refreshed `REQ-COMP-005` with a Boundary declaration and a body under 400 characters.
**Migration**: See `REQ-COMP-005` in ADDED Requirements above.

### Requirement: Nested scoped style shall maintain type safety with recursive type definition
**Reason**: Replaced by the refreshed `REQ-COMP-006` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-006` in ADDED Requirements above.

### Requirement: Nested scoped style shall support all CSS at-rules and pseudo-selectors
**Reason**: Replaced by the refreshed `REQ-COMP-007` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-007` in ADDED Requirements above.

### Requirement: Scoped CSS SHALL be injected at browser runtime when SSR is absent
**Reason**: Replaced by the refreshed `REQ-COMP-008` with a Boundary declaration and observable head-injection wording without private symbols.
**Migration**: See `REQ-COMP-008` in ADDED Requirements above.

### Requirement: AppDocumentRoot SHALL expose scoped_styles as a cid-to-CSS dict
**Reason**: Replaced by the refreshed `REQ-COMP-009` with a Boundary declaration and the verified sorted component-name build order.
**Migration**: See `REQ-COMP-009` in ADDED Requirements above.

### Requirement: Components shall manage their lifecycle
**Reason**: Replaced by the refreshed `REQ-COMP-010` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-010` in ADDED Requirements above.

### Requirement: Component after-rendering lifecycle hook shall be deferred when triggered by reactive navigation
**Reason**: Replaced by the refreshed `REQ-COMP-011` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-011` in ADDED Requirements above.

### Requirement: Component setup shall integrate with DI scope
**Reason**: Replaced by the refreshed `REQ-COMP-012` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-012` in ADDED Requirements above.

### Requirement: Component destruction shall dispose DI scope
**Reason**: Replaced by the refreshed `REQ-COMP-013` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-013` in ADDED Requirements above.

### Requirement: Context shall provide a provide method
**Reason**: Replaced by the refreshed `REQ-COMP-014` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-014` in ADDED Requirements above.

### Requirement: Components shall manage document head properties
**Reason**: Replaced by the refreshed `REQ-COMP-015` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-015` in ADDED Requirements above.

### Requirement: Component._detach_from_node() shall dispose DI scope and EffectScope when node is adopted
**Reason**: Replaced by the refreshed `REQ-COMP-016` with a Boundary declaration and observable detachment wording without the private method name.
**Migration**: See `REQ-COMP-016` in ADDED Requirements above.

### Requirement: Async component setup failure shall run hooks registered inside the async body
**Reason**: Replaced by the refreshed `REQ-COMP-017` with a Boundary declaration and a body under 400 characters.
**Migration**: See `REQ-COMP-017` in ADDED Requirements above.

### Requirement: Component registration shall enforce unique names with per-app stores
**Reason**: Replaced by the refreshed `REQ-COMP-018` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-018` in ADDED Requirements above.

### Requirement: Scoped CSS SHALL be wrapped in `@layer webcompy-scope` automatically
**Reason**: Replaced by the refreshed `REQ-COMP-019` with a Boundary declaration and verified layer-order wording.
**Migration**: See `REQ-COMP-019` in ADDED Requirements above.

### Requirement: ComponentContext shall provide use_reactive_scoped_style
**Reason**: Replaced by the refreshed `REQ-COMP-020` with a Boundary declaration and observable wording without private symbols.
**Migration**: See `REQ-COMP-020` in ADDED Requirements above.

### Requirement: ComponentGenerator shall track reactive styles
**Reason**: Replaced by the refreshed `REQ-COMP-021` with a Boundary declaration and observable registration wording without the private list name.
**Migration**: See `REQ-COMP-021` in ADDED Requirements above.

### Requirement: Components shall restore Signal values via factory-skip during setup
**Reason**: Replaced by the refreshed `REQ-COMP-022` with a Boundary declaration and observable hydration wording without private symbols.
**Migration**: See `REQ-COMP-022` in ADDED Requirements above.

### Requirement: Selector scoping shall be depth-aware
**Reason**: Replaced by the refreshed `REQ-COMP-023` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-023` in ADDED Requirements above.

### Requirement: Scoped attribute selector shall be inserted before trailing pseudo-elements
**Reason**: Replaced by the refreshed `REQ-COMP-024` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-024` in ADDED Requirements above.

### Requirement: Declaration-body at-rules shall be rendered unscoped
**Reason**: Replaced by the refreshed `REQ-COMP-025` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-025` in ADDED Requirements above.

### Requirement: CSS nesting parent selector shall be rejected
**Reason**: Replaced by the refreshed `REQ-COMP-026` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-026` in ADDED Requirements above.

### Requirement: Components shall support an on_error_captured setup hook
**Reason**: Replaced by the refreshed `REQ-COMP-027` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-027` in ADDED Requirements above.

### Requirement: define_component shall support an optional custom-element-name argument with derivation
**Reason**: Replaced by the refreshed `REQ-COMP-028` with a Boundary declaration and a body under 400 characters.
**Migration**: See `REQ-COMP-028` in ADDED Requirements above.

### Requirement: define_component shall accept a display keyword argument for the wrapper element
**Reason**: Replaced by the refreshed `REQ-COMP-029` with a Boundary declaration and a body under 400 characters.
**Migration**: See `REQ-COMP-029` in ADDED Requirements above.

### Requirement: Component setup functions may return multiple renderable roots
**Reason**: Replaced by the refreshed `REQ-COMP-030` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-030` in ADDED Requirements above.

### Requirement: ComponentContext shall provide document-connection hooks for named components
**Reason**: Replaced by the refreshed `REQ-COMP-031` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-031` in ADDED Requirements above.

### Requirement: Document-connection hooks shall be available as standalone decorators
**Reason**: Replaced by the refreshed `REQ-COMP-032` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-032` in ADDED Requirements above.

### Requirement: Component scoped styles shall support the named host selector
**Reason**: Replaced by the refreshed `REQ-COMP-033` with a Boundary declaration and observable wording.
**Migration**: See `REQ-COMP-033` in ADDED Requirements above.
