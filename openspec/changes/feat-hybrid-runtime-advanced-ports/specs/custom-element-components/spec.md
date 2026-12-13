# Spec Delta

## MODIFIED Requirements

### Requirement: Browser custom-element registration shall precede hydration

In any live browser runtime mode (`pyscript` via `BrowserCustomElementPort` and `micropython-worker` via `RemoteCustomElementPort`), WebComPy SHALL register all currently known named component generators before beginning child hydration. Registration SHALL upgrade already-parsed matching SSR elements before those nodes are adopted (in `micropython-worker` mode, emitting `["ce_def", name, observed_attrs]` ahead of hydration adoption patches and constructing Light DOM `HTMLElement` subclasses through WebComPy's registration gate without `eval()` or `new Function()`). Incompatible pre-existing definitions reported in `boot_app["defined_custom_elements"]` or on `window.customElements` SHALL raise `WebComPyComponentException` (surfaced to `console.error` on `worker_error`). Components resolved after startup SHALL be registered before their first node is created or adopted. Server and SSG rendering SHALL skip browser registration entirely.

#### Scenario: Hydrating a server-rendered named component
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration
- **THEN** WebComPy SHALL define or reuse `my-card` before `_hydrate_node()` adopts the component node
- **AND** the existing `<my-card>` node SHALL be adopted rather than replaced

#### Scenario: Hydrating a server-rendered named component in main-thread and hybrid worker modes
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration in either `pyscript` or `micropython-worker` mode without `eval()` or `new Function()` inside WebComPy's registration factory
- **THEN** WebComPy SHALL define or reuse `my-card` before `_hydrate_node()` adopts the component node
- **AND** the existing `<my-card>` node SHALL be adopted in place rather than replaced

#### Scenario: Registering a lazy named component
- **WHEN** a lazy component with a custom-element name resolves after the initial render
- **THEN** WebComPy SHALL register the custom element before creating or adopting its first DOM node
- **AND** subsequent renders SHALL use the registered element

#### Scenario: Rendering on the server
- **WHEN** a named component is rendered during SSR or SSG
- **THEN** no `customElements` or browser API SHALL be accessed
- **AND** the server output SHALL contain the custom-element tag and its serialized light-DOM children

### Requirement: Named components shall expose document-connection lifecycle hooks

Named components SHALL allow setup functions to register `on_mounted` and `on_unmounted` callbacks (via `context.on_mounted` / `context.on_unmounted` or standalone `@on_mounted` / `@on_unmounted` decorators) across both `pyscript` and `micropython-worker` runtime modes. `on_mounted` SHALL run when the bound custom-element node is connected to a document, and `on_unmounted` SHALL run when it becomes disconnected from a document. The hooks SHALL be distinct from `on_after_rendering` and `on_before_destroy`. A bind to an already-connected hydrated node SHALL count as a mount for that component instance, and intra-document moves within a single synchronous reconciliation batch SHALL be coalesced via microtask connection tracking so neither `on_unmounted` nor a duplicate `on_mounted` fires.

#### Scenario: Mounting a named component into the document
- **WHEN** a named component registers `context.on_mounted(callback)` and its wrapper becomes document-connected
- **THEN** `callback` SHALL run once for that connection
- **AND** the callback SHALL not require the component to use `on_after_rendering`

#### Scenario: Unmounting a named component from the document
- **WHEN** a named component's wrapper is removed from the document
- **THEN** its registered `on_unmounted` callback SHALL run
- **AND** its existing `on_before_destroy` behavior SHALL remain independent

#### Scenario: Hydrating an already-connected wrapper
- **WHEN** hydration adopts a named component wrapper that is already connected to the document
- **THEN** the component's `on_mounted` callback SHALL run once for the newly bound component instance
- **AND** the existing DOM node SHALL remain in place

#### Scenario: Moving a wrapper within the same document
- **WHEN** reconciliation temporarily disconnects and reconnects a named wrapper before lifecycle reactions are coalesced
- **THEN** neither `on_unmounted` nor a second `on_mounted` callback SHALL run for that move

#### Scenario: Registering document-connection hooks via standalone decorators
- **WHEN** a named component applies `@on_mounted` and `@on_unmounted` inside its setup function
- **THEN** both callbacks SHALL be registered for that component instance
- **AND** they SHALL fire at the same document-connection points as the `ComponentContext` methods

#### Scenario: Mounting and unmounting a named component in hybrid worker mode
- **WHEN** a named component in `micropython-worker` mode registers `on_mounted` and `on_unmounted` callbacks and its wrapper connects to and later disconnects from the document
- **THEN** `on_mounted` SHALL run once upon connection (including when hydrating an already-connected SSR wrapper) and `on_unmounted` SHALL run once upon disconnection

#### Scenario: Moving a wrapper within the same document coalesces connection reactions
- **WHEN** keyed `repeat` reconciliation moves a named custom-element wrapper within the same document during a single patch batch in `pyscript` or `micropython-worker` mode
- **THEN** neither `on_unmounted` nor a second `on_mounted` callback SHALL run for that move
