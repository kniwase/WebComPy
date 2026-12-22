# Spec Delta

## ADDED Requirements

### Requirement: The application entry point shall connect a root component to the DOM [REQ-APP-001]

- **Boundary**: `api`

`WebComPyApp` SHALL accept keyword `root_component`, optional `router`, and optional `config`. It SHALL expose `router` as the configured `Router` or `None`, initialize plugins listed in `config.plugins` at construction, and run each plugin app-ready hook before the first render in `run()`, never during SSG.

#### Scenario: [API] Starting an app without a router

- **WHEN** a developer creates `WebComPyApp(root_component=MyApp)` and calls `app.run()`
- **THEN** `MyApp` SHALL be rendered inside `<div id="webcompy-app">`
- **AND** no routing SHALL be active

#### Scenario: [API] Starting an app with a router

- **WHEN** a developer creates `WebComPyApp(root_component=MyApp, router=my_router)` and calls `app.run()`
- **THEN** the router SHALL be connected to `RouterView` and `RouterLink`
- **AND** URL-based navigation SHALL work

#### Scenario: [API] Plugin initialization and deferred head calls

- **WHEN** `config.plugins` lists a plugin and head helpers are called before any render context exists
- **THEN** the plugin SHALL be initialized at construction
- **AND** the head calls SHALL be applied when a render context is created
- **AND** forwarded properties `routes`, `router_mode`, `set_path`, `set_title`, `set_meta`, `append_link`, `append_script`, `set_head`, and `update_head` SHALL delegate to the active context

#### Scenario: [API] App-ready hooks do not run during SSG

- **WHEN** SSG renders the app
- **THEN** plugin app-ready hooks SHALL NOT be called

### Requirement: The application shall hydrate pre-rendered content [REQ-APP-002]

- **Boundary**: `contract`

When the browser finds existing DOM content inside the mount element, the application SHALL reuse those nodes rather than recreating them, so server-rendered content is adopted in place.

#### Scenario: [Contract] Hydrating a server-rendered page

- **WHEN** the browser loads a pre-rendered page and `app.run()` is called
- **THEN** the application SHALL adopt existing DOM nodes within the mount element
- **AND** reactive bindings SHALL be attached to those nodes
- **AND** no duplicate content SHALL appear

### Requirement: The loading indicator shall be removed on first render [REQ-APP-003]

- **Boundary**: `contract`

On first render, the `#webcompy-loading` element SHALL be removed following the configured fade sequence, the mount element `aria-busy` attribute SHALL be cleared, and dormant content SHALL end with a wake-up transition. Removal SHALL use `data-wc-*` attributes on the loading element, with framework defaults when they are absent.

#### Scenario: [Contract] Initial page load with app.run()

- **WHEN** a user opens a WebComPy app, the Direct Pyodide runtime initializes, and `app.run()` renders
- **THEN** the loading element SHALL fade out and be removed
- **AND** `aria-busy` SHALL be cleared from the mount element

#### Scenario: [Contract] Removal honors loading element attributes

- **WHEN** the generated `#webcompy-loading` element carries a custom fade duration attribute
- **THEN** the removal sequence SHALL use that duration instead of the framework default

#### Scenario: [Contract] Library usage without generated HTML

- **WHEN** `app.run()` completes in a page that has no `#webcompy-loading` element
- **THEN** no error SHALL occur and the application SHALL render

### Requirement: Browser-side DI scope and app context shall persist after initial render [REQ-APP-004]

- **Boundary**: `contract`

In the browser, DI scope and app context SHALL remain active after the initial render so JavaScript-initiated callbacks can inject values and reach the app. On the server, the same bindings SHALL be reset after rendering.

#### Scenario: [Contract] Signal callback resolves DI after initial render

- **WHEN** a user activates a `RouterLink` in the browser after `app.run()` has completed
- **THEN** the navigation callback SHALL resolve DI values for the new page
- **AND** the new page component SHALL be created with those values

#### Scenario: [Contract] Fallback resolution for JavaScript callbacks

- **WHEN** a JavaScript-initiated callback fires with no active context binding
- **THEN** `inject()` and `provide()` SHALL resolve through the most recently created app fallback scope

### Requirement: The application shall manage the document head reactively [REQ-APP-005]

- **Boundary**: `api`

