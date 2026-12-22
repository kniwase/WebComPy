# Spec Delta

## ADDED Requirements

### Requirement: ErrorBoundary element shall catch descendant render errors [REQ-ERR-001]

- **Boundary**: `api`

`ErrorBoundary` (exported from `webcompy.elements`) SHALL accept `children`, `fallback(error, reset)`, optional `on_error`, and optional `catch_events` (default `False`). A descendant error during setup (sync or async), initial render, or signal-driven re-render SHALL replace the subtree with `fallback(error, reset)` at the same position and SHALL invoke `on_error(error)`.

#### Scenario: [API] Sync setup error renders fallback
- **WHEN** a descendant raises synchronously in setup or template during the boundary's render
- **THEN** the boundary SHALL render `fallback(error, reset)` at the same tree position
- **AND** `on_error` SHALL be called with the exception
- **AND** siblings outside the boundary SHALL render and remain interactive

#### Scenario: [API] Async setup error renders fallback
- **WHEN** a descendant with async setup raises while the boundary is resolving
- **THEN** the boundary SHALL engage the fallback as for sync errors, including descendants rendered via `Suspense` without its own `error_fallback`

#### Scenario: [API] Reactive re-render error renders fallback
- **WHEN** a signal update triggers a re-render inside a descendant `repeat`/`switch`/dynamic element and that re-render raises
- **THEN** the boundary SHALL engage the fallback
- **AND** the application outside the boundary SHALL continue to process signal updates

### Requirement: reset() shall rebuild the children subtree from scratch [REQ-ERR-002]

- **Boundary**: `api`

The `reset` callable passed to `fallback` SHALL discard the failed subtree, re-invoke `children` with fresh state (state is not preserved), and re-render. Calling `reset` outside fallback state SHALL be a no-op. If the retried subtree raises again, the boundary SHALL show the fallback again without looping.

#### Scenario: [API] Retry after transient failure
- **WHEN** the fallback's retry control calls `reset()` and the error cause is gone
- **THEN** the children SHALL re-render with freshly initialized state

#### Scenario: [API] Error cause persists
- **WHEN** `reset()` is called but the descendant raises again
- **THEN** the boundary SHALL render the fallback again without an infinite loop

### Requirement: Errors shall propagate bottom-up through hooks then boundaries [REQ-ERR-003]

- **Boundary**: `api`

Errors SHALL walk the ancestor chain from the source: `on_error_captured` hooks run nearest-first; a hook returning `False` stops propagation with no boundary engaged. Otherwise the nearest eligible `ErrorBoundary` engages. A fallback's own error SHALL escape its boundary upward. Unhandled errors SHALL go to `WebComPyAppConfig.on_error` if set, else be logged.

#### Scenario: [API] Hook veto
- **WHEN** an `on_error_captured` hook between the error source and the nearest boundary returns `False`
- **THEN** the boundary SHALL NOT engage and no fallback swap SHALL occur

#### Scenario: [API] Nearest boundary wins
- **WHEN** nested boundaries exist and an inner boundary's descendant raises
- **THEN** only the inner boundary SHALL engage

#### Scenario: [API] Error inside fallback escalates
- **WHEN** a boundary's fallback render itself raises
- **THEN** the next boundary above SHALL engage, or the global handler SHALL be invoked if none

### Requirement: Event-handler errors shall route to the global handler by default [REQ-ERR-004]

- **Boundary**: `end-user`

Event-handler errors (sync or async) SHALL be routed through `on_error_captured` hooks to `WebComPyAppConfig.on_error` (else logged) without engaging any boundary. A boundary with `catch_events=True` SHALL additionally engage its fallback for descendant event errors.

#### Scenario: [EndUser] Default event error reporting
- **WHEN** a button's `on_click` handler raises and no ancestor boundary has `catch_events=True`
- **THEN** the error SHALL reach `WebComPyAppConfig.on_error` (or be logged)
- **AND** no boundary fallback SHALL render and the DOM SHALL remain unchanged

#### Scenario: [EndUser] Opt-in boundary catch
- **WHEN** a descendant event handler raises inside a boundary with `catch_events=True`
- **THEN** that boundary SHALL engage its fallback

### Requirement: SSR shall survive contained errors; SSG shall fail the build [REQ-ERR-005]

- **Boundary**: `end-user`

During SSR, an engaged boundary SHALL render its fallback in the page and the rest of the page SHALL render normally (HTTP 200); uncontained errors SHALL fail the request. During SSG, an error reaching a boundary SHALL fail the build with the original error. The default policy is SSR-tolerant; static generation selects the SSG policy.

#### Scenario: [EndUser] SSR page survives
- **WHEN** a descendant raises during SSR inside a boundary
- **THEN** the response SHALL be 200 with the fallback in place and the rest of the page fully rendered

