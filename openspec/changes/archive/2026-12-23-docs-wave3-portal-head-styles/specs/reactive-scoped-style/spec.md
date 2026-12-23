# Spec Delta

## ADDED Requirements

### Requirement: A function shall produce a reactive scoped style from a callable [REQ-SCOPEDCSS-001]

- **Boundary**: `api`

`reactive_scoped_style(func)` SHALL wrap a zero-argument callable returning a selector-to-declarations dict in a reactive style. Signal reads inside `func` SHALL be tracked, so each tracked signal change re-evaluates the callable.

#### Scenario: [API] Declaring a reactive style with a constant dict

- **WHEN** a component registers `reactive_scoped_style(lambda: {".my-class": {"color": "blue"}})`
- **THEN** a `style[data-webcompy-cid-rx="{cid}-0"]` element SHALL be emitted with `color: blue`

#### Scenario: [API] Declaring a reactive style that reads a signal

- **WHEN** the registered callable reads a signal initially holding `"blue"`
- **THEN** the initial reactive style element SHALL contain `color: blue`
- **AND** after the signal is set to `"red"`, the element text SHALL contain `color: red` with no component re-render

### Requirement: Reactive styles shall be registered via ComponentContext [REQ-SCOPEDCSS-002]

- **Boundary**: `api`

A reactive style SHALL be registered by calling `context.use_reactive_scoped_style(style)` inside component setup. Registration outside component setup, or with a value not created by `reactive_scoped_style`, SHALL raise `WebComPyException`.

#### Scenario: [API] Registering inside a component

- **WHEN** a developer calls `context.use_reactive_scoped_style(style)` inside component setup
- **THEN** the style SHALL be associated with that component and emitted into the document head on the next render

#### Scenario: [API] Registering outside a component

- **WHEN** `use_reactive_scoped_style` is called outside component setup, or with a value not created by `reactive_scoped_style`
- **THEN** the framework SHALL raise `WebComPyException` identifying the misuse

### Requirement: Multiple reactive styles per component shall be allowed [REQ-SCOPEDCSS-003]

- **Boundary**: `api`

One component SHALL accept any number of registered reactive styles. Each SHALL emit its own `style[data-webcompy-cid-rx]` element keyed by component id and registration index, and updating one SHALL NOT change the others.

#### Scenario: [API] Registering three reactive styles

- **WHEN** a developer registers three reactive styles in one component
- **THEN** three reactive style elements SHALL be emitted with index values `0`, `1`, `2`
- **AND** updating any one style SHALL NOT modify the other two elements

### Requirement: Reactive styles shall coexist with the static scoped_style API [REQ-SCOPEDCSS-004]

- **Boundary**: `api`

A component MAY combine one static `scoped_style` dict with reactive styles. The static style SHALL use a `data-webcompy-cid` element and each reactive style a `data-webcompy-cid-rx` element, and reactive updates SHALL NOT modify the static element.

#### Scenario: [API] Component with both static and reactive styles

- **WHEN** a component defines a static `scoped_style` and registers one reactive style
- **THEN** the head SHALL contain one `style[data-webcompy-cid]` element and one `style[data-webcompy-cid-rx]` element
- **AND** a reactive update SHALL leave the static element text unchanged

### Requirement: Reactive styles shall update the DOM on signal change [REQ-SCOPEDCSS-005]

- **Boundary**: `end-user`

When a signal read by a reactive style callable changes, the framework SHALL re-evaluate the callable, re-render the scoped CSS, and set the matching reactive `style` element's `textContent` to the new CSS in the same synchronous update.

#### Scenario: [EndUser] Signal change updates the style element

- **WHEN** a signal read inside a reactive style callable is set to a new value
- **THEN** the matching reactive style element's `textContent` SHALL equal the new scoped CSS immediately after the set returns

### Requirement: Reactive style subscriptions shall be disposed with the component [REQ-SCOPEDCSS-006]

- **Boundary**: `end-user`

Reactive style subscriptions SHALL be disposed when the owning component is destroyed. After destruction, signal changes SHALL NOT write to removed style elements and SHALL NOT leave subscriptions active.

#### Scenario: [EndUser] Component is destroyed

- **WHEN** a component with a reactive style is removed from the tree
- **THEN** its reactive subscriptions SHALL be disposed
- **AND** a later signal change SHALL NOT modify any style element for that component

### Requirement: Reactive styles shall be renderable during SSR [REQ-SCOPEDCSS-007]

