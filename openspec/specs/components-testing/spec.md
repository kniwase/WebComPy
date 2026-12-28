# components-testing Specification

## Purpose

Verification specification for `components`: each requirement traces exactly one `REQ-COMP-*` requirement to deterministic, environment-independent pass criteria. Tier-1 cases run in CPython with constructed components, fake ports, and server rendering, without a browser or network. `TEST-COMP-008`, `TEST-COMP-031`, and `TEST-COMP-032` are tier-2 because live-client head injection and native custom-element connection callbacks require a real browser.

## Requirements

### Requirement: function-style component definition verification [TEST-COMP-001]

- **Traces**: `REQ-COMP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `@define_component("my-widget")` context surface, wrapper element rendering, standalone `@on_after_rendering` vs context method parity
- **Pass-Criteria**: SHALL hold: a `@define_component("my-widget")` setup receives a context exposing props, slots, lifecycle registration, and head helpers, and a use renders one `my-widget` wrapper containing the returned tree.

#### Scenario: Traced requirement 001 holds

- **WHEN** a `my-widget` component is defined, rendered, and registers an after-rendering hook via standalone decorator and via context in two instances
- **THEN** every stated pass criterion SHALL hold with exact wrapper tag, tree contents, and hook call counts
- **AND** A standalone `@on_after_rendering` fires equivalently to `context.on_after_rendering`.

### Requirement: props delivery verification [TEST-COMP-002]

- **Traces**: `REQ-COMP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; plain `context.props` value delivery, reactive signal prop template rendering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `UserProfile(user_data)` delivers `user_data` as `context.props` by value equality, and a reactive prop value renders its current value in the template.

#### Scenario: Traced requirement 002 holds

- **WHEN** a parent renders a child with a plain value and with a reactive value as props
- **THEN** every stated pass criterion SHALL hold with exact received values and rendered text

### Requirement: slot projection verification [TEST-COMP-003]

- **Traces**: `REQ-COMP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; parent-provided named `"header"` slot projection, absent slot fallback callable rendering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `slots("header")` returns the parent-provided header content when present and the fallback callable result when absent, with exact rendered output in both cases.

#### Scenario: Traced requirement 003 holds

- **WHEN** the same component is rendered with and without a `"header"` slot from the parent
- **THEN** every stated pass criterion SHALL hold with exact rendered header content in each case

### Requirement: lifecycle hook registration verification [TEST-COMP-010]

- **Traces**: `REQ-COMP-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `on_before_rendering`/`on_after_rendering`/`on_before_destroy` context vs decorator parity, single destroy firing on repeated removal
- **Pass-Criteria**: SHALL hold exactly: context and standalone `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` hooks each fire once at their respective points, and destroy hooks fire exactly once on removal with no refiring on a second removal attempt.

#### Scenario: Traced requirement 010 holds

- **WHEN** a component registers all three hooks via context and via decorators in two instances and is then removed
- **THEN** every stated pass criterion SHALL hold with exact hook call counts and ordering

### Requirement: deferred after-rendering verification [TEST-COMP-011]

- **Traces**: `REQ-COMP-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; deferred post-propagation `on_after_rendering`, async task launch on route switch, direct-URL load hook timing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an `on_after_rendering` hook triggered by navigation or reactive update runs after propagation completes with the new subtree already in the tree, an async operation started there completes, and direct-URL load fires the same post-render point.

#### Scenario: Traced requirement 011 holds

- **WHEN** navigation replaces a page with one starting an async operation in `on_after_rendering`, and the same page is loaded directly
- **THEN** every stated pass criterion SHALL hold with exact hook timing relative to mount and exact completion values

### Requirement: DI scope integration in setup verification [TEST-COMP-012]

- **Traces**: `REQ-COMP-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `provide()` descendant visibility, `inject()` ancestor resolution, prior scope restoration on normal exit and exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `provide()` during setup makes the value resolvable by descendants via `inject()`, `inject()` during setup receives an ancestor-provided value by identity, and the prior active scope is restored after setup completes or raises.

#### Scenario: Traced requirement 012 holds