#### Scenario: [EndUser] SSG build fails
- **WHEN** a descendant raises during `webcompy generate` inside a boundary
- **THEN** the generation SHALL fail with the original error surfaced

### Requirement: RouterView shall isolate each route level in an implicit boundary [REQ-ERR-006]

- **Boundary**: `end-user`

Each `RouterView` chain level SHALL be wrapped in an implicit `ErrorBoundary` rendering nothing on error, leaving ancestor levels mounted. On navigation (including re-selecting the current route) an errored level SHALL retry rendering. App-declared boundaries inside a page SHALL engage before the implicit boundary.

#### Scenario: [EndUser] Page crash preserves layout
- **WHEN** the leaf page of `/docs/guide` raises during render
- **THEN** the depth-0 layout (sidebar) SHALL remain mounted and interactive
- **AND** the leaf level SHALL render empty

#### Scenario: [EndUser] Re-navigation retries
- **WHEN** a page level is in implicit-boundary error state and the user navigates, including re-clicking the same link
- **THEN** the level SHALL attempt to render again

### Requirement: Boundary fallback from SSR shall auto-retry on hydration [REQ-ERR-007]

- **Boundary**: `end-user`

When SSR output contains a boundary fallback marked `data-webcompy-error-fallback`, the hydrating client boundary SHALL adopt the server-rendered fallback and schedule exactly one automatic `reset()` after hydration. If the retry raises, the boundary SHALL settle into its fallback.

#### Scenario: [EndUser] Server-specific failure recovered on client
- **WHEN** SSR rendered a boundary fallback (e.g. an SSR-time fetch failed) and the client hydrates the rest of the page
- **THEN** the boundary SHALL attempt children rendering once on the client
- **AND** on success the children SHALL replace the fallback

### Requirement: Framework validation errors shall bypass error routing [REQ-ERR-008]

- **Boundary**: `api`

`WebComPyException` (framework validation errors, e.g. duplicate `repeat()` keys) SHALL bypass error routing: it SHALL propagate to the caller as a hard failure without invoking `on_error_captured` hooks, engaging any `ErrorBoundary`, or calling `WebComPyAppConfig.on_error`.

#### Scenario: [API] Duplicate repeat key propagates as hard failure
- **WHEN** a `repeat()` key function returns the same key for two items inside an `ErrorBoundary`
- **THEN** the `WebComPyException` SHALL propagate past the boundary without engaging its fallback
- **AND** `on_error` on any boundary SHALL NOT be invoked for this error

## REMOVED Requirements

### Requirement: ErrorBoundary element shall catch descendant render errors
**Reason**: Superseded by the refreshed `REQ-ERR-001` requirement in this delta.
**Migration**: Use `REQ-ERR-001` in the `error-handling` spec; the public `ErrorBoundary` API and fallback behavior are unchanged.

### Requirement: reset() shall rebuild the children subtree from scratch
**Reason**: Superseded by the refreshed `REQ-ERR-002` requirement in this delta.
**Migration**: Use `REQ-ERR-002` in the `error-handling` spec; `reset()` semantics are unchanged.

### Requirement: Errors shall propagate bottom-up through hooks then boundaries
**Reason**: Superseded by the refreshed `REQ-ERR-003` requirement in this delta.
**Migration**: Use `REQ-ERR-003` in the `error-handling` spec; propagation order and the global handler are unchanged.

### Requirement: Event-handler errors shall route to the global handler by default
**Reason**: Superseded by the refreshed `REQ-ERR-004` requirement in this delta.
**Migration**: Use `REQ-ERR-004` in the `error-handling` spec; default routing and `catch_events` opt-in are unchanged.

### Requirement: SSR shall survive contained errors; SSG shall fail fast
**Reason**: Superseded by the refreshed `REQ-ERR-005` requirement in this delta.
**Migration**: Use `REQ-ERR-005` in the `error-handling` spec; SSR tolerance and SSG fail-on-boundary-error are unchanged.

### Requirement: RouterView shall isolate each route level in an implicit boundary
**Reason**: Superseded by the refreshed `REQ-ERR-006` requirement in this delta.
**Migration**: Use `REQ-ERR-006` in the `error-handling` spec; per-level isolation and navigation retry are unchanged.

### Requirement: Boundary fallback from SSR should auto-retry on hydration (stretch)
**Reason**: Superseded by the refreshed `REQ-ERR-007` requirement in this delta; the retry is implemented behavior, not a stretch goal.
**Migration**: Use `REQ-ERR-007` in the `error-handling` spec; the single automatic client retry is unchanged.

### Requirement: Framework validation errors shall bypass error routing
**Reason**: Superseded by the refreshed `REQ-ERR-008` requirement in this delta.
**Migration**: Use `REQ-ERR-008` in the `error-handling` spec; `WebComPyException` bypass behavior is unchanged.
