# Spec Delta

## ADDED Requirements

### Requirement: Suspense shall be a DynamicElement [REQ-SUSPENSE-001]

- **Boundary**: `api`

`Suspense` SHALL be a dynamic element accepting `fallback`, `children`, optional `error_fallback`, and optional `timeout` (default `10.0`). Construction SHALL store these values and SHALL NOT invoke `children`.

#### Scenario: [API] Suspense is registered as a DynamicElement

- **WHEN** a developer constructs `Suspense(fallback=..., children=..., error_fallback=..., timeout=...)`
- **THEN** the instance SHALL be a `DynamicElement` storing the four values
- **AND** `children` SHALL NOT be called during construction

### Requirement: Suspense children shall be lazy [REQ-SUSPENSE-002]

- **Boundary**: `api`

`fallback` and `children` SHALL each be zero-argument callables returning element children. Neither callable SHALL be invoked during construction; `children` SHALL be invoked only when the boundary renders its content.

#### Scenario: [API] Children generator is not called until Suspense is ready

- **WHEN** a `Suspense` is constructed with counting `fallback` and `children` callables
- **THEN** each call count SHALL be `0` after construction
- **AND** `children` SHALL be invoked only at render time

### Requirement: Suspense shall await children during SSR/SSG [REQ-SUSPENSE-003]

- **Boundary**: `end-user`

During SSR/SSG in a non-live-client context, the boundary SHALL await unresolved async child setups before completing its render, bounded by `timeout`. The active scope SHALL be restored after resolution so a child provider does not leak to siblings.

#### Scenario: [EndUser] SSR/SSG awaits async children

- **WHEN** server rendering contains a child with unresolved async setup
- **THEN** the pending setups SHALL be awaited concurrently up to `timeout`
- **AND** resolved children SHALL appear in the final HTML with no fallback content
- **AND** resolved data SHALL be available to transfer collection after the render

#### Scenario: [EndUser] SSR/SSG timeout renders fallback

- **WHEN** async child setup has not completed when `timeout` expires in a non-live-client context
- **THEN** the fallback SHALL be rendered in place of the children
- **AND** a warning identifying the timed-out boundary SHALL be logged
- **AND** the discarded probe subtree SHALL be destroyed (destroy hooks, effect scopes, and child scopes released)

#### Scenario: [EndUser] Suspense resolution does not leak a child provide() scope

- **WHEN** a child calls `provide(key, value)` during setup during server resolution
- **AND** a following sibling requests that key with a default
- **THEN** the sibling SHALL receive the default value
- **AND** the active scope after resolution SHALL be the scope active before the boundary entered resolution

### Requirement: Suspense shall render fallback first in the browser then swap [REQ-SUSPENSE-004]

- **Boundary**: `end-user`

In a live-client (Direct Pyodide browser) context, the boundary SHALL render `fallback` while child async setup is unresolved and SHALL schedule deferred resolution. When no setup is unresolved, children SHALL render directly with no fallback.

#### Scenario: [EndUser] Browser shows fallback while children are pending

- **WHEN** live-client rendering encounters unresolved async child setup
- **THEN** the fallback SHALL be rendered into the DOM
- **AND** deferred resolution SHALL be scheduled through the async scheduler to swap in the children on completion

#### Scenario: [EndUser] Browser renders sync children directly

- **WHEN** live-client rendering encounters children with no unresolved async setup
- **THEN** the children SHALL be rendered directly
- **AND** no fallback SHALL appear in the DOM

#### Scenario: [EndUser] Browser swaps fallback for resolved children

- **WHEN** the scheduled deferred resolution completes successfully
- **THEN** the fallback SHALL be replaced by the resolved children in the DOM
- **AND** the active scope SHALL be restored to the scope active before the boundary entered resolution

### Requirement: Suspense shall catch async exceptions and render error_fallback [REQ-SUSPENSE-005]

- **Boundary**: `end-user`

