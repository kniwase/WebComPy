# reactive-scoped-style-testing Specification

## Purpose

Verification specification for `reactive-scoped-style`: each requirement traces exactly one `REQ-SCOPEDCSS-*` requirement to deterministic, environment-independent pass criteria. All cases are `tier-1`: live-client cases assert style element presence and `textContent` through fake DOM ports and never assert browser-computed styles, so no real-browser style recomputation is inherently required.

## Requirements

### Requirement: reactive style creation verification [TEST-SCOPEDCSS-001]

- **Traces**: `REQ-SCOPEDCSS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; constant-dict reactive style, signal-reading update without re-render
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a constant-dict callable emits one `style[data-webcompy-cid-rx="{cid}-0"]` element containing `color: blue`, and a signal-reading callable emits `color: blue` initially and `color: red` after the signal is set to `"red"`, with no re-render.

#### Scenario: Traced requirement 001 holds

- **WHEN** constant and signal-reading reactive styles are registered and the signal changes from `"blue"` to `"red"`
- **THEN** every stated pass criterion SHALL hold with exact element attribute and exact CSS text

### Requirement: reactive style registration verification [TEST-SCOPEDCSS-002]

- **Traces**: `REQ-SCOPEDCSS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid inside-setup registration, outside-setup `WebComPyException`, non-reactive argument `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: registration inside setup associates the style with the component and emits it on the next render, and registration outside setup or with a non-reactive value raises `WebComPyException`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a style is registered inside setup, then registration is attempted outside setup and with a plain dict
- **THEN** the first SHALL emit its element and both invalid attempts SHALL raise `WebComPyException`

### Requirement: multiple reactive styles verification [TEST-SCOPEDCSS-003]

- **Traces**: `REQ-SCOPEDCSS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; three indexed `0..2` style elements, isolated single-element signal update
- **Pass-Criteria**: The traced behavior SHALL hold exactly: three registrations emit exactly three reactive style elements with index values `0`, `1`, `2`, and changing one style's signal changes only that element's text.

#### Scenario: Traced requirement 003 holds

- **WHEN** three reactive styles are registered and one backing signal changes
- **THEN** exactly three elements SHALL exist and only the changed element's text SHALL differ

### Requirement: static and reactive coexistence verification [TEST-SCOPEDCSS-004]

- **Traces**: `REQ-SCOPEDCSS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static + reactive dual element emission, byte-identical static style across reactive updates
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the head contains one `style[data-webcompy-cid]` element and one `style[data-webcompy-cid-rx]` element, and a reactive update leaves the static element's text byte-identical.

#### Scenario: Traced requirement 004 holds

- **WHEN** a component defines both style kinds and the reactive signal changes
- **THEN** both elements SHALL exist and the static element text SHALL be unchanged

### Requirement: signal-driven DOM update verification [TEST-SCOPEDCSS-005]

- **Traces**: `REQ-SCOPEDCSS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; synchronous signal-to-`textContent` update, zero extra render calls
- **Pass-Criteria**: The traced behavior SHALL hold exactly: immediately after a tracked signal is set, the matching reactive element's `textContent` equals the newly rendered scoped CSS string, with no additional render call.

#### Scenario: Traced requirement 005 holds

- **WHEN** a signal read by a reactive style callable is set to a new value against a fake DOM port
- **THEN** the element `textContent` SHALL equal the new CSS at assertion time

### Requirement: subscription disposal verification [TEST-SCOPEDCSS-006]

- **Traces**: `REQ-SCOPEDCSS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; post-destroy subscription disposal, post-destroy signal update no-op
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after the owning component is destroyed, a later signal change modifies no style element and raises no error, and the subscription reports as disposed.

#### Scenario: Traced requirement 006 holds

- **WHEN** the component is destroyed and its backing signal is then set
- **THEN** no style element text SHALL change and no exception SHALL be raised

### Requirement: SSR reactive style verification [TEST-SCOPEDCSS-007]

- **Traces**: `REQ-SCOPEDCSS-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; SSG sync-setup reactive style emission, SSG post-settle async-setup emission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: prerendered HTML contains one `style[data-webcompy-cid-rx]` element per registered reactive style holding the generation-time value, including a style registered during asynchronous setup after settling.

#### Scenario: Traced requirement 007 holds

- **WHEN** a page with synchronous and asynchronous-setup reactive styles is statically generated
- **THEN** the HTML SHALL contain both reactive elements with the settled values

