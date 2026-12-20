# Delta Specification: custom-element-components

## REMOVED Requirements

### Requirement: RemoteCustomElementPort shall enforce registry conflict checks and shadow-tree connection hooks
**Reason**: `RemoteCustomElementPort` is deleted along with `ports/_remote/` and `runtime_mode="micropython-worker"` in Change 1.
**Migration**: Use `BrowserCustomElementPort` on the main thread.

## MODIFIED Requirements

### Requirement: Browser custom-element registration shall precede hydration
In live browser execution via `BrowserCustomElementPort` (retiring `RemoteCustomElementPort` and `micropython-worker` mode), WebComPy SHALL register all known named component generators before beginning child hydration, upgrading matching SSR elements in place and raising `WebComPyComponentException` on incompatible pre-existing definitions. Lazy components SHALL register before their first node is created or adopted. Server and SSG rendering SHALL skip browser registration entirely.

#### Scenario: Hydrating a server-rendered named component
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration
- **THEN** WebComPy SHALL define or reuse `my-card` before `_hydrate_node()` adopts the component node
- **AND** the existing `<my-card>` node SHALL be adopted rather than replaced

#### Scenario: Hydrating a server-rendered named component in main-thread and hybrid worker modes
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration on the main-thread runtime (hybrid `micropython-worker` mode having been retired)
- **THEN** WebComPy SHALL define or reuse `my-card` before `_hydrate_node()` adopts the existing node in place

#### Scenario: Registering a lazy named component
- **WHEN** a lazy component with a custom-element name resolves after the initial render
- **THEN** WebComPy SHALL register the custom element before creating or adopting its first DOM node
- **AND** subsequent renders SHALL use the registered element

#### Scenario: Rendering on the server
- **WHEN** a named component is rendered during SSR or SSG
- **THEN** no `customElements` or browser API SHALL be accessed
- **AND** the server output SHALL contain the custom-element tag and its serialized light-DOM children

### Requirement: Named components shall expose document-connection lifecycle hooks
Named components SHALL expose `on_mounted` and `on_unmounted` (`context.*` or standalone decorators) on the main-thread browser runtime (retiring `micropython-worker`), firing on document connect/disconnect distinctly from `on_after_rendering` and `on_before_destroy`. Binding to an already-connected hydrated node SHALL mount once; intra-document moves in one synchronous batch SHALL coalesce via microtask tracking without firing unmount/remount.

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
- **WHEN** a named component executes on the main-thread browser runtime (superseding retired `micropython-worker` mode) and connects to then disconnects from the document
- **THEN** `on_mounted` SHALL run once upon connection (including hydrated wrappers) and `on_unmounted` SHALL run once upon disconnection

#### Scenario: Moving a wrapper within the same document coalesces connection reactions
- **WHEN** keyed `repeat` reconciliation moves a named custom-element wrapper within the same document during a single patch batch
- **THEN** neither `on_unmounted` nor a second `on_mounted` callback SHALL run for that move
