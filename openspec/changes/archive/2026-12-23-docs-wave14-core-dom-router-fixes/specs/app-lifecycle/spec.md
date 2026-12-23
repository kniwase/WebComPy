# Delta for app-lifecycle

## REMOVED Requirements

### Requirement: Browser startup shall register named custom elements before hydration [REQ-LIFECYCLE-010]
**Reason**: Contained an obsolete `"Starting without named components"` scenario referencing removed unnamed components; updated scenario wording reflects empty component store startup.
**Migration**: Replaced by `Browser startup registers all registered custom elements before hydration [REQ-LIFECYCLE-010]`.

## MODIFIED Requirements

### Requirement: WebComPyApp shall forward AppDocumentRoot properties [REQ-LIFECYCLE-007]

- **Boundary**: `api`

`WebComPyApp` SHALL expose `routes`, `set_path`, `head`, `set_html_attr`, `remove_html_attr`, `html_attrs`, `set_title`, `set_meta`, `append_link`, `append_style`, `append_script`, `scripts`, `router_mode`, `scoped_styles`, and `di_scope`, removing `app.style` and delegating to the active context or config.

#### Scenario: [API] Accessing app routes

- **WHEN** `app.routes` is accessed with an active render context
- **THEN** the active context routes SHALL be returned
- **WHEN** no render context is active
- **THEN** the configured router routes SHALL be returned, or `None` without a router

#### Scenario: [API] Setting the path programmatically

- **WHEN** `app.set_path("/users/42")` is called with an active render context
- **THEN** the router SHALL navigate to `/users/42`
- **WHEN** no render context is active on the server
- **THEN** an `AttributeError` SHALL be raised

#### Scenario: [API] Accessing head management

- **WHEN** `app.set_title("My Page")` is called or `app.head` is accessed
- **THEN** the corresponding head value SHALL be stored in the active render context

#### Scenario: [API] Accessing router_mode

- **WHEN** `app.router_mode` is accessed with an active render context
- **THEN** the active router mode SHALL be returned
- **WHEN** no render context is active
- **THEN** the configured router mode, or `history` without a router, SHALL be returned

#### Scenario: [API] Accessing scoped_styles

- **WHEN** `app.scoped_styles` is accessed with an active render context
- **THEN** a mapping of component ids to CSS strings SHALL be returned
- **AND** the entries SHALL be ordered by sorted component name

#### Scenario: [API] Accessing style (removed)

- **WHEN** `app.style` is accessed
- **THEN** an `AttributeError` SHALL be raised

## ADDED Requirements

### Requirement: Browser startup registers all registered custom elements before hydration [REQ-LIFECYCLE-010]

- **Boundary**: `contract`

Browser startup SHALL register all custom elements present in the context component store before adopting prerendered child nodes; server rendering SHALL NOT access the browser custom-element registry.

#### Scenario: [Contract] Starting hydration with named components

- **WHEN** browser startup runs with prerendered named component markup
- **THEN** named custom-element definitions SHALL be registered before hydration
- **AND** hydration SHALL adopt upgraded existing nodes instead of replacing them

#### Scenario: [Contract] Starting with an empty component store

- **WHEN** browser startup runs while no named component definitions are registered in the store yet
- **THEN** startup SHALL skip custom-element registration and proceed with the hydration sequence

#### Scenario: [Contract] Running SSR or SSG

- **WHEN** the application renders through a server entry point
- **THEN** no browser custom-element registry SHALL be accessed
- **AND** generated HTML SHALL contain named custom-element tags
