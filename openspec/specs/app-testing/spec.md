# app-testing Specification

## Purpose

Verification specification for application bootstrapping: each requirement traces exactly one `REQ-APP-*` requirement to deterministic, environment-independent pass criteria exercisable with fake ports and server rendering, without wall-clock thresholds.

## Requirements

### Requirement: Application entry point verification [TEST-APP-001]

- **Traces**: `REQ-APP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the root renders in the mount element with and without a router, `app.router` equals the configured router or `None`, configured plugins initialize at construction, app-ready hooks run before first browser render and never during SSG, and context-free head calls apply on context creation.

#### Scenario: Traced requirement 001 holds

- **WHEN** apps with no router, with a router, and with a configured plugin are created and run
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Pre-rendered hydration verification [TEST-APP-002]

- **Traces**: `REQ-APP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: mount-element child nodes keep identity after `run()`, node count is unchanged, and reactive bindings respond on the adopted nodes.

#### Scenario: Traced requirement 002 holds

- **WHEN** a pre-rendered mount element is hydrated by `run()`
- **THEN** every adopted node SHALL be identical to its pre-render node and no duplicate SHALL exist

### Requirement: Loading indicator removal verification [TEST-APP-003]

- **Traces**: `REQ-APP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after first render the loading element is absent, `aria-busy` is absent, a custom fade attribute value controls the removal step, and a missing loading element raises no error.

#### Scenario: Traced requirement 003 holds

- **WHEN** first render completes with default attributes, with a custom fade attribute, and with no loading element
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Browser DI persistence verification [TEST-APP-004]

- **Traces**: `REQ-APP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after browser initial render a JavaScript-initiated callback injects the provided value, an unbound callback resolves via the most recent app scope, and server rendering resolves only values provided in its own scope.

#### Scenario: Traced requirement 004 holds

- **WHEN** a callback fires after initial browser render and a server render completes
- **THEN** injected values SHALL equal the values provided for that app and scope

### Requirement: Reactive document head verification [TEST-APP-005]

- **Traces**: `REQ-APP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: setting a title produces that exact document title, destroying the component removes its entries, navigation applies the new page title, and two apps keep independent titles.

#### Scenario: Traced requirement 005 holds

- **WHEN** a component sets a title, is destroyed, and navigation occurs in two apps
- **THEN** document titles SHALL equal the expected strings at each step

### Requirement: Scoped CSS injection verification [TEST-APP-006]

- **Traces**: `REQ-APP-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each component CSS text appears once in an element with its `data-webcompy-cid` value, the utility rule appears once in the `webcompy-scoped-styles` element, and lazy resolution adds exactly one style element.

#### Scenario: Traced requirement 006 holds

- **WHEN** two components define scoped CSS and a lazy component resolves during navigation
- **THEN** style elements and rule texts SHALL match the registered CSS exactly

### Requirement: Multi-app isolation verification [TEST-APP-007]

- **Traces**: `REQ-APP-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two server apps produce independent output, routes, and DI values; two browser apps render into separate mount elements with separate titles; only an unbound browser callback MAY resolve the most recent app scope.

#### Scenario: Traced requirement 007 holds

- **WHEN** two apps are rendered on one page and in one server process
- **THEN** outputs, routes, titles, and injected values SHALL be independent per app

### Requirement: Static site generation verification [TEST-APP-008]

- **Traces**: `REQ-APP-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one output file exists per route, each file contains pre-rendered content, Direct Pyodide bootstrap configuration, and a loading element, and no DI scope remains active after generation.

#### Scenario: Traced requirement 008 holds

- **WHEN** static site generation runs for every route
- **THEN** generated files SHALL contain the expected bootstrap markers and content exactly

### Requirement: append_style forwarding verification [TEST-APP-009]

- **Traces**: `REQ-APP-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with an active context the style applies immediately for string, `Computed`, and descriptor inputs; without a context, calls apply once, in order, when the context is created.

#### Scenario: Traced requirement 009 holds

- **WHEN** `append_style` is called with and without an active render context
- **THEN** each style SHALL appear exactly once in call order

### Requirement: run() configured selector verification [TEST-APP-010]

- **Traces**: `REQ-APP-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: mount resolution equals the explicit argument when given, else the configured selector, else `#webcompy-app`; calling `run()` outside a browser main thread raises `WebComPyException` and renders nothing.

#### Scenario: Traced requirement 010 holds

- **WHEN** `run()` is called with default config, custom config, an explicit argument, and outside a browser
- **THEN** mount selectors and the raised exception type SHALL match exactly

### Requirement: Constructor configuration-only settings verification [TEST-APP-011]

- **Traces**: `REQ-APP-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `app.config` equals the supplied config or a default instance, `profile_data` is not `None` exactly when profile is enabled, and `profile` keyword or positional construction raises `TypeError`.

#### Scenario: Traced requirement 011 holds

- **WHEN** apps are constructed via config, via `profile` keyword, and positionally
- **THEN** config values SHALL match inputs exactly and invalid constructions SHALL raise `TypeError`

### Requirement: SSR/SSG selector emission verification [TEST-APP-012]

- **Traces**: `REQ-APP-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated HTML contains `<div id="webcompy-app">` for the default selector and `<div id="my-widget">` for a custom selector, and the runtime manifest selector equals the configured selector string.

#### Scenario: Traced requirement 012 holds

- **WHEN** SSR/SSG generates HTML with default and custom selectors
- **THEN** mount element ids and manifest selector strings SHALL match exactly
