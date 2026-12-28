## MODIFIED Requirements

### Requirement: WebComPyApp shall forward AppDocumentRoot properties [REQ-LIFECYCLE-007]

- **Boundary**: `api`

`WebComPyApp` SHALL expose `routes`, `set_path`, `head`, `set_html_attr`, `remove_html_attr`, `html_attrs`, `set_title`, `set_meta`, `append_link`, `append_style`, `append_script`, `scripts`, `router_mode`, and `di_scope`, removing `app.style` and `app.scoped_styles` and delegating to the active context or config.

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

- **WHEN** `app.scoped_styles` is accessed
- **THEN** an `AttributeError` SHALL be raised because `scoped_styles` is removed

#### Scenario: [API] Accessing style (removed)

- **WHEN** `app.style` is accessed
- **THEN** an `AttributeError` SHALL be raised
