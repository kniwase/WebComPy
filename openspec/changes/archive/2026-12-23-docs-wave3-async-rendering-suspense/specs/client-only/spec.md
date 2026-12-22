# Spec Delta

## ADDED Requirements

### Requirement: ClientOnly shall skip children generator evaluation during SSR/SSG [REQ-CLIENTONLY-001]

- **Boundary**: `end-user`

When a `ClientOnly` element is constructed while `is_live_client()` is `False`, the children callable SHALL NOT be called during SSR or SSG. Only the fallback callable, when provided, SHALL be called once; otherwise one empty text node SHALL occupy the position.

#### Scenario: [EndUser] SSR with fallback content

- **WHEN** `ClientOnly(children=lambda: InteractiveChart(), fallback=lambda: html.P({}, "Loading..."))` is rendered while `is_live_client()` is `False`
- **THEN** the children callable SHALL NOT be called
- **AND** the fallback callable SHALL be called exactly once
- **AND** the rendered output SHALL contain only the fallback content

#### Scenario: [EndUser] SSR without fallback content

- **WHEN** `ClientOnly(children=lambda: AnalyticsWidget())` with no fallback is rendered while `is_live_client()` is `False`
- **THEN** the children callable SHALL NOT be called
- **AND** the rendered output SHALL contain one empty text node at that position

#### Scenario: [EndUser] SSR with side-effecting children generator

- **WHEN** `ClientOnly(children=lambda: ExpensiveComponent())` is rendered while `is_live_client()` is `False`, and the children would trigger async fetches or signal creation
- **THEN** the children callable SHALL NOT be called
- **AND** no side effects from the children callable SHALL occur

### Requirement: ClientOnly shall not instantiate children components on the server [REQ-CLIENTONLY-002]

- **Boundary**: `api`

During SSR or SSG, the children callable SHALL NOT be called, so no component defined inside the children content SHALL be instantiated and no browser-only setup code in it SHALL execute.

#### Scenario: [API] ClientOnly block with browser-only imports

- **WHEN** a page using `ClientOnly(fallback=lambda: html.P({}, "Chart loading..."), children=lambda: MyChartComponent(props))` is rendered during SSG, and constructing `MyChartComponent` would import a browser-only module
- **THEN** `MyChartComponent` SHALL NOT be instantiated
- **AND** no `ImportError` or `NameError` SHALL occur
- **AND** only the fallback content SHALL appear in the generated HTML

#### Scenario: [API] ClientOnly block with inline browser-only setup

- **WHEN** `ClientOnly(children=lambda: html.CANVAS({}, "content"))` is rendered during SSG
- **THEN** the children callable SHALL NOT be called on the server
- **AND** the canvas element SHALL NOT be part of the SSR output

### Requirement: ClientOnly shall render children in the browser environment [REQ-CLIENTONLY-003]

- **Boundary**: `end-user`

When a `ClientOnly` element is constructed while `is_live_client()` is `True` (browser main thread or live-client worker render context), the children callable SHALL be called once and its content SHALL be rendered. The fallback callable SHALL NOT be called.

#### Scenario: [EndUser] Browser rendering with children

- **WHEN** `ClientOnly(children=lambda: InteractiveChart(), fallback=lambda: html.P({}, "Loading..."))` is rendered while `is_live_client()` is `True`
- **THEN** the children callable SHALL be called exactly once
- **AND** the content from `InteractiveChart()` SHALL be rendered
- **AND** the fallback content SHALL NOT appear in the DOM

#### Scenario: [EndUser] Browser rendering without fallback

- **WHEN** `ClientOnly(children=lambda: AnalyticsWidget())` with no fallback is rendered while `is_live_client()` is `True`
- **THEN** the children callable SHALL be called exactly once
- **AND** the content from `AnalyticsWidget()` SHALL be rendered

### Requirement: ClientOnly shall replace fallback with children during hydration [REQ-CLIENTONLY-004]