- **Boundary**: `end-user`

During server rendering, each registered reactive style SHALL be evaluated once and emitted as a `style[data-webcompy-cid-rx]` element reflecting signal values at generation time, including styles registered during asynchronous setup after settling.

#### Scenario: [EndUser] SSG renders initial reactive style

- **WHEN** a component with a reactive style is included in a statically generated page
- **THEN** the generated HTML SHALL contain a `style[data-webcompy-cid-rx]` element holding the style value at generation time

#### Scenario: [EndUser] Reactive style registered during async setup

- **WHEN** a component with asynchronous setup registers a reactive scoped style and its page is prerendered
- **THEN** the generated HTML SHALL contain the corresponding reactive style element after the asynchronous work settles

### Requirement: Reactive style functions shall be synchronous [REQ-SCOPEDCSS-008]

- **Boundary**: `api`

`reactive_scoped_style` SHALL accept only synchronous callables. Passing a coroutine function SHALL raise `TypeError` at creation time.

#### Scenario: [API] Passing an async function

- **WHEN** a developer passes a coroutine function to `reactive_scoped_style`
- **THEN** the framework SHALL raise `TypeError` stating the function must be synchronous

### Requirement: Reactive scoping shall be identical to static scoping [REQ-SCOPEDCSS-009]

- **Boundary**: `api`

Reactive and static scoped styles SHALL use one shared selector-scoping transformation. Identical style dicts SHALL produce identical scoped selectors in both paths, without splitting selector parts inside parentheses, brackets, or quoted strings.

#### Scenario: [API] Same input, same output

- **WHEN** the same selectors, including `a~b`, a leading `> .child`, and `:nth-child(2n+1)`, pass through static `scoped_style` and `reactive_scoped_style`
- **THEN** both paths SHALL produce identical scoped selectors

#### Scenario: [API] Leading combinator at top level

- **WHEN** a top-level selector starts with a combinator such as `> .child`
- **THEN** both paths SHALL emit a valid scoped selector such as `*[webcompy-cid-{id}]> .child[webcompy-cid-{id}]`

#### Scenario: [API] Host and descendant rules keep cid scoping on both paths

- **WHEN** a named component's static style contains `:host` and `.button` rules
- **THEN** the host rule SHALL target the named wrapper with the component id attribute
- **AND** the `.button` rule SHALL keep its cid-scoped descendant selector

### Requirement: Reactive scoped styles shall support `:host` for named components [REQ-SCOPEDCSS-010]

- **Boundary**: `api`

A reactive `:host` or `:host(<compound>)` rule in a named component SHALL emit the component's custom-element selector with the component id attribute inserted, using the same transformation as static scoped styles.

#### Scenario: [API] Rendering a reactive host rule

- **WHEN** a named component registers a reactive style containing `:host`
- **THEN** the emitted reactive style element SHALL target the named custom-element wrapper and include the component cid attribute

#### Scenario: [API] Updating a reactive host rule

- **WHEN** a signal read by a reactive `:host(.active)` style changes
- **THEN** the existing reactive style element's text SHALL update with the same selector the static path produces

#### Scenario: [API] Reactive host style during SSR

- **WHEN** server rendering evaluates a named component's reactive `:host` style
- **THEN** the generated reactive style element SHALL contain the named-element selector without requiring browser element registration

### Requirement: Reactive scoped style shall reject unsupported `:host` forms [REQ-SCOPEDCSS-011]

- **Boundary**: `api`

Unsupported `:host` forms — including `:host-context(...)`, empty or combinator-bearing `:host(...)` arguments, `:host` followed directly by a class or id, and non-leading `:host` — SHALL raise `WebComPyException` and SHALL NOT emit a selector.

#### Scenario: [API] Registering an unsupported host form

- **WHEN** a component registers a reactive scoped style containing `:host-context(.dark)` or `:host.foo`
- **THEN** registration or first CSS evaluation SHALL raise `WebComPyException`
- **AND** no reactive style element SHALL be created for that rule

### Requirement: Static scoped CSS shall be injected per component, idempotently, on every live render [REQ-SCOPEDCSS-012]

- **Boundary**: `end-user`

Each component with static scoped CSS SHALL emit its own `style[data-webcompy-cid]` element. Injection SHALL be idempotent on every live render pass, so lazily resolved components gain their element without duplicates. The `*[hidden]` utility rule SHALL stay in its dedicated element.

