# Spec Delta: client-only

## MODIFIED Requirements

### Requirement: ClientOnly shall skip children generator evaluation during SSR/SSG

When `ClientOnlyElement` is instantiated in a non-live-client context (`not is_live_client()`), the `children` generator function SHALL NOT be called. Only the `fallback` generator (if provided) SHALL be evaluated and rendered. This ensures that client-specific side effects (signal creation, async fetches, DI scope changes) are never triggered during static site generation or server-side rendering.

#### Scenario: SSR with fallback content
- **WHEN** a `ClientOnly` element with `fallback=html.P({}, "Loading...")` and `children=lambda: InteractiveChart()` is rendered while `is_live_client()` is `False`
- **THEN** the `children` generator SHALL NOT be called
- **AND** the `fallback` generator SHALL be called exactly once
- **AND** the rendered output SHALL contain only the fallback content

#### Scenario: SSR without fallback content
- **WHEN** a `ClientOnly` element with `children=lambda: AnalyticsWidget()` and no `fallback` is rendered while `is_live_client()` is `False`
- **THEN** the `children` generator SHALL NOT be called
- **AND** the rendered output SHALL contain a zero-width placeholder (empty text node)
- **AND** the placeholder SHALL occupy the correct position in the DOM for later hydration

#### Scenario: SSR with expensive children generator
- **WHEN** a `ClientOnly` element with `children=lambda: ExpensiveComponent()` is rendered while `is_live_client()` is `False`
- **AND** `ExpensiveComponent()` would trigger async fetches or signal creation
- **THEN** `ExpensiveComponent()` SHALL NOT be instantiated
- **AND** no side effects from the children generator SHALL occur

### Requirement: ClientOnly shall render children in the browser environment

When `ClientOnlyElement` is instantiated inside a live-client context (`is_live_client() == True`, whether on the PyScript main thread or inside a live-client worker `RenderContext`), the `children` generator SHALL be called and its output rendered. The `fallback` content SHALL NOT be rendered.

#### Scenario: Browser rendering with children
- **WHEN** a `ClientOnly` element with `fallback=html.P({}, "Loading...")` and `children=lambda: InteractiveChart()` is rendered while `is_live_client()` is `True` (on the browser main thread or inside a live-client worker `RenderContext`)
- **THEN** the `children` generator SHALL be called exactly once
- **AND** the output of `InteractiveChart()` SHALL be rendered
- **AND** the fallback content SHALL NOT appear in the DOM

#### Scenario: Browser rendering without fallback
- **WHEN** a `ClientOnly` element with `children=lambda: AnalyticsWidget()` and no `fallback` is rendered while `is_live_client()` is `True` (on the browser main thread or inside a live-client worker `RenderContext`)
- **THEN** the `children` generator SHALL be called exactly once
- **AND** the output of `AnalyticsWidget()` SHALL be rendered
