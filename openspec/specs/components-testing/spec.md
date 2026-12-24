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

### Requirement: scoped CSS isolation and ID derivation verification [TEST-COMP-004]

- **Traces**: `REQ-COMP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; cid-scoped CSS selector generation, root `webcompy-cid-{cid}` attribute, MD5 name digest uniqueness across components
- **Pass-Criteria**: SHALL hold exactly: `scoped_style = {".btn": {"color": "red"}}` generates `.btn[webcompy-cid-{cid}] { color: red; }`, the root carries `webcompy-cid-{cid}`, the cid equals the MD5 hex digest of the component name, and two differently named components carry different cids.

#### Scenario: Traced requirement 004 holds

- **WHEN** two differently named components each set the same `.btn` scoped rule and are rendered
- **THEN** every stated pass criterion SHALL hold with exact CSS text, exact cid attributes, and distinct MD5-derived cids

### Requirement: nested scoped style structure verification [TEST-COMP-005]

- **Traces**: `REQ-COMP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; nested `@media`, `:hover` pseudo-class, combinator space preservation, deep nesting, top-level and leading-whitespace at-rules
- **Pass-Criteria**: The traced behavior SHALL hold exactly: nested `@media` wraps cid-scoped selectors with no cid on the at-rule key, `:hover` attaches without space, combinator keys keep space separation, deep nesting composes, and a leading-space at-rule key is classified as an at-rule.

#### Scenario: Traced requirement 005 holds

- **WHEN** scoped styles with nested media, pseudo, combinator, deep, top-level at-rule, and leading-space at-rule keys are assigned and rendered
- **THEN** every stated pass criterion SHALL hold with exact generated CSS text for each case

### Requirement: nested scoped style type safety verification [TEST-COMP-006]

- **Traces**: `REQ-COMP-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; flat style backward compatibility, valid recursive nested dict, numeric leaf value type-check rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a static type checker accepts the flat `{".button": {"color": "blue"}}` definition and valid nested definitions with zero errors, and reports an error for a numeric CSS leaf value.

#### Scenario: Traced requirement 006 holds

- **WHEN** flat, valid nested, and numeric-leaf scoped style definitions are type-checked
- **THEN** every stated pass criterion SHALL hold with exact error counts of zero, zero, and at least one respectively

### Requirement: at-rule and pseudo-selector breadth verification [TEST-COMP-007]

- **Traces**: `REQ-COMP-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `@supports` at-rule scoping, `::after` pseudo-element scoping, `> li` child combinator scoping
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `@supports` wraps a cid-scoped selector, `::after` generates `.tooltip[webcompy-cid-{cid}]::after`, and a `> li` nested key generates `.menu[webcompy-cid-{cid}] > li`.

#### Scenario: Traced requirement 007 holds

- **WHEN** scoped styles using `@supports`, `::after`, and a child combinator key are assigned
- **THEN** every stated pass criterion SHALL hold with exact generated CSS text

### Requirement: runtime scoped style injection verification [TEST-COMP-008]

- **Traces**: `REQ-COMP-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; live client initial head injection, SSR pre-existing style deduplication, deferred component style injection on next render
- **Pass-Criteria**: SHALL hold: in a live client without SSR styles, the head gains exactly one `webcompy-scoped-styles` element containing `*[hidden]{display: none;}` and one `style[data-webcompy-cid]` per styled component; pre-existing SSR elements are not duplicated.

#### Scenario: Traced requirement 008 holds

- **WHEN** an app renders in a real browser first without SSR styles, then hydrating SSR styles, then with a newly registered styled component
- **THEN** every stated pass criterion SHALL hold with exact head element counts and identifiers
- **AND** A later-registered styled component is injected on the next render.

### Requirement: scoped_styles mapping verification [TEST-COMP-009]

- **Traces**: `REQ-COMP-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; cid-to-CSS dict mapping, sorted component-name ordering, empty-style component exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `scoped_styles` returns a `dict[str, str]` mapping each styled component cid to its full CSS, built in sorted component-name order, and components with empty scoped CSS are excluded with an entry count equal to the styled-component count.