- **Boundary**: `end-user`

During browser hydration of a server-rendered `ClientOnly` element constructed in a live-client context, the fallback content SHALL be replaced by the children content in the same parent position. The children SHALL be generated only at hydration in the browser, not from the server output.

#### Scenario: [EndUser] Hydrating a ClientOnly element

- **WHEN** a page containing `ClientOnly(fallback=lambda: html.P({}, "Loading..."), children=lambda: InteractiveChart())` is hydrated in the browser
- **THEN** the fallback node SHALL be removed from the DOM
- **AND** the `InteractiveChart()` content SHALL be rendered in its place

#### Scenario: [EndUser] Hydrating a ClientOnly element without fallback

- **WHEN** a page containing `ClientOnly(children=lambda: AnalyticsWidget())` with no fallback is hydrated in the browser
- **THEN** the empty placeholder node SHALL be removed from the DOM
- **AND** the `AnalyticsWidget()` content SHALL be rendered in its place

### Requirement: ClientOnly shall render children directly into the parent element [REQ-CLIENTONLY-005]

- **Boundary**: `end-user`

`ClientOnly` SHALL render its generated children directly into the parent element, in place, with no wrapper element inserted between the parent and the children.

#### Scenario: [EndUser] ClientOnly renders children into parent

- **WHEN** a `ClientOnly` element is a child of `html.DIV`
- **THEN** the rendered children SHALL appear as direct children of the `<div>` element
- **AND** no wrapper element SHALL be inserted between the `<div>` and the children

### Requirement: client_only() generator function shall create ClientOnlyElement instances [REQ-CLIENTONLY-006]

- **Boundary**: `api`

`client_only(children, fallback=None)` SHALL return a `ClientOnlyElement` holding the given children and fallback callables. Its behavior SHALL be identical to constructing `ClientOnly` with the same arguments.

#### Scenario: [API] Using client_only() function

- **WHEN** `client_only(children=lambda: InteractiveChart(), fallback=lambda: html.P({}, "Loading..."))` is called
- **THEN** a `ClientOnlyElement` instance SHALL be created with the given callables
- **AND** the element SHALL behave identically to `ClientOnly(children=..., fallback=...)`

### Requirement: ClientOnly shall be exported from webcompy.elements [REQ-CLIENTONLY-007]

- **Boundary**: `api`

`ClientOnlyElement` SHALL be available from `webcompy.elements.types`. `ClientOnly`, as an alias of `ClientOnlyElement`, and `client_only` SHALL be available from `webcompy.elements`.

#### Scenario: [API] Importing ClientOnly

- **WHEN** `from webcompy.elements import ClientOnly, client_only` is executed
- **THEN** both `ClientOnly` and `client_only` SHALL be available
- **AND** `ClientOnly` SHALL be an alias for `ClientOnlyElement`

#### Scenario: [API] Importing ClientOnlyElement

- **WHEN** `from webcompy.elements.types import ClientOnlyElement` is executed
- **THEN** `ClientOnlyElement` SHALL be available for type annotations

## REMOVED Requirements

### Requirement: ClientOnly shall skip children generator evaluation during SSR/SSG

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-001` in this delta.

### Requirement: ClientOnly shall not execute children component __init__ on the server

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-002` in this delta.

### Requirement: ClientOnly shall render children in the browser environment

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-003` in this delta.

### Requirement: ClientOnly shall replace fallback with children during hydration

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-004` in this delta.

### Requirement: ClientOnly shall be a DynamicElement with async _render()

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-005` in this delta.

### Requirement: client_only() generator function shall create ClientOnlyElement instances

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-006` in this delta.

### Requirement: ClientOnly shall be exported from webcompy.elements

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLIENTONLY ID, verified current behavior, and observable wording replacing internal names.
**Migration**: See ADDED `REQ-CLIENTONLY-007` in this delta.