When components set the document title or meta tags, the changes SHALL be reflected in the document head. When a component is destroyed, its head entries SHALL be removed and the most recently set title SHALL take effect. Head props SHALL be obtained by DI injection, isolated per app.

#### Scenario: [API] A page component sets the title

- **WHEN** a component sets the title to `"My Page"` and the user navigates to a different page
- **THEN** the document title SHALL first become `"My Page"`
- **AND** after navigation the previous title SHALL be removed and the new page title SHALL take effect

### Requirement: The application shall support scoped CSS injection [REQ-APP-006]

- **Boundary**: `api`

Scoped CSS from registered components SHALL be injected as per-component `<style data-webcompy-cid="...">` elements, collected in a per-app component store. The framework utility rule `*[hidden]{display:none}` SHALL live in a separate `<style id="webcompy-scoped-styles">` element.

#### Scenario: [API] Rendering multiple components with scoped styles

- **WHEN** components `A` and `B` each define scoped CSS
- **THEN** each component CSS SHALL appear in its own `<style data-webcompy-cid="...">` element
- **AND** the `*[hidden]{display:none}` rule SHALL appear in `<style id="webcompy-scoped-styles">`
- **AND** each style SHALL affect only elements within its own component

#### Scenario: [API] Lazy component resolved after initial render

- **WHEN** a lazy-loaded component with scoped CSS is resolved during SPA navigation
- **THEN** its `<style data-webcompy-cid="...">` element SHALL be injected into `<head>` on the next render cycle
- **AND** no duplicate style elements SHALL be created

### Requirement: Multiple WebComPy applications shall coexist without interference [REQ-APP-007]

- **Boundary**: `api`

Each `WebComPyApp` SHALL own its DI scope, router, head-props store, component store, and deferred rendering state. Per-app state SHALL NOT use module-level singletons as the primary mechanism; a browser fallback SHALL hold only the most recently created app scope, while server rendering SHALL isolate apps by context binding.

#### Scenario: [API] Two apps on the same page

- **WHEN** two `WebComPyApp` instances with different root components both call `app.run()`
- **THEN** each app SHALL render into its own mount element with its own router, component store, head-props store, and DI scope
- **AND** components in one app SHALL NOT see DI values from the other
- **AND** setting the title in one app SHALL NOT affect the other
- **AND** a browser callback without a context binding MAY resolve values from the most recently created app scope

#### Scenario: [API] Two apps in the same server process

- **WHEN** two `WebComPyApp` instances are used with `create_asgi_app()` or `generate_static_site()`
- **THEN** each app SHALL produce independent output with its own configuration, routes, and DI scope

### Requirement: Static site generation shall produce complete HTML pages [REQ-APP-008]

- **Boundary**: `contract`

The CLI SHALL render each route to a complete HTML page including Direct Pyodide bootstrap code, package configuration, and the loading screen. SSG SHALL enter the app DI scope for the entire HTML generation so `inject()` succeeds.

#### Scenario: [Contract] Generating a static site

- **WHEN** the generate command is run
- **THEN** each route SHALL produce an `index.html` with pre-rendered content
- **AND** the HTML SHALL include Direct Pyodide bootstrap and package configuration
- **AND** a loading screen SHALL be shown until the runtime finishes initialization
- **AND** the bootstrap code SHALL call `app.run()`

### Requirement: WebComPyApp shall provide append_style [REQ-APP-009]

- **Boundary**: `api`

`WebComPyApp.append_style(content)` SHALL accept a CSS string, a `Computed[str]`, or a `PrePaintStyle` descriptor. It SHALL delegate to the active render context when one exists and SHALL defer the call until a render context is created when none exists.

#### Scenario: [API] Calling append_style with the active context

- **WHEN** `app.append_style(content)` is called while a render context is active
- **THEN** the framework SHALL delegate to the render context `append_style`

#### Scenario: [API] Calling append_style without an active context

- **WHEN** `app.append_style(content)` is called before `create_render_context()`
- **THEN** the call SHALL be applied when `create_render_context()` runs

### Requirement: WebComPyApp.run shall use the configured selector when no selector argument is given [REQ-APP-010]

- **Boundary**: `api`

`run(selector=None)` SHALL mount at the explicit `selector` when given, otherwise at `config.selector` (default `"#webcompy-app"`). Calling `run()` outside a browser main thread SHALL raise `WebComPyException` and SHALL NOT render.