- **WHEN** a component provides and injects during setup, completes, and in a second instance raises
- **THEN** every stated pass criterion SHALL hold with exact resolved values and restored-scope identity

### Requirement: DI scope disposal on destruction verification [TEST-COMP-013]

- **Traces**: `REQ-COMP-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; single child-and-descendant disposal for `provide()` component, zero disposals for non-providing component
- **Pass-Criteria**: The traced behavior SHALL hold exactly: destroying a component that called `provide()` disposes its child scope and descendant scopes exactly once, and destroying a component that never provided disposes zero scopes.

#### Scenario: Traced requirement 013 holds

- **WHEN** a providing component tree and a non-providing component are destroyed
- **THEN** every stated pass criterion SHALL hold with exact disposal counts per scope

### Requirement: context provide verification [TEST-COMP-014]

- **Traces**: `REQ-COMP-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `context.provide` descendant object identity, parity with module-level `provide` in sibling setup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `context.provide(ThemeKey, theme)` makes descendants resolve the identical `theme` object, with the same result as module-level `provide(ThemeKey, theme)` in a sibling setup.

#### Scenario: Traced requirement 014 holds

- **WHEN** two setups provide the same key via the context method and via the module function
- **THEN** every stated pass criterion SHALL hold with exact object identity in both cases

### Requirement: document head properties verification [TEST-COMP-015]

- **Traces**: `REQ-COMP-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `set_title`/`set_meta` app-scoped store update, last-rendered title precedence, destroy cleanup, multi-app isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `set_title("My Page")` sets that app's title, the most recently rendered title wins among instances, destroying the setting component removes its title and meta entries, and a second app's title and meta remain unchanged.

#### Scenario: Traced requirement 015 holds

- **WHEN** components in two apps set titles and meta, the later title is set, and the setting component is destroyed
- **THEN** every stated pass criterion SHALL hold with exact title values and zero retained entries for the destroyed instance

### Requirement: adopted-node detachment cleanup verification [TEST-COMP-016]

- **Traces**: `REQ-COMP-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; old-component effect/DI/head disposal on root adoption, adopted DOM node preservation with attributes intact
- **Pass-Criteria**: SHALL hold exactly: when patching adopts the old root node into a new component, the old component's destroy cleanup runs once disposing its effect scope and child DI scope and clearing its head entries, and the adopted node remains in the document with its attributes intact.

#### Scenario: Traced requirement 016 holds

- **WHEN** a subtree is patched so a new component adopts the old component's root node
- **THEN** every stated pass criterion SHALL hold with exact disposal counts, zero head entries, and node presence

### Requirement: failed async setup hook verification [TEST-COMP-017]

- **Traces**: `REQ-COMP-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; failed async setup single cleanup and non-retry removal, successful async setup framework-before-user cleanup ordering
- **Pass-Criteria**: SHALL hold exactly: an async setup registering a `use_window_event` cleanup then raising runs that cleanup exactly once on destruction, the component is removed without re-running setup, and on success framework cleanup precedes the async-body user destroy hook.

#### Scenario: Traced requirement 017 holds

- **WHEN** one async setup registers a cleanup then raises, and another async setup succeeds and is destroyed
- **THEN** every stated pass criterion SHALL hold with exact cleanup counts and ordering

### Requirement: per-app registration verification [TEST-COMP-018]

- **Traces**: `REQ-COMP-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; duplicate component name error, duplicate custom-element tag error, two-app disjoint registries, single-app deferred import registration
- **Pass-Criteria**: SHALL hold: duplicate component name and duplicate custom-element name within one app each raise `WebComPyComponentException`, two apps hold disjoint registries.

#### Scenario: Traced requirement 018 holds

- **WHEN** duplicates are defined in one app, two apps hold different sets, and an import-time component is activated in a first then a second app
- **THEN** every stated pass criterion SHALL hold with exact exception types, registry key sets, and first-app-only membership
- **AND** An import-time component deferred without a scope registers only into the first activated app.

### Requirement: hydration factory-skip verification [TEST-COMP-022]

