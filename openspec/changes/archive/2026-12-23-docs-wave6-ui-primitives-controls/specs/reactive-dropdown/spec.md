# Spec Delta

## Purpose

Signal-driven navbar dropdown pattern: application-owned `Signal[bool]` open state per menu, exclusive display across a navbar, outside-click close, and `RouterLink` activation close. This capability does NOT govern the first-party Dropdown component (`role="menu"`, `aria-haspopup="menu"`, Teleport + Transition anchoring), which the overlay capability governs; here toggles carry `aria-haspopup="true"` and menus render inline in the navbar.

## ADDED Requirements

### Requirement: Dropdown state SHALL be managed by reactive Signals [REQ-RDROP-001]

- **Boundary**: `api`

Each navbar dropdown SHALL use a `Signal[bool]` for its open state, owned by the navbar pattern (not by the first-party Dropdown component). Activating its toggle SHALL invert that menu's Signal value; menu visibility and `aria-expanded` SHALL derive from the Signal.

#### Scenario: [API] Clicking a dropdown toggle

- **WHEN** a user clicks a dropdown toggle button
- **THEN** the dropdown menu SHALL open (if closed) or close (if open)
- **AND** this SHALL be reflected in the `aria-expanded` attribute

### Requirement: Dropdown menus SHALL close when clicking outside [REQ-RDROP-002]

- **Boundary**: `end-user`

Clicking outside an open dropdown menu and its toggle SHALL close every open dropdown in the navbar pattern, with each toggle's `aria-expanded` updating to `"false"`.

#### Scenario: [EndUser] Clicking outside an open dropdown

- **WHEN** a dropdown menu is open and the user clicks outside the menu and toggle button
- **THEN** the dropdown SHALL close
- **AND** the `aria-expanded` attribute SHALL update to `"false"`

### Requirement: Dropdown menus SHALL support multiple instances with exclusive display [REQ-RDROP-003]

- **Boundary**: `end-user`

Multiple dropdowns SHALL coexist with independent per-menu Signal state. Opening one dropdown SHALL close all other dropdowns (exclusive display); clicking outside SHALL close all of them.

#### Scenario: [EndUser] Multiple dropdowns on the same page with exclusive display

- **WHEN** a navbar contains two dropdown menus, the first is opened, and the second toggle is clicked
- **THEN** the second menu SHALL open and the first menu SHALL close (exclusive display)

#### Scenario: [EndUser] Clicking outside closes all dropdowns

- **WHEN** multiple dropdowns are open and the user clicks outside any menu and toggle button
- **THEN** all dropdowns SHALL close and all `aria-expanded` attributes SHALL update to `"false"`

### Requirement: Dropdowns SHALL maintain proper ARIA attributes [REQ-RDROP-004]

- **Boundary**: `end-user`

In this navbar pattern each toggle SHALL carry `aria-expanded` reflecting open state, `aria-haspopup="true"`, and `aria-controls` referencing its menu element id. This differs observably from the first-party Dropdown trigger, which carries `aria-haspopup="menu"` with a `role="menu"` menu.

#### Scenario: [EndUser] Screen reader navigation

- **WHEN** a dropdown is closed
- **THEN** `aria-expanded` SHALL be `"false"`
- **WHEN** the dropdown is opened
- **THEN** `aria-expanded` SHALL be `"true"`

### Requirement: Navigation links SHALL remain functional [REQ-RDROP-005]

- **Boundary**: `end-user`

Every `RouterLink` inside an open navbar dropdown SHALL navigate via the router on activation, and activation SHALL close the dropdown (all menus in exclusive display).

#### Scenario: [EndUser] Clicking a dropdown navigation link

- **WHEN** a user clicks a link inside an open dropdown menu
- **THEN** navigation SHALL occur via the router and the dropdown SHALL close

## REMOVED Requirements

### Requirement: Dropdown state SHALL be managed by reactive Signals
**Reason**: Refreshed with a REQ-RDROP identifier, an api Boundary, and the navbar-pattern scope excluding the first-party Dropdown component.
**Migration**: Replaced by REQ-RDROP-001 in the ADDED Requirements of this delta.

### Requirement: Dropdown menus SHALL close when clicking outside
**Reason**: Refreshed with a REQ-RDROP identifier and a single Boundary.
**Migration**: Replaced by REQ-RDROP-002 in the ADDED Requirements of this delta.

### Requirement: Dropdown menus SHALL support multiple instances with exclusive display
**Reason**: Refreshed with a REQ-RDROP identifier and a single Boundary.
**Migration**: Replaced by REQ-RDROP-003 in the ADDED Requirements of this delta.

### Requirement: Dropdowns SHALL maintain proper ARIA attributes
**Reason**: Refreshed with a REQ-RDROP identifier; boundary against the `aria-haspopup="menu"` Dropdown trigger stated in the body.
**Migration**: Replaced by REQ-RDROP-004 in the ADDED Requirements of this delta.

### Requirement: Navigation links SHALL remain functional
**Reason**: Refreshed with a REQ-RDROP identifier and a single Boundary.
**Migration**: Replaced by REQ-RDROP-005 in the ADDED Requirements of this delta.