#### Scenario: Traced requirement 009 holds

- **WHEN** the app document root exposes `scoped_styles` for styled and unstyled registered components
- **THEN** every stated pass criterion SHALL hold with exact key set, values, order, and exclusion count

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

### Requirement: layer wrapping verification [TEST-COMP-019]

- **Traces**: `REQ-COMP-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; SSR `@layer webcompy-scope` wrapping, browser runtime injection parity, `components` before `webcompy-scope` layer order
- **Pass-Criteria**: SHALL hold exactly: SSR and runtime-injected `style[data-webcompy-cid]` elements each contain the rules wrapped once in `@layer webcompy-scope { ... }` with identical CSS text, and the framework layer order declares `components` before `webcompy-scope`.

#### Scenario: Traced requirement 019 holds

- **WHEN** the same scoped style is rendered via SSR and injected at runtime and the layer order is read
- **THEN** every stated pass criterion SHALL hold with exact CSS text equality and exact layer ordering

### Requirement: reactive scoped style registration verification [TEST-COMP-020]

- **Traces**: `REQ-COMP-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; inside-setup `use_reactive_scoped_style` registration and head emission, outside-setup `WebComPyException` naming `reactive_scoped_style`
- **Pass-Criteria**: SHALL hold exactly: `context.use_reactive_scoped_style(reactive_scoped_style(...))` inside setup registers the style for head emission on the next render, and calling it outside setup raises `WebComPyException` mentioning `reactive_scoped_style`.

#### Scenario: Traced requirement 020 holds

- **WHEN** a reactive scoped style is registered inside setup and the method is called outside any setup
- **THEN** every stated pass criterion SHALL hold with exact emitted CSS presence and exact exception type and message content

### Requirement: reactive style tracking verification [TEST-COMP-021]

- **Traces**: `REQ-COMP-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; initial zero reactive styles, deduplicated repeated registration, ordered retention of distinct styles
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a new generator retains zero reactive styles, registering one style retains exactly one entry, registering the same style again still retains exactly one entry, and a second distinct style brings the retained count to two in registration order.

#### Scenario: Traced requirement 021 holds

- **WHEN** a generator is created and one style is registered twice followed by a distinct style
- **THEN** every stated pass criterion SHALL hold with exact retained counts of zero, one, one, and two

### Requirement: hydration factory-skip verification [TEST-COMP-022]

- **Traces**: `REQ-COMP-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; payload-present factory-skip restoration, payload-absent factory execution and registration, direct signal transfer exclusion
- **Pass-Criteria**: SHALL hold: with a transferred payload value the composable factory call count is zero and the restored value is readable before first render, without a payload value the factory runs once and registers for transfer.

#### Scenario: Traced requirement 022 holds

- **WHEN** components hydrate with and without payload values and a third creates a direct signal
- **THEN** every stated pass criterion SHALL hold with exact factory call counts, restored values, and transfer membership
- **AND** A directly created signal is absent from transfer and restoration.

### Requirement: depth-aware selector scoping verification [TEST-COMP-023]

- **Traces**: `REQ-COMP-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; functional pseudo-class parentheses, quoted attribute values with `>`/`,`, spaceless `~` combinator, newline descendant combinator
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `.x:nth-child(2n+1)` scopes to `.x:nth-child(2n+1)[webcompy-cid-{cid}]`, attribute values containing `>` and `,` are preserved verbatim, `a~b` scopes both compounds, and a newline descendant scopes both compounds.

#### Scenario: Traced requirement 023 holds

- **WHEN** scoped styles with functional pseudo-classes, quoted attribute values, spaceless tilde, and newline combinators are assigned
- **THEN** every stated pass criterion SHALL hold with exact generated selector text

### Requirement: pseudo-element cid insertion verification [TEST-COMP-024]

- **Traces**: `REQ-COMP-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; simple `.x::before` cid insertion, chained `.x:hover::before` cid placement before pseudo-element
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `.x::before` generates `.x[webcompy-cid-{cid}]::before`, and `.x:hover::before` places the cid attribute before `::before` with no cid after the pseudo-element.

