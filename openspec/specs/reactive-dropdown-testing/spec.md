# reactive-dropdown-testing Specification

## Purpose

Verification specification for `reactive-dropdown`: each requirement traces exactly one `REQ-RDROP-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython with a navbar-pattern fixture, fake DOM port, and fake router, without a browser or network access. The first-party Dropdown component is out of scope here; its verification traces to the overlay capability.

## Requirements

### Requirement: signal state verification [TEST-RDROP-001]
- **Traces**: `REQ-RDROP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each menu owns an independent boolean signal starting closed; toggle activation inverts only that signal; menu visibility and `aria-expanded` equal the signal value after each activation.

#### Scenario: Traced requirement 001 holds
- **WHEN** the navbar fixture toggles one menu open, then closed, then open again
- **THEN** every stated pass criterion SHALL hold with exact signal-value and attribute equality

### Requirement: outside-click close verification [TEST-RDROP-002]
- **Traces**: `REQ-RDROP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a document click outside menu and toggle sets every menu signal to closed and every toggle `aria-expanded` to `"false"`; a click inside the open menu changes no signal.

#### Scenario: Traced requirement 002 holds
- **WHEN** document clicks are dispatched inside the open menu and outside menu plus toggle
- **THEN** every stated pass criterion SHALL hold with exact signal and attribute equality

### Requirement: exclusive display verification [TEST-RDROP-003]
- **Traces**: `REQ-RDROP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with two menus, opening the second sets the first signal closed and the second open; an outside click then sets both closed with both `aria-expanded` values `"false"`.

#### Scenario: Traced requirement 003 holds
- **WHEN** menu one opens, menu two toggles, and an outside click is dispatched
- **THEN** every stated pass criterion SHALL hold with exact open-set equality at each step

### Requirement: dropdown ARIA verification [TEST-RDROP-004]
- **Traces**: `REQ-RDROP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each pattern toggle carries `aria-haspopup="true"` and an `aria-controls` equal to its menu id in both states, and `aria-expanded` equals `"false"` closed and `"true"` open.

#### Scenario: Traced requirement 004 holds
- **WHEN** toggles are inspected in closed and open states for two menus
- **THEN** every stated pass criterion SHALL hold with exact attribute-value equality

### Requirement: navigation-link verification [TEST-RDROP-005]
- **Traces**: `REQ-RDROP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user
- **Pass-Criteria**: The traced behavior SHALL hold exactly: activating a `RouterLink` inside an open menu records exactly one router navigation to the link target and sets every menu signal closed.

#### Scenario: Traced requirement 005 holds
- **WHEN** a link inside an open dropdown is activated against a fake router
- **THEN** every stated pass criterion SHALL hold with exact navigation-target and closed-state equality