When async child setup raises, the boundary SHALL render `error_fallback` in its place if provided and SHALL clear pending state. Without `error_fallback`, the exception SHALL NOT be swallowed by the boundary.

#### Scenario: [EndUser] Async child raises with error_fallback provided

- **WHEN** an async child setup raises and `error_fallback` is provided to the enclosing boundary
- **THEN** the `error_fallback` content SHALL be rendered in place of the fallback (inline in server output; swapped into the DOM after browser deferred resolution)
- **AND** the pending async state SHALL be cleared with no scheduled resolution task remaining for the failed boundary

#### Scenario: [EndUser] Async child raises without error_fallback

- **WHEN** an async child setup raises and `error_fallback` is NOT provided
- **THEN** in server rendering the exception SHALL propagate out of boundary rendering and SHALL NOT be swallowed
- **AND** in live-client deferred resolution the exception SHALL be routed to error handling for the boundary and logged, rather than silently dropped

#### Scenario: [EndUser] Sibling element render is unaffected by failing Suspense

- **WHEN** a server-rendered `Suspense` has a sibling element and its child async setup raises with no `error_fallback`
- **THEN** the exception SHALL propagate from the boundary
- **AND** subsequent siblings SHALL NOT be rendered (sequential short-circuit stops the parent render)

### Requirement: Sibling Suspense elements shall render sequentially [REQ-SUSPENSE-006]

- **Boundary**: `contract`

Sibling `Suspense` boundaries SHALL render sequentially (one completes before the next starts). Within one boundary, unresolved async child setups SHALL resolve concurrently.

#### Scenario: [Contract] Multiple sibling Suspense elements render sequentially

- **WHEN** a parent contains multiple `Suspense` siblings with async children
- **THEN** the first SHALL complete rendering before the second starts, and the second before the third
- **AND** the parent SHALL continue only after all `Suspense` children complete
- **AND** children of a single boundary SHALL be awaited concurrently

### Requirement: Suspense shall coordinate with SUSPENSE_RESOLVING_KEY [REQ-SUSPENSE-007]

- **Boundary**: `contract`

`SUSPENSE_RESOLVING_KEY` SHALL be importable from `webcompy.di` and SHALL be provided as `True` only inside a `Suspense` subtree during resolution. A child component SHALL defer its pending async setup to the boundary when the key is `True`, and SHALL await it directly otherwise.

#### Scenario: [Contract] Child component defers to Suspense when key is provided

- **WHEN** `SUSPENSE_RESOLVING_KEY` is `True` in the active scope and a child component has unresolved async setup
- **THEN** the child SHALL NOT await its pending setup itself
- **AND** the `Suspense` boundary SHALL be responsible for the resolution

#### Scenario: [Contract] Child component resolves its own template when key is absent

- **WHEN** `SUSPENSE_RESOLVING_KEY` is absent or `False` and a child component has unresolved async setup
- **THEN** the child SHALL await its pending setup directly
- **AND** the resolved template SHALL be set, pending state cleared, and component initialization SHALL run

### Requirement: Suspense shall expose a suspense() generator function [REQ-SUSPENSE-008]

- **Boundary**: `api`

`suspense()` SHALL be importable from `webcompy.elements` with keyword-only `fallback`, `children`, optional `error_fallback` (`None` by default), and `timeout` (`10.0` by default), returning a `Suspense` element. `Suspense` SHALL be importable from `webcompy.elements` as the element class.

#### Scenario: [API] Calling suspense() creates a SuspenseElement

- **WHEN** a developer calls `suspense(fallback=..., children=...)`
- **THEN** it SHALL return a `Suspense` element configured with the provided parameters
- **AND** omitted `error_fallback` SHALL be `None` and omitted `timeout` SHALL be `10.0`

#### Scenario: [API] Suspense is importable from webcompy.elements

- **WHEN** a developer writes `from webcompy.elements import Suspense`
- **THEN** the import SHALL succeed
- **AND** `Suspense` SHALL be usable as a class to construct a `Suspense` element directly