- **Traces**: `REQ-COMP-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; payload-present factory-skip restoration, payload-absent factory execution and registration, direct signal transfer exclusion
- **Pass-Criteria**: SHALL hold: with a transferred payload value the composable factory call count is zero and the restored value is readable before first render, without a payload value the factory runs once and registers for transfer.

#### Scenario: Traced requirement 022 holds

- **WHEN** components hydrate with and without payload values and a third creates a direct signal
- **THEN** every stated pass criterion SHALL hold with exact factory call counts, restored values, and transfer membership
- **AND** A directly created signal is absent from transfer and restoration.

### Requirement: error-captured hook verification [TEST-COMP-027]

- **Traces**: `REQ-COMP-027`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; descendant exception capture, `False` return stopping boundary engagement, outside-setup `LookupError`, post-destroy non-invocation
- **Pass-Criteria**: SHALL hold exactly: a setup-registered `on_error_captured` hook receives the descendant exception, returning `False` prevents boundary engagement, registration outside setup raises `LookupError`, and after destroy the hook is invoked zero further times.

#### Scenario: Traced requirement 027 holds

- **WHEN** a descendant raises before and after the capturing component is destroyed, and registration is attempted outside setup
- **THEN** every stated pass criterion SHALL hold with exact invocation counts and exception types

### Requirement: custom-element name derivation verification [TEST-COMP-028]

- **Traces**: `REQ-COMP-028`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; derived multi-word/acronym names, hyphenless/reserved rejection, decoupled explicit positional/keyword tags, invalid explicit tag rejection, bare/re-decoration errors
- **Pass-Criteria**: SHALL hold: `UserCard` derives `user-card`, `HTTPRequest` derives `http-request`, `App` and `FontFace` raise `WebComPyComponentException`, and explicit `user-card` succeeds decoupled from `Card` by position and keyword.

#### Scenario: Traced requirement 028 holds

- **WHEN** definitions are attempted for derived, acronym, hyphenless, reserved, explicit, keyword, invalid, bare, and repeated decoration cases
- **THEN** every stated pass criterion SHALL hold with exact retained tag names and exact exception types per case
- **AND** Invalid explicit tags raise and do not register, bare use fails toward the called factory, and re-decoration raises.

### Requirement: multiple roots verification [TEST-COMP-030]

- **Traces**: `REQ-COMP-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; multi-element list ordered children with one parent node, markdown fragment children inside wrapper
- **Pass-Criteria**: The traced behavior SHALL hold exactly: returning a header, main, and footer list renders all three in order as wrapper children with the parent counting one child node, and returning a markdown fragment renders its children inside the wrapper with zero root type errors.

#### Scenario: Traced requirement 030 holds

- **WHEN** components return a three-element list and a markdown fragment result
- **THEN** every stated pass criterion SHALL hold with exact child tags, order, and parent child count of one

### Requirement: document-connection context hooks verification [TEST-COMP-031]

- **Traces**: `REQ-COMP-031`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; sync/async `context.on_mounted`/`on_unmounted` single firing on connect/disconnect, existing lifecycle hook trigger/order preservation
- **Pass-Criteria**: SHALL hold exactly: in a real browser, `context.on_mounted` and `context.on_unmounted` callbacks fire once each at custom-element connection and disconnection, sync and async forms both fire, and existing lifecycle hooks retain their triggers and ordering.

#### Scenario: Traced requirement 031 holds

- **WHEN** a named component with context connection hooks and existing lifecycle hooks is connected to and disconnected from the document in a real browser
- **THEN** every stated pass criterion SHALL hold with exact callback counts and ordering

### Requirement: document-connection decorator verification [TEST-COMP-032]

- **Traces**: `REQ-COMP-032`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; inside-setup `@on_mounted`/`@on_unmounted` single firing matching context methods, outside-setup `LookupError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a real browser, standalone `@on_mounted` and `@on_unmounted` inside setup fire once each at connection and disconnection equivalently to context methods, and applying either outside setup raises `LookupError`.

#### Scenario: Traced requirement 032 holds

- **WHEN** a named component registers connection hooks via decorators in a real browser and the decorators are applied outside setup
- **THEN** every stated pass criterion SHALL hold with exact callback counts and exact exception type

### Requirement: Zero-argument and keyword-argument component invocation verification [TEST-COMP-034]

- **Traces**: `REQ-COMP-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: zero-arg, legacy positional, keyword dict, reserved `slots=`/`key=` keywords, positional props containing `key`/`slots`, mixed positional+keyword
- **Pass-Criteria**: Calls SHALL deliver exact `context.props` (`None`, unchanged positional, keyword dict without `slots`/`key`), and mixed calls SHALL raise `TypeError`.