#### Scenario: [API] Running with the default selector

- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the app SHALL mount at the `#webcompy-app` element

#### Scenario: [API] Running with a custom configured selector

- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the app SHALL mount at the `#my-widget` element

#### Scenario: [API] Explicit selector argument overrides config

- **WHEN** a developer calls `app.run("#other")` with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the app SHALL mount at the `#other` element

#### Scenario: [API] Running outside a browser raises

- **WHEN** `app.run()` is called outside a browser main thread
- **THEN** `WebComPyException` SHALL be raised and nothing SHALL be rendered

### Requirement: WebComPyApp constructor shall accept profile and hydrate only via configuration [REQ-APP-011]

- **Boundary**: `api`

`WebComPyApp` SHALL accept only keyword `root_component`, `router`, and `config`; it SHALL NOT accept `profile` or `hydrate` keywords. Those settings SHALL come only from `WebComPyAppConfig`, and `app.config` SHALL return the effective config, a default instance when omitted.

#### Scenario: [API] Profile enabled via config

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(profile=True))`
- **THEN** profiling SHALL be enabled and `app.profile_data` SHALL NOT be `None`

#### Scenario: [API] Hydrate disabled via config

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(hydrate=False))`
- **THEN** `app.config.hydrate` SHALL be `False`

#### Scenario: [API] Profile keyword on the constructor raises

- **WHEN** a developer creates `WebComPyApp(root_component=Root, profile=True)`
- **THEN** a `TypeError` SHALL be raised

#### Scenario: [API] Positional root component raises

- **WHEN** a developer creates `WebComPyApp(Root)` positionally
- **THEN** a `TypeError` SHALL be raised

### Requirement: SSR/SSG generated HTML shall use the configured selector for the mount element [REQ-APP-012]

- **Boundary**: `contract`

SSR and SSG HTML SHALL derive the mount element id from `config.selector` without the leading `#`, and the runtime manifest SHALL carry `selector` equal to `config.selector` for the browser bootstrap call to `run()`.

#### Scenario: [Contract] Generating HTML with the default selector

- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the generated HTML SHALL contain `<div id="webcompy-app">`

#### Scenario: [Contract] Generating HTML with a custom selector

- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`
- **AND** the runtime manifest `selector` SHALL equal `"#my-widget"`

## REMOVED Requirements

### Requirement: The application entry point shall connect a root component to the DOM

**Reason**: Refreshed in place with a Boundary declaration, a `[REQ-APP-001]` ID, and verified current behavior; selector resolution is specified separately in REQ-APP-010.

**Migration**: See ADDED `REQ-APP-001` and `REQ-APP-010` in this delta.

### Requirement: The application shall hydrate pre-rendered content

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-002]` ID.

**Migration**: See ADDED `REQ-APP-002` in this delta.

### Requirement: The loading indicator shall be removed on first render

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-003]` ID; obsolete runtime terminology replaced with Direct Pyodide wording.

**Migration**: See ADDED `REQ-APP-003` in this delta.

### Requirement: Browser-side DI scope and app context shall persist after initial render

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-004]` ID; private symbol names replaced with observable behavior.

**Migration**: See ADDED `REQ-APP-004` in this delta.

### Requirement: The application shall manage the document head reactively

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-005]` ID; the private head-props key name replaced with DI injection wording.

**Migration**: See ADDED `REQ-APP-005` in this delta.

### Requirement: The application shall support scoped CSS injection

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-006]` ID.

**Migration**: See ADDED `REQ-APP-006` in this delta.

### Requirement: Multiple WebComPy applications shall coexist without interference

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-007]` ID; private singleton names replaced with observable isolation behavior.

**Migration**: See ADDED `REQ-APP-007` in this delta.

### Requirement: Static site generation shall produce complete HTML pages

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-008]` ID; obsolete bootstrap terminology replaced with Direct Pyodide wording, and selector emission specified separately in REQ-APP-012.

**Migration**: See ADDED `REQ-APP-008` and `REQ-APP-012` in this delta.

### Requirement: WebComPyApp shall provide append_style

**Reason**: Refreshed in place with a Boundary declaration and a `[REQ-APP-009]` ID; the deferred-call mechanism described without private symbol names.

**Migration**: See ADDED `REQ-APP-009` in this delta.