### Requirement: synchronous callable verification [TEST-SCOPEDCSS-008]

- **Traces**: `REQ-SCOPEDCSS-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; synchronous callable acceptance, coroutine-function `TypeError` rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: passing a coroutine function to `reactive_scoped_style` raises `TypeError` at creation, and no style object is returned.

#### Scenario: Traced requirement 008 holds

- **WHEN** a coroutine function is passed to `reactive_scoped_style`
- **THEN** `TypeError` SHALL be raised before any registration occurs

### Requirement: identical scoping verification [TEST-SCOPEDCSS-009]

- **Traces**: `REQ-SCOPEDCSS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `a~b` combinator parity, leading `> .child` parity, `:nth-child(2n+1)` parenthesis parity, named `:host` + `.button` parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: identical dicts through static and reactive paths produce byte-identical scoped selectors for `a~b`, leading `> .child`, and `:nth-child(2n+1)`; a named static `:host` rule targets the wrapper while `.button` keeps its cid descendant selector.

#### Scenario: Traced requirement 009 holds

- **WHEN** the probe dicts and the host-plus-descendant dict pass through both paths
- **THEN** selector strings SHALL match exactly between paths for every probe

### Requirement: reactive host support verification [TEST-SCOPEDCSS-010]

- **Traces**: `REQ-SCOPEDCSS-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; reactive `:host` initial render, `:host(.active)` signal update, SSR named-element emission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a reactive `:host` rule emits the named wrapper selector with the cid attribute, a `:host(.active)` update rewrites only the element text, and SSR emits the named selector with no browser registration.

#### Scenario: Traced requirement 010 holds

- **WHEN** the reactive host style renders, updates via signal, and renders on the server
- **THEN** all three outputs SHALL contain the named-element selector with the cid attribute

### Requirement: unsupported host form rejection verification [TEST-SCOPEDCSS-011]

- **Traces**: `REQ-SCOPEDCSS-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `:host-context(...)` `WebComPyException`, `:host.foo` `WebComPyException`, zero emitted style elements
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `:host-context(.dark)` and `:host.foo` each raise `WebComPyException` at registration or first evaluation, and no reactive style element is created for either rule.

#### Scenario: Traced requirement 011 holds

- **WHEN** each unsupported form is registered in a fresh component
- **THEN** `WebComPyException` SHALL be raised and zero reactive elements SHALL exist

### Requirement: per-component injection verification [TEST-SCOPEDCSS-012]

- **Traces**: `REQ-SCOPEDCSS-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; styled vs unstyled element count, hydration + repeat-pass idempotency, lazy component next-pass injection, `*[hidden]` utility rule isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each styled component has exactly one `style[data-webcompy-cid="{cid}"]` element after hydration and repeated passes, an unstyled component has none, a lazily resolved component gains its element on the next pass, and `style#webcompy-scoped-styles` holds only `*[hidden]{display: none;}`.

#### Scenario: Traced requirement 012 holds

- **WHEN** styled and unstyled components render, repeated passes run, and a lazy component resolves
- **THEN** element counts per component SHALL be exactly one or zero as stated, with no duplicates

### Requirement: prerender registration coverage verification [TEST-SCOPEDCSS-013]

- **Traces**: `REQ-SCOPEDCSS-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy-route layout-parent pre-resolution, cross-context same-app generator registration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after pre-resolution including layout-only parents, every generated page contains the layout component's element, and a component first imported under an earlier context appears in a later same-app context's styles.

#### Scenario: Traced requirement 013 holds

- **WHEN** static generation covers lazy routes with a shared styled layout, then a later context renders
- **THEN** every page SHALL contain the layout element and the later context SHALL include the component CSS

### Requirement: scoped_styles surface verification [TEST-SCOPEDCSS-014]

- **Traces**: `REQ-SCOPEDCSS-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; sorted component-name `scoped_styles` ordering, unstyled exclusion, test-ASGI response markers
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `scoped_styles` keys are component ids ordered by sorted component name with no entry for unstyled components, and a test-ASGI GET response body contains `data-webcompy-cid="` plus the `*[hidden]` utility rule.

#### Scenario: Traced requirement 014 holds

- **WHEN** `scoped_styles` is read and the test ASGI app serves a styled page
- **THEN** key order by sorted component name, exclusions, and both response markers SHALL hold exactly