#### Scenario: Traced requirement 034 holds
- **WHEN** components are invoked as `Comp()`, `Comp(props_dict)`, `Comp(k=v)`, `Comp(k=v, slots={...}, key="x")`, `Comp({"key": 1, "slots": 2})`, and `Comp(props_dict, k=v)`
- **THEN** valid calls SHALL deliver exact `context.props` values preserving `Signal` values, and the mixed call SHALL raise `TypeError`

### Requirement: Component subscript slot projection verification [TEST-COMP-035]

- **Traces**: `REQ-COMP-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `Comp(...)[...]`, `Comp[...]`, default children with eager `slot("name")[...]` and lazy `slot("name", fn)`, conflicts (duplicate named slots, default children + `slot(fn)`, `slots={...}` + `[...]`)
- **Pass-Criteria**: Subscript projection SHALL return a new not-yet-set-up component populating `"default"` and named slots, and any conflicting slot definition SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 035 holds
- **WHEN** components are subscripted with default, named, lazy, and conflicting slot entries
- **THEN** valid projections SHALL render all slots in their target regions and conflicting definitions SHALL raise `WebComPyComponentException`

### Requirement: Deferred single component setup verification [TEST-COMP-036]

- **Traces**: `REQ-COMP-036`
- **Tier**: `tier-2`
- **Boundary-Classes**: unsubscripted call, call then subscript, generator subscript, root mount, async setup, call-site `provide`/`inject`, SSR then hydration, subscript after mount
- **Pass-Criteria**: Setup counts SHALL be `1` per materialized and `0` per superseded component, injection SHALL use the call-site scope, and transfer identifiers SHALL match across SSR and hydration.

#### Scenario: Traced requirement 036 holds
- **WHEN** `Comp(k=v)`, `Comp(k=v)[...]`, `Comp[...]`, and a root component with instrumented setup counters are adopted, mounted, and hydrated, including an async component using `use_state`
- **THEN** setup counts, injected values, and transfer identifiers SHALL match the expected values exactly, and subscripting a mounted component SHALL raise `WebComPyComponentException`

### Requirement: Component invocation typing overload verification [TEST-COMP-037]

- **Traces**: `REQ-COMP-037`
- **Tier**: `tier-1`
- **Boundary-Classes**: positional `TypedDict` and dataclass props valid and invalid, zero-argument call, keyword props call, typed `slots=` and `key=` arguments with wrong types
- **Pass-Criteria**: `ty` SHALL report zero diagnostics on valid fixtures and SHALL report errors on invalid positional props and on wrongly typed `slots=` or `key=` arguments.

#### Scenario: Traced requirement 037 holds

- **WHEN** `ty` runs against positive and negative component invocation fixtures
- **THEN** positive fixtures SHALL pass with zero errors and every negative fixture SHALL trigger a type error

### Requirement: display keyword verification [TEST-COMP-038]

- **Traces**: `REQ-COMP-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `display="block"` `@layer app` class SSR/runtime parity without `webcompy-cid-*`, invalid `display` error listing valid values, author `cls` override
- **Pass-Criteria**: SHALL hold: `display="block"` emits a deterministic `@layer app` rule setting `display: block;` identically in SSR and runtime output with zero `webcompy-cid-*` attributes.

#### Scenario: Traced requirement 038 holds

- **WHEN** components are defined with a valid display, an invalid display, and a valid display plus author `cls` style
- **THEN** every stated pass criterion SHALL hold with exact CSS text, exception content, and computed display value
- **AND** `display="bolck"` raises `WebComPyComponentException` listing all valid values, and an author `cls` flex rule computes to `display: flex`.