#### Scenario: Traced requirement 024 holds

- **WHEN** scoped styles with `.x::before` and `.x:hover::before` are assigned
- **THEN** every stated pass criterion SHALL hold with exact generated selector text

### Requirement: declaration-body at-rule verification [TEST-COMP-025]

- **Traces**: `REQ-COMP-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unscoped `@font-face`/`@page`/`@property`/`@counter-style`, vendor-prefixed `@-webkit-keyframes` unscoped stops
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `@font-face` renders `@font-face { font-family: 'X'; src: url(x.woff2); }` with zero cid attributes and no exception, and `@-webkit-keyframes spin` leaves the inner `0%` key unscoped with valid CSS.

#### Scenario: Traced requirement 025 holds

- **WHEN** scoped styles with `@font-face` and vendor-prefixed keyframes are assigned
- **THEN** every stated pass criterion SHALL hold with exact CSS text and zero exceptions

### Requirement: nesting parent rejection verification [TEST-COMP-026]

- **Traces**: `REQ-COMP-026`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; top-level `&` nesting selector `WebComPyException`, error message naming `&` and nested-dict guidance, zero emitted CSS
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a scoped style containing `.btn { &:hover { color: red; } }` raises `WebComPyException` whose message names the `&` selector and suggests the nested dict form, and no CSS is emitted for that style.

#### Scenario: Traced requirement 026 holds

- **WHEN** a scoped style with a top-level `&` selector is assigned
- **THEN** every stated pass criterion SHALL hold with exact exception type and message content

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

### Requirement: display keyword verification [TEST-COMP-029]

- **Traces**: `REQ-COMP-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `display="block"` first-rule SSR/runtime parity, invalid `display` error listing valid values, author `:host` override
- **Pass-Criteria**: SHALL hold: `display="block"` emits `user-card[webcompy-cid-{cid}] { display: block; }` as the first scoped rule identically in SSR and runtime output.

#### Scenario: Traced requirement 029 holds

- **WHEN** components are defined with a valid display, an invalid display, and a valid display plus author `:host` style
- **THEN** every stated pass criterion SHALL hold with exact CSS text, exception content, and computed display value
- **AND** `display="bolck"` raises `WebComPyComponentException` listing all valid values, and an author `:host` flex rule emitted later computes to `display: flex`.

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

### Requirement: host selector verification [TEST-COMP-033]

- **Traces**: `REQ-COMP-033`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `:host` wrapper selector, `:host(.compact)` compound selector, static vs reactive scoped-style path parity
- **Pass-Criteria**: SHALL hold exactly: `{":host": {"display": "block"}}` generates a cid-scoped rule targeting the wrapper tag, and `{":host(.compact)": {"padding": "0"}}` generates a cid-scoped rule targeting the named element with the `.compact` class, identically via static and reactive paths.

#### Scenario: Traced requirement 033 holds

- **WHEN** scoped styles with `:host` and `:host(.compact)` are assigned via static and reactive registration
- **THEN** every stated pass criterion SHALL hold with exact generated selector text in both paths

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
- **Pass-Criteria**: `pyright` SHALL report zero diagnostics on valid fixtures and SHALL report errors on invalid positional props and on wrongly typed `slots=` or `key=` arguments.

#### Scenario: Traced requirement 037 holds
- **WHEN** `pyright` runs against positive and negative component invocation fixtures
- **THEN** positive fixtures SHALL pass with zero errors and every negative fixture SHALL trigger a type error