### Requirement: Suspense hydration shall use has_resolved_data [REQ-SUSPENSE-009]

- **Boundary**: `contract`

During hydration, each descendant component SHALL be checked by its per-instance transfer identifier (ordinal-suffixed when assigned, bare component identifier otherwise). If all children are resolved they SHALL adopt the prerendered children; otherwise the fallback SHALL be hydrated and deferred resolution SHALL reuse the probe-generated children.

#### Scenario: [Contract] Suspense hydrates children directly when data is in payload

- **WHEN** hydration runs in the browser and the resolved-data check returns `True` for every descendant component
- **THEN** the children SHALL be adopted from the prerendered DOM and rendered directly, completing exactly one hydration render (reactive setup)
- **AND** the fallback SHALL NOT appear in the DOM after hydration

#### Scenario: [Contract] Resolved suspense children keep their SSR nodes

- **WHEN** all children have resolved data under ordinal-suffixed transfer identifiers and the prerendered DOM contains the resolved content
- **THEN** the prerendered DOM nodes SHALL remain in the document through hydration (no removal and rebuild)

#### Scenario: [Contract] Bare component ids do not trigger the fast path when ordinals exist

- **WHEN** collected payload keys carry ordinal suffixes under an active render context
- **THEN** a child SHALL NOT be treated as resolved by matching its bare component identifier alone

#### Scenario: [Contract] Suspense hydrates fallback when data is not in payload

- **WHEN** the resolved-data check returns `False` for any child, or the payload entry is missing
- **THEN** the fallback SHALL be hydrated
- **AND** deferred resolution SHALL be scheduled as a render-scoped task reusing the probe-generated children instances rather than regenerating the subtree

#### Scenario: [Contract] Hydration probe does not leak a child provide() scope

- **WHEN** a probed component calls `provide()` during the hydration probe, on either the fast path or the deferred path
- **THEN** the active scope after hydration or deferred resolution SHALL be the scope active before the probe children were generated
- **AND** any fallback constructed SHALL be built under that original scope

#### Scenario: [Contract] Deferred probe browser render does not leak into caller

- **WHEN** browser rendering generates probe children that call `provide()` and the children contain unresolved async setup, so a fallback is rendered and deferred resolution is scheduled
- **THEN** the active scope immediately after browser rendering returns SHALL be the scope active before probe generation
- **AND** the fallback subtree SHALL be constructed under that original scope

#### Scenario: [Contract] Hydration fallback construction does not consume transfer ordinals

- **WHEN** the hydration fallback generator constructs components of the same name as components rendered elsewhere
- **THEN** those fallback components SHALL receive provisional transfer identifiers (no ordinal suffix) that SSR did not produce
- **AND** the per-name ordinal counters SHALL remain as they were after the probe tree was generated
- **AND** a same-named component created after the boundary SHALL receive the same ordinal it would have received relative to the SSR tree without the fallback

#### Scenario: [Contract] Browser-side deferred resolution is bounded by the element timeout

- **WHEN** the scheduled browser-side resolution has not completed when the element `timeout` expires
- **THEN** the pending setup SHALL be cleaned up and a warning SHALL be logged
- **AND** the fallback SHALL remain rendered
- **AND** the discarded probe subtree SHALL be destroyed without removing the live fallback (destroy hooks, effect scopes, and child DI scopes released)

#### Scenario: [Contract] Cancelled deferred resolution destroys the sync probe subtree

- **WHEN** the scheduled browser-side resolution is cancelled because the boundary is removed (for example during a route change)
- **THEN** the discarded probe subtree SHALL be destroyed, including synchronously-created probe components and their effect and DI scopes
- **AND** the live fallback SHALL NOT be touched

#### Scenario: [Contract] SSR timeout fallback uses provisional transfer ids

- **WHEN** server rendering times out and renders the fallback
- **THEN** the fallback components SHALL receive provisional, non-consuming transfer identifiers (bare identifier, no ordinal suffix)
- **AND** the per-name ordinal counters SHALL remain as they were after the probe tree was generated, so a same-named component after the boundary receives the same ordinal as without the timeout fallback

