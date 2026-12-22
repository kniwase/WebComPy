# Spec Delta

## ADDED Requirements

### Requirement: Named components shall be defined as valid Light DOM custom elements [REQ-CE-001]

- **Boundary**: `api`

`define_component` SHALL accept an optional custom-element name as its first positional-or-keyword argument and optional observed attribute names, and SHALL be usable only as a decorator factory. Explicit and derived names SHALL satisfy the browser custom-element naming rules. Observed names SHALL be lowercased, and duplicates SHALL be rejected.

#### Scenario: [API] Defining a named component

- **WHEN** a developer decorates a setup function with `@define_component("my-card")`
- **THEN** the returned generator SHALL retain `my-card` as its custom-element name
- **AND** a use of the generator SHALL render a `<my-card>` element in the browser and server environments

#### Scenario: [API] Defining a named component with a derived element name

- **WHEN** a developer decorates `def MyCard(context)` with `@define_component()`
- **THEN** the returned generator SHALL retain `my-card` as its custom-element name
- **AND** a use of the generator SHALL render a `<my-card>` element in the browser and server environments

#### Scenario: [API] Defining an observed-attribute component

- **WHEN** a developer decorates a setup function with `@define_component(observed_attributes=("theme-color",))`
- **THEN** the generator SHALL retain `theme-color` as an observed attribute
- **AND** the generator's custom-element name SHALL derive from the decorated function's name
- **AND** the browser registration SHALL observe that attribute

#### Scenario: [API] Rejecting an invalid custom-element name

- **WHEN** a developer supplies a name without a hyphen or otherwise invalid under the custom-element naming rules
- **THEN** definition SHALL raise `WebComPyComponentException`
- **AND** the component SHALL NOT be registered

### Requirement: Component wrappers shall be layout-transparent by default [REQ-CE-002]

- **Boundary**: `end-user`

The framework SHALL emit `[webcompy-component] { display: contents; }` once per document in an early cascade layer before `webcompy-scope`, in SSR and browser injection. A `display` keyword or `:host` style SHALL override it through cascade layering; the default element SHALL precede component scoped styles in `<head>`.

#### Scenario: [EndUser] Wrapper is transparent without author opt-in

- **WHEN** a component with no `display` keyword and no `:host` display rule renders in the browser or SSR
- **THEN** the document SHALL contain the `[webcompy-component] { display: contents; }` rule exactly once
- **AND** the wrapper SHALL generate no layout box, leaving parent layout to the template children

#### Scenario: [EndUser] Author overrides the default

- **WHEN** a component declares `display="block"` or a `:host` scoped style with a display value
- **THEN** the author-level rule SHALL win over the framework default through cascade layering
- **AND** the wrapper SHALL generate a box with the declared display type

#### Scenario: [EndUser] Runtime default precedes component styles without the framework stylesheet

- **WHEN** a page that does not link the framework UI stylesheet boots a WebComPy app in the browser and component style elements are injected into `<head>` during registration
- **THEN** the `webcompy-component-defaults` style element SHALL be placed before every `style[data-webcompy-cid]` and `style[data-webcompy-cid-rx]` element in `<head>`
- **AND** a component declared with `display="block"` SHALL compute to `display: block` on its wrapper despite the framework default

### Requirement: Named components shall expose exactly one parent-facing DOM node [REQ-CE-003]

- **Boundary**: `end-user`

A named component SHALL render exactly one custom-element wrapper node as its single parent-facing node. The setup result SHALL become the wrapper's light-DOM children after normalization of single nodes, sequences, text, signals, and `None`. The wrapper SHALL NOT inherit attributes, event handlers, or refs from a selected template root.

#### Scenario: [EndUser] Rendering a named component with one template root

- **WHEN** a named component returns `html.DIV({"class": "card"}, "content")`
- **THEN** the DOM SHALL contain `<my-card>` as the component node
- **AND** the `div.card` SHALL be a child of `<my-card>`
- **AND** the component SHALL report one parent-facing node

#### Scenario: [EndUser] Rendering a named component with multiple roots

- **WHEN** a named component returns `[html.HEADER({}, "Title"), html.MAIN({}, "Body"), html.FOOTER({}, "Footer")]`
- **THEN** the DOM SHALL contain one `<my-card>` element
- **AND** the three returned elements SHALL occur as ordered light-DOM children of `<my-card>`
- **AND** the parent container SHALL continue to treat the component as one child node

#### Scenario: [EndUser] Using a named component in keyed repetition

- **WHEN** a keyed `repeat` renders named components whose setup functions return multiple roots
- **THEN** each item SHALL own one custom-element wrapper
- **AND** inserting, removing, and reordering items SHALL NOT lose or overlap any wrapper or inner root

#### Scenario: [EndUser] Rendering an empty named component

- **WHEN** a named component returns an empty sequence
- **THEN** the DOM SHALL contain the custom-element wrapper
- **AND** the wrapper SHALL have no framework-created template children

