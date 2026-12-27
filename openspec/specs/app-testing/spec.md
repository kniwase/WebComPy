# app-testing Specification

## Purpose

Verification specification for application bootstrapping: each requirement traces exactly one `REQ-APP-*` requirement to deterministic, environment-independent pass criteria exercisable with fake ports and server rendering, without wall-clock thresholds.

## Requirements

### Requirement: Application entry point verification [TEST-APP-001]

- **Traces**: `REQ-APP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; routerless vs routed app, configured plugin init, browser app-ready before first render vs SSG skip, deferred head calls
- **Pass-Criteria**: SHALL hold: the root renders in the mount element with and without a router, `app.router` equals the configured router or `None`, configured plugins initialize at construction, app-ready hooks run before first browser render and never during SSG.

#### Scenario: Traced requirement 001 holds

- **WHEN** apps with no router, with a router, and with a configured plugin are created and run
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** Context-free head calls apply on context creation.

### Requirement: Pre-rendered hydration verification [TEST-APP-002]

- **Traces**: `REQ-APP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; pre-rendered mount child adoption, unchanged node count, reactive binding on adopted nodes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: mount-element child nodes keep identity after `run()`, node count is unchanged, and reactive bindings respond on the adopted nodes.

#### Scenario: Traced requirement 002 holds

- **WHEN** a pre-rendered mount element is hydrated by `run()`
- **THEN** every adopted node SHALL be identical to its pre-render node and no duplicate SHALL exist

### Requirement: Loading indicator removal verification [TEST-APP-003]

- **Traces**: `REQ-APP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default loading removal and aria-busy clear, custom fade attribute value, absent loading element no-op
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after first render the loading element is absent, `aria-busy` is absent, a custom fade attribute value controls the removal step, and a missing loading element raises no error.

#### Scenario: Traced requirement 003 holds

- **WHEN** first render completes with default attributes, with a custom fade attribute, and with no loading element
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Browser DI persistence verification [TEST-APP-004]

- **Traces**: `REQ-APP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; post-render JS callback DI resolution, unbound callback fallback to latest app scope, server per-scope isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after browser initial render a JavaScript-initiated callback injects the provided value, an unbound callback resolves via the most recent app scope, and server rendering resolves only values provided in its own scope.

#### Scenario: Traced requirement 004 holds

- **WHEN** a callback fires after initial browser render and a server render completes
- **THEN** injected values SHALL equal the values provided for that app and scope

### Requirement: Reactive document head verification [TEST-APP-005]

- **Traces**: `REQ-APP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; component document title set, component destroy head cleanup, navigation title update, multi-app title isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: setting a title produces that exact document title, destroying the component removes its entries, navigation applies the new page title, and two apps keep independent titles.

#### Scenario: Traced requirement 005 holds

- **WHEN** a component sets a title, is destroyed, and navigation occurs in two apps
- **THEN** document titles SHALL equal the expected strings at each step

### Requirement: Scoped CSS injection verification [TEST-APP-006]

- **Traces**: `REQ-APP-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `<style data-webcompy-css>` rule uniqueness, utility hidden rule, lazy-resolved single rule injection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each referenced `webcompy.css` rule appears once in `<style data-webcompy-css>` with zero `data-webcompy-cid` elements, the utility hidden rule is active, and lazy resolution appends new rules without duplication.

#### Scenario: Traced requirement 006 holds

- **WHEN** two components define `webcompy.css` styles and a lazy component resolves during navigation
- **THEN** `<style data-webcompy-css>` rule texts SHALL match the referenced styles without duplication

### Requirement: Multi-app isolation verification [TEST-APP-007]

- **Traces**: `REQ-APP-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; dual server app output/route/DI isolation, dual browser app mount/title isolation, unbound callback fallback boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two server apps produce independent output, routes, and DI values; two browser apps render into separate mount elements with separate titles; only an unbound browser callback MAY resolve the most recent app scope.

#### Scenario: Traced requirement 007 holds

- **WHEN** two apps are rendered on one page and in one server process
- **THEN** outputs, routes, titles, and injected values SHALL be independent per app

### Requirement: Static site generation verification [TEST-APP-008]

- **Traces**: `REQ-APP-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; per-route HTML file emission, pre-rendered content and Direct Pyodide bootstrap markers, loading element, post-SSG inactive DI scope
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one output file exists per route, each file contains pre-rendered content, Direct Pyodide bootstrap configuration, and a loading element, and no DI scope remains active after generation.

#### Scenario: Traced requirement 008 holds

- **WHEN** static site generation runs for every route
- **THEN** generated files SHALL contain the expected bootstrap markers and content exactly

### Requirement: append_style forwarding verification [TEST-APP-009]

- **Traces**: `REQ-APP-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; active-context immediate append_style (str/Computed/PrePaintStyle), contextless deferred ordering on context creation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with an active context the style applies immediately for string, `Computed`, and descriptor inputs; without a context, calls apply once, in order, when the context is created.

#### Scenario: Traced requirement 009 holds

- **WHEN** `append_style` is called with and without an active render context
- **THEN** each style SHALL appear exactly once in call order