#### Scenario: [EndUser] Separate element per component, none without scoped CSS

- **WHEN** a page renders several components with scoped CSS and one without
- **THEN** each styled component SHALL have its own `style[data-webcompy-cid="{cid}"]` element
- **AND** the unstyled component SHALL have no such element

#### Scenario: [EndUser] Injection is idempotent across hydration and repeated passes

- **WHEN** the live client hydrates a server-rendered page already containing the component's style element, and further render passes run
- **THEN** exactly one element per component SHALL exist in the head

#### Scenario: [EndUser] Lazily resolved component gains its element on the next pass

- **WHEN** a lazily loaded component with scoped CSS is first resolved during live navigation
- **THEN** the next render pass SHALL inject its `style[data-webcompy-cid]` element
- **AND** the dedicated `style#webcompy-scoped-styles` element SHALL hold only the `*[hidden]` rule

### Requirement: Prerendered generation shall pre-resolve lazy routes and register every generator in every render context [REQ-SCOPEDCSS-013]

- **Boundary**: `contract`

Static generation SHALL pre-resolve every lazy route, including layout-only parents, before per-route generation. Every component generator SHALL be registered in each same-app render context's store, subject to per-store deduplication, regardless of import timing.

#### Scenario: [Contract] Layout-only component styles appear on every generated page

- **WHEN** static generation runs over lazy routes whose shared layout imports a styled component that is not itself a route component
- **THEN** every generated page SHALL contain that component's `style[data-webcompy-cid]` element

#### Scenario: [Contract] Component first imported under an earlier context serves later requests

- **WHEN** a component module was first imported while an earlier render context was active and a later context for the same app renders its page
- **THEN** the later context's store SHALL contain the generator and its emitted scoped styles SHALL include that component's CSS

### Requirement: The app shall expose scoped styles as a cid-to-CSS dict verifiable in server responses [REQ-SCOPEDCSS-014]

- **Boundary**: `api`

The app SHALL expose `scoped_styles` as a component-id-to-CSS dict sorted by component id, excluding components without scoped CSS. Server responses SHALL contain the per-component `style[data-webcompy-cid]` elements, verifiable through the test ASGI app.

#### Scenario: [API] Accessing scoped_styles

- **WHEN** server rendering reads the app's `scoped_styles` mapping
- **THEN** keys SHALL be component ids in sorted order mapping to scoped CSS strings
- **AND** components without scoped CSS SHALL be absent

#### Scenario: [API] SSR output verifiable through the test ASGI app

- **WHEN** a test GETs a page with scoped CSS through the test ASGI app
- **THEN** the response body SHALL contain `data-webcompy-cid="` and the `*[hidden]` utility rule

## REMOVED Requirements

### Requirement: A function shall produce a reactive scoped style from a callable
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-001` with Boundary separation and verified terminology.
**Migration**: See the refreshed ADDED requirement in this delta; cascade layer order remains governed by `css-architecture-invariants`.

### Requirement: Reactive styles shall be registered via ComponentContext
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-002` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Multiple reactive styles per component shall be allowed
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-003` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive styles shall coexist with the static scoped_style API
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-004` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive styles shall update the DOM on signal change
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-005` with Boundary separation and implementation-detail scrubbing.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive style subscriptions shall be disposed with the component
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-006` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive styles shall be renderable during SSR
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-007`; prerender collection timing is absorbed into `REQ-SCOPEDCSS-013`.
**Migration**: See the refreshed ADDED requirement and `REQ-SCOPEDCSS-013` in this delta.

### Requirement: Reactive style functions shall be synchronous
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-008` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive scoping shall be identical to static scoping
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-009`; absorbed static `:host` injection and cid-isolation contracts from the retired capability.
**Migration**: See the refreshed ADDED requirement in this delta; layer wrapping remains governed by `css-architecture-invariants`.

### Requirement: Reactive scoped styles shall support `:host` for named components
**Reason**: Refreshed in place as `REQ-SCOPEDCSS-010` with Boundary separation.
**Migration**: See the refreshed ADDED requirement in this delta.

### Requirement: Reactive scoped style shall reject `:host` without a named component
**Reason**: Premise superseded: every component carries an explicit or derived custom-element name, so rejection now covers unsupported `:host` forms as `REQ-SCOPEDCSS-011`.
**Migration**: See `REQ-SCOPEDCSS-011` in this delta.