### Requirement: Browser custom-element registration shall precede hydration [REQ-CE-004]

- **Boundary**: `contract`

Before child hydration, WebComPy SHALL register every known named component. When `globalThis.__webcompy_host__.defineCustomElement` is present, registration SHALL delegate to it once without a second registry definition, and incompatible definitions SHALL raise `WebComPyComponentException` synchronously. SSR and SSG SHALL NOT access browser registries.

#### Scenario: [Contract] Hydrating a server-rendered named component

- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration
- **THEN** WebComPy SHALL define or reuse `my-card` before hydration adopts the component node
- **AND** the existing `<my-card>` node SHALL be adopted rather than replaced

#### Scenario: [Contract] Hydrating a server-rendered named component in the direct Pyodide main-thread runtime

- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration in the direct Pyodide main-thread runtime with `globalThis.__webcompy_host__.defineCustomElement` present
- **THEN** WebComPy SHALL define or reuse `my-card` without `eval()` or `new Function()` and SHALL adopt the existing `<my-card>` node in place

#### Scenario: [Contract] Registering a lazy named component

- **WHEN** a lazy component with a custom-element name resolves after the initial render
- **THEN** WebComPy SHALL register the custom element before creating or adopting its first DOM node
- **AND** subsequent renders SHALL use the registered element

#### Scenario: [Contract] Rendering on the server

- **WHEN** a named component is rendered during SSR or SSG
- **THEN** no `customElements` registry or browser API SHALL be accessed
- **AND** the server output SHALL contain the custom-element tag and its serialized light-DOM children

#### Scenario: [Contract] Registering a custom element component via host bridge without double registration

- **WHEN** registration runs with `globalThis.__webcompy_host__.defineCustomElement` available
- **THEN** registration SHALL delegate once to `defineCustomElement(name, observedAttrs, definitionKey)`, SHALL NOT define the element a second time, and SHALL dispatch lifecycle codes `1`, `2`, and `3` to the bound component

### Requirement: Custom-element registry conflicts shall be explicit [REQ-CE-005]

- **Boundary**: `contract`

Registration SHALL consult the document custom-element registry. An existing definition with matching name and observed-attribute metadata SHALL be reused. A definition from another library or with incompatible metadata SHALL raise `WebComPyComponentException` and SHALL NOT be replaced.

#### Scenario: [Contract] Reusing a compatible definition

- **WHEN** two WebComPy application instances request the same custom-element name with the same registered metadata
- **THEN** the second registration SHALL reuse the existing browser definition
- **AND** each component node SHALL retain its own lifecycle and attribute binding

#### Scenario: [Contract] Rejecting an incompatible definition

- **WHEN** a custom-element name is already defined with different observed attributes or by another library
- **THEN** registration SHALL raise `WebComPyComponentException`
- **AND** the existing browser definition SHALL remain unchanged

### Requirement: Named components shall expose document-connection lifecycle hooks [REQ-CE-006]

- **Boundary**: `api`

Named components SHALL expose `on_mounted` and `on_unmounted` via context or standalone decorators, distinct from after-rendering and before-destroy hooks. Each SHALL fire once per connection or disconnection, and binding an already-connected node SHALL mount once. An intra-document move in one synchronous batch SHALL NOT fire unmount or remount.

#### Scenario: [API] Mounting a named component into the document

- **WHEN** a named component registers `context.on_mounted(callback)` and its wrapper becomes document-connected
- **THEN** `callback` SHALL run once for that connection
- **AND** the callback SHALL NOT require the component to use `on_after_rendering`

#### Scenario: [API] Unmounting a named component from the document

- **WHEN** a named component's wrapper is removed from the document
- **THEN** its registered `on_unmounted` callback SHALL run
- **AND** its existing `on_before_destroy` behavior SHALL remain independent

#### Scenario: [API] Hydrating an already-connected wrapper

- **WHEN** hydration adopts a named component wrapper that is already connected to the document
- **THEN** the component's `on_mounted` callback SHALL run once for the newly bound component instance
- **AND** the existing DOM node SHALL remain in place

#### Scenario: [API] Moving a wrapper within the same document

- **WHEN** reconciliation temporarily disconnects and reconnects a named wrapper before the scheduled connection check runs
- **THEN** neither `on_unmounted` nor a second `on_mounted` callback SHALL run for that move

#### Scenario: [API] Registering document-connection hooks via standalone decorators

- **WHEN** a named component applies `@on_mounted` and `@on_unmounted` inside its setup function
- **THEN** both callbacks SHALL be registered for that component instance
- **AND** they SHALL fire at the same document-connection points as the `ComponentContext` methods

#### Scenario: [API] Moving a wrapper within the same document coalesces connection reactions

- **WHEN** keyed `repeat` reconciliation moves a named custom-element wrapper within the same document during a single patch batch
- **THEN** neither `on_unmounted` nor a second `on_mounted` callback SHALL run for that move