#### Scenario: [Contract] SSR error fallback uses provisional transfer ids

- **WHEN** server rendering encounters an exception and `error_fallback` is provided
- **THEN** the `error_fallback` components SHALL receive provisional, non-consuming transfer identifiers (bare identifier, no ordinal suffix)
- **AND** the per-name ordinal counters SHALL remain as they were after the probe tree was generated, so a same-named component after the boundary receives the same ordinal as without the error fallback

#### Scenario: [Contract] Browser fallback uses provisional transfer ids

- **WHEN** browser rendering renders the fallback for unresolved children, or renders `error_fallback` after a deferred resolution error
- **THEN** the fallback components SHALL receive provisional, non-consuming transfer identifiers (bare identifier, no ordinal suffix)
- **AND** the per-name ordinal counters SHALL remain as they were after the probe tree was generated

## REMOVED Requirements

### Requirement: Suspense shall be a DynamicElement
**Reason**: Refreshed with a REQ-SUSPENSE identifier, an `api` Boundary, and private construction details removed.
**Migration**: Replaced by REQ-SUSPENSE-001 in the ADDED Requirements of this delta.

### Requirement: Suspense children shall be lazy
**Reason**: Refreshed with a REQ-SUSPENSE identifier and an `api` Boundary; private deferred-call details removed.
**Migration**: Replaced by REQ-SUSPENSE-002 in the ADDED Requirements of this delta.

### Requirement: Suspense shall await children during SSR/SSG
**Reason**: Refreshed with a REQ-SUSPENSE identifier and an `end-user` Boundary; internal call chains and private symbols removed, with concrete timeout, warning, probe-destruction, and scope outcomes kept in scenarios.
**Migration**: Replaced by REQ-SUSPENSE-003 in the ADDED Requirements of this delta.

### Requirement: Suspense shall render fallback first in the browser then swap
**Reason**: Refreshed with a REQ-SUSPENSE identifier and an `end-user` Boundary; obsolete runtime terminology replaced with Direct Pyodide live-client wording, and scheduling stated through the async scheduler.
**Migration**: Replaced by REQ-SUSPENSE-004 in the ADDED Requirements of this delta.

### Requirement: Suspense shall catch async exceptions and render error_fallback
**Reason**: Refreshed with a REQ-SUSPENSE identifier and an `end-user` Boundary; server propagation and live-client deferred error routing stated as verified observable outcomes, with private symbols removed.
**Migration**: Replaced by REQ-SUSPENSE-005 in the ADDED Requirements of this delta.

### Requirement: Sibling Suspense elements shall render sequentially
**Reason**: Refreshed with a REQ-SUSPENSE identifier and a `contract` Boundary.
**Migration**: Replaced by REQ-SUSPENSE-006 in the ADDED Requirements of this delta.

### Requirement: Suspense shall coordinate with SUSPENSE_RESOLVING_KEY
**Reason**: Refreshed with a REQ-SUSPENSE identifier and a `contract` Boundary; source file paths removed, with the public import and defer-or-await outcomes kept.
**Migration**: Replaced by REQ-SUSPENSE-007 in the ADDED Requirements of this delta.

### Requirement: Suspense shall expose a suspense() generator function
**Reason**: Refreshed with a REQ-SUSPENSE identifier and an `api` Boundary; source file paths removed, with public imports and defaults kept.
**Migration**: Replaced by REQ-SUSPENSE-008 in the ADDED Requirements of this delta.

### Requirement: Suspense hydration shall use has_resolved_data
**Reason**: Refreshed with a REQ-SUSPENSE identifier and a `contract` Boundary; private symbols, call chains, and obsolete runtime terminology removed, with adoption, scope restoration, probe destruction, cancellation, and provisional-identifier outcomes kept in shortened scenarios.
**Migration**: Replaced by REQ-SUSPENSE-009 in the ADDED Requirements of this delta.
