# client-only-testing Specification

## Purpose

Verification specification for `client-only`: each requirement traces exactly one `REQ-CLIENTONLY-*` requirement to deterministic tier-1 pass criteria using a fake DOM with explicit server and live-client contexts, without wall-clock thresholds.

## Requirements

### Requirement: ClientOnly shall skip children generator evaluation during SSR/SSG verification [TEST-CLIENTONLY-001]

- **Traces**: `REQ-CLIENTONLY-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; server render with fallback, server render without fallback (empty text), zero children side effects
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `is_live_client()` false, the children callable is never called, the fallback callable is called once with a fallback or one empty text node without, and no side effects occur.

#### Scenario: Traced requirement 001 holds

- **WHEN** server-context elements with a fallback, no fallback, and a side-effecting children callable are rendered
- **THEN** call counts are 0 and 1 as stated and the output content SHALL match exactly

### Requirement: ClientOnly shall not instantiate children components on the server verification [TEST-CLIENTONLY-002]

- **Traces**: `REQ-CLIENTONLY-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; uninstantiated browser-only component, absent browser-only element markup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: during SSG the component is never instantiated, no `ImportError` or `NameError` occurs, and the canvas element is absent from the SSR output.

#### Scenario: Traced requirement 002 holds

- **WHEN** SSG rendering uses children that would import a browser-only module or build a canvas element
- **THEN** instantiation count SHALL be 0, no error SHALL occur, and output SHALL contain only the fallback

### Requirement: ClientOnly shall render children in the browser environment verification [TEST-CLIENTONLY-003]

- **Traces**: `REQ-CLIENTONLY-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; live-client render with fallback suppressed, live-client render without fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `is_live_client()` true, the children callable is called once, its content is rendered, and the fallback callable and content are absent.

#### Scenario: Traced requirement 003 holds

- **WHEN** live-client elements with a fallback and without a fallback are rendered in a fake DOM
- **THEN** children call count SHALL be 1, fallback count SHALL be 0, and rendered content SHALL match exactly

### Requirement: ClientOnly shall replace fallback with children during hydration verification [TEST-CLIENTONLY-004]

- **Traces**: `REQ-CLIENTONLY-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; hydration replacing SSR fallback, hydration replacing empty placeholder
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after browser hydration the fallback or empty placeholder node is removed and the children content occupies the same parent position.

#### Scenario: Traced requirement 004 holds

- **WHEN** server-rendered elements with a fallback and with an empty placeholder are hydrated in a fake DOM
- **THEN** the prior node SHALL be absent and the children content SHALL be present at that position

### Requirement: ClientOnly shall render children directly into the parent element verification [TEST-CLIENTONLY-005]

- **Traces**: `REQ-CLIENTONLY-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; direct parent insertion, zero wrapper nodes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: rendered children are direct children of the parent `div` and no wrapper element node exists between them.

#### Scenario: Traced requirement 005 holds

- **WHEN** a `ClientOnly` element is rendered as a child of a `div` in a fake DOM
- **THEN** child node types and order under the `div` SHALL match the children exactly

### Requirement: client_only() generator function shall create ClientOnlyElement instances verification [TEST-CLIENTONLY-006]

- **Traces**: `REQ-CLIENTONLY-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `client_only()` factory return type, output parity with `ClientOnly`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `client_only` returns a `ClientOnlyElement` holding the given callables and renders identically to `ClientOnly` with the same arguments.

#### Scenario: Traced requirement 006 holds

- **WHEN** `client_only` and `ClientOnly` are built with identical children and fallback callables and rendered
- **THEN** both SHALL be `ClientOnlyElement` instances with equal rendered output

### Requirement: ClientOnly shall be exported from webcompy.elements verification [TEST-CLIENTONLY-007]

- **Traces**: `REQ-CLIENTONLY-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `webcompy.elements` exports, `ClientOnlyElement` alias identity, `webcompy.elements.types` export
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `ClientOnly` and `client_only` import from `webcompy.elements`, `ClientOnly` is `ClientOnlyElement`, and `ClientOnlyElement` imports from `webcompy.elements.types`.

#### Scenario: Traced requirement 007 holds

- **WHEN** the three stated import forms are executed
- **THEN** each imported name SHALL resolve as stated and the alias identity SHALL hold exactly