### Requirement: Observed custom-element attributes shall update props in one direction [REQ-CE-007]

- **Boundary**: `api`

For observed attributes, `context.props` SHALL be a reactive mapping keyed by snake-case attribute names, preserving caller-supplied values. Added, changed, or removed attributes SHALL update the matching key to its string value, `""` for a valueless attribute, or `None` on removal. Props SHALL NOT be written back to attributes.

#### Scenario: [API] Reading an initial observed attribute

- **WHEN** an adopted or newly bound `<my-card theme-color="dark">` has `theme-color` declared as observed
- **THEN** `context.props["theme_color"]` SHALL become `"dark"`
- **AND** a template that reads the prop reactively SHALL render the current value

#### Scenario: [API] Reacting to an attribute change

- **WHEN** external JavaScript changes `my_card.setAttribute("theme-color", "light")`
- **THEN** `context.props["theme_color"]` SHALL update to `"light"`
- **AND** dependent WebComPy DOM content SHALL update without recreating the wrapper

#### Scenario: [API] Reacting to attribute removal

- **WHEN** external JavaScript removes an observed `theme-color` attribute
- **THEN** `context.props["theme_color"]` SHALL update to `None`
- **AND** dependent content SHALL receive the removal through the normal reactive update path

#### Scenario: [API] Preserving attribute value types

- **WHEN** external JavaScript sets an observed attribute to `"42"` or creates it without a value
- **THEN** the prop SHALL be `"42"` or `""` respectively
- **AND** WebComPy SHALL NOT infer numeric or boolean types

#### Scenario: [API] Avoiding prop-to-attribute reflection

- **WHEN** application code changes an observed prop value
- **THEN** WebComPy SHALL update dependent component content
- **AND** it SHALL NOT call `setAttribute` or `removeAttribute` for that prop

### Requirement: Custom-element bindings shall release browser resources [REQ-CE-008]

- **Boundary**: `contract`

Destroying a component binding SHALL release its per-node lifecycle and attribute callbacks. Queued connection work SHALL be cancelled or SHALL NOT invoke the destroyed component. The wrapper node SHALL NOT be removed solely because its binding was destroyed or replaced by adoption of the same node.

#### Scenario: [Contract] Destroying a named component binding

- **WHEN** a named component is removed and its callback resources are disposed
- **THEN** later external attribute changes SHALL NOT invoke the destroyed component
- **AND** no callback for that binding SHALL remain registered

#### Scenario: [Contract] Adopting a wrapper during branch patching

- **WHEN** an old component binding is detached because a new component adopts the same DOM node
- **THEN** the old binding's reactive and callback resources SHALL be released
- **AND** the custom-element DOM node SHALL NOT be removed solely because of the adoption

## REMOVED Requirements

### Requirement: Named components shall be defined as valid Light DOM custom elements
**Reason**: Refreshed with a REQ-CE identifier, a single `api` Boundary, and scenario prefixes; implementation-specific wording was removed.
**Migration**: Replaced by REQ-CE-001 in the ADDED Requirements of this delta.

### Requirement: Component wrappers shall be layout-transparent by default
**Reason**: Refreshed with a REQ-CE identifier, a single `end-user` Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-CE-002 in the ADDED Requirements of this delta.

### Requirement: Named components shall expose exactly one parent-facing DOM node
**Reason**: Refreshed with a REQ-CE identifier, a single `end-user` Boundary, and scenario prefixes; private node-count wording was removed.
**Migration**: Replaced by REQ-CE-003 in the ADDED Requirements of this delta.

### Requirement: Browser custom-element registration shall precede hydration
**Reason**: Refreshed with a REQ-CE identifier, a single `contract` Boundary, and scenario prefixes; source paths, private symbols, and obsolete runtime wording were removed.
**Migration**: Replaced by REQ-CE-004 in the ADDED Requirements of this delta.

### Requirement: Custom-element registry conflicts shall be explicit
**Reason**: Refreshed with a REQ-CE identifier, a single `contract` Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-CE-005 in the ADDED Requirements of this delta.

### Requirement: Named components shall expose document-connection lifecycle hooks
**Reason**: Refreshed with a REQ-CE identifier, a single `api` Boundary, and scenario prefixes; connection scheduling is stated as an observable scheduled check.
**Migration**: Replaced by REQ-CE-006 in the ADDED Requirements of this delta.

### Requirement: Observed custom-element attributes shall update props in one direction
**Reason**: Refreshed with a REQ-CE identifier, a single `api` Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-CE-007 in the ADDED Requirements of this delta.

### Requirement: Custom-element bindings shall release browser resources
**Reason**: Refreshed with a REQ-CE identifier, a single `contract` Boundary, and scenario prefixes; internal proxy wording was removed.
**Migration**: Replaced by REQ-CE-008 in the ADDED Requirements of this delta.
