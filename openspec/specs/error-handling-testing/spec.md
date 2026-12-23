# error-handling-testing Specification

## Purpose

Verification specification for error handling: each requirement traces exactly one `REQ-ERR-*` requirement to deterministic tier-1 pass criteria covering boundary catching, propagation order, event-handler routing, SSR/SSG policy, router implicit boundaries, hydration retry, and framework-exception bypass.

## Requirements

### Requirement: ErrorBoundary catch verification [TEST-ERR-001]

- **Traces**: `REQ-ERR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api` — sync setup error, async setup error (incl. `Suspense` without `error_fallback`), signal-driven re-render error in `repeat`/`switch`/dynamic descendant
- **Pass-Criteria**: The fallback SHALL render at the boundary position with the caught exception; `on_error` SHALL be invoked once with that exception; siblings outside the boundary SHALL remain rendered and interactive.

#### Scenario: Traced requirement 001 holds
- **WHEN** a descendant raises during setup, async resolution, or a signal-driven re-render inside an `ErrorBoundary`
- **THEN** the fallback SHALL replace the subtree, `on_error` SHALL receive the exception, and outside siblings SHALL remain interactive

### Requirement: reset() rebuild verification [TEST-ERR-002]

- **Traces**: `REQ-ERR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api` — `reset()` after transient failure, `reset()` with persisting cause, `reset()` called outside fallback state
- **Pass-Criteria**: After a successful retry the children SHALL render with freshly initialized state (no prior state retained); a failing retry SHALL re-render the fallback exactly once per call with no loop; `reset()` outside fallback SHALL change nothing.

#### Scenario: Traced requirement 002 holds
- **WHEN** the fallback's retry control calls `reset()` with the cause removed, persisting, and repeated outside fallback state
- **THEN** children SHALL re-render fresh on success, the fallback SHALL re-engage on failure, and the out-of-state call SHALL be a no-op

### Requirement: Propagation order verification [TEST-ERR-003]

- **Traces**: `REQ-ERR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api` — veto hook, nested boundaries, failing fallback, no boundary
- **Pass-Criteria**: Hooks SHALL run nearest-first; a `False` return SHALL veto engagement; only the nearest eligible boundary SHALL engage; fallback errors SHALL escalate or reach `on_error`.

#### Scenario: Traced requirement 003 holds
- **WHEN** errors are raised under a vetoing hook, nested boundaries, a failing fallback, and no boundary
- **THEN** propagation SHALL stop at the veto, engage only the nearest boundary, escalate fallback errors upward, and otherwise reach the global handler or log

### Requirement: Event-handler routing verification [TEST-ERR-004]

- **Traces**: `REQ-ERR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user` — sync handler error with default boundary, async handler error with default boundary, handler error inside `catch_events=True` boundary
- **Pass-Criteria**: With default boundaries the error SHALL reach `WebComPyAppConfig.on_error` (or the log) and the DOM SHALL be byte-identical before and after; with `catch_events=True` the boundary fallback SHALL render in place of the subtree.

#### Scenario: Traced requirement 004 holds
- **WHEN** sync and async event handlers raise inside default and `catch_events=True` boundaries
- **THEN** default cases SHALL report without DOM change and the opt-in case SHALL render the boundary fallback

### Requirement: SSR/SSG policy verification [TEST-ERR-005]

- **Traces**: `REQ-ERR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user` — descendant error inside a boundary during SSR, descendant error inside a boundary during SSG, uncontained error during SSR
- **Pass-Criteria**: SSR SHALL return HTTP 200 containing the fallback and the fully rendered remainder of the page; SSG SHALL abort generation surfacing the original exception; an uncontained SSR error SHALL fail the request.

#### Scenario: Traced requirement 005 holds
- **WHEN** a boundary descendant raises under SSR and under SSG, and an error escapes all boundaries under SSR
- **THEN** SSR SHALL serve 200 with fallback plus full page, SSG SHALL fail with the original error, and the uncontained SSR error SHALL fail the request

### Requirement: RouterView implicit boundary verification [TEST-ERR-006]

- **Traces**: `REQ-ERR-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user` — leaf page error with mounted layout ancestors, app-declared boundary inside the page, navigation and same-route re-click from error state
- **Pass-Criteria**: Ancestor levels SHALL remain mounted and interactive with the failed leaf rendering empty; an app-declared inner boundary SHALL engage before the implicit boundary; navigation from error state SHALL re-attempt the level's render.

#### Scenario: Traced requirement 006 holds
- **WHEN** a routed leaf raises, an inner app boundary guards the page, and the user navigates away and back to the same route
- **THEN** layouts SHALL stay mounted, the inner boundary SHALL engage first, and the errored level SHALL retry on navigation

### Requirement: Hydration auto-retry verification [TEST-ERR-007]

- **Traces**: `REQ-ERR-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user` — SSR fallback marker present with client-side recovery, SSR fallback marker present with persisting client failure, SSR output without the marker
- **Pass-Criteria**: With the marker, exactly one automatic retry SHALL be scheduled after hydration; on success the children SHALL replace the fallback; on failure the boundary SHALL settle into the fallback; without the marker no retry SHALL be scheduled.

#### Scenario: Traced requirement 007 holds
- **WHEN** hydrating boundaries whose SSR output carries the fallback marker and whose children then succeed or fail again
- **THEN** exactly one retry SHALL run, succeeding children SHALL replace the fallback, and failing retries SHALL settle back into the fallback

### Requirement: WebComPyException bypass verification [TEST-ERR-008]

- **Traces**: `REQ-ERR-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api` — duplicate `repeat()` keys inside a boundary with `on_error`, framework validation error under an `on_error_captured` hook
- **Pass-Criteria**: The `WebComPyException` SHALL propagate to the caller unchanged; no boundary fallback SHALL render; boundary `on_error` and `on_error_captured` hooks SHALL record zero invocations for the error.

#### Scenario: Traced requirement 008 holds
- **WHEN** a `repeat()` key function returns the same key for two items inside an `ErrorBoundary`
- **THEN** the `WebComPyException` SHALL reach the caller with no fallback rendered and no hook or callback invoked
