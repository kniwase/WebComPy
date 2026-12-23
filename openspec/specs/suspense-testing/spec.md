# suspense-testing Specification

## Purpose

Verification specification for `suspense`: each requirement traces exactly one `REQ-SUSPENSE-*` requirement to deterministic pass criteria. TEST-SUSPENSE-001 to TEST-SUSPENSE-008 are tier-1: CPython tests with fake ports and the fake async scheduler, with the live-client flag set for browser-path cases, and no browser or network. TEST-SUSPENSE-009 is tier-2 because hydration adoption of prerendered DOM requires the Direct Pyodide browser harness. Timeout cases are driven by fake-scheduler completion of the timeout path, with no elapsed-time assertion.

## Requirements

### Requirement: DynamicElement classification verification [TEST-SUSPENSE-001]

- **Traces**: `REQ-SUSPENSE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DynamicElement` classification, deferred construction call counts, explicit `error_fallback` + `timeout` retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a constructed `Suspense` is a `DynamicElement` instance, `children` and `fallback` call counts are `0` after construction, and explicit `error_fallback` and `timeout` values govern the subsequent render outcome.

#### Scenario: Traced requirement 001 holds

- **WHEN** a `Suspense` is constructed with counting callables and explicit optional values
- **THEN** classification, zero call counts, and the configured optional values SHALL match expectations exactly

### Requirement: Lazy children verification [TEST-SUSPENSE-002]

- **Traces**: `REQ-SUSPENSE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; zero construction invocations, render-time `children` invocation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: both call counts are `0` after construction, and `children` is invoked only when the boundary renders its content.

#### Scenario: Traced requirement 002 holds

- **WHEN** counting `fallback` and `children` callables are passed at construction and the boundary is then rendered
- **THEN** construction SHALL record zero invocations and render SHALL invoke `children` for the boundary content

### Requirement: SSR/SSG await verification [TEST-SUSPENSE-003]

- **Traces**: `REQ-SUSPENSE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; SSR resolved children + transfer data, SSR timeout fallback + warning + probe disposal, isolated child `provide()` scope
- **Pass-Criteria**: The traced behavior SHALL hold exactly: resolved setups yield HTML with children, no fallback, and transfer-available data; on fake-scheduler timeout completion with setup pending, output is the fallback, one warning is logged, and the probe is destroyed; a child `provide()` leaves the sibling at its default, pre-boundary scope restored.

#### Scenario: Traced requirement 003 holds

- **WHEN** server rendering runs with resolved setups, with setup pending at fake-scheduler timeout completion, and with a providing child followed by a sibling requesting the key with a default
- **THEN** HTML content, fallback presence, warning count, probe destruction, sibling value, and restored scope SHALL match expectations exactly

### Requirement: Browser fallback-then-swap verification [TEST-SUSPENSE-004]

- **Traces**: `REQ-SUSPENSE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; unresolved browser fallback + deferred task, sync direct render without fallback, post-drain swap + scope restoration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with unresolved setup the fallback is in the DOM and one deferred resolution is registered with the fake scheduler; with no unresolved setup the children render with no fallback; draining the fake scheduler on completion replaces the fallback with the resolved children and restores the pre-boundary scope.

#### Scenario: Traced requirement 004 holds

- **WHEN** live-client rendering runs with unresolved setup and with synchronous children, and the fake scheduler is drained for the pending case
- **THEN** DOM content, scheduler registrations, the swap result, and the restored scope SHALL match expectations exactly

### Requirement: Error fallback verification [TEST-SUSPENSE-005]

- **Traces**: `REQ-SUSPENSE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `error_fallback` server inline + browser swap, missing `error_fallback` server propagation + sibling abort, browser deferred error routing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `error_fallback`, its content replaces the fallback (server inline; browser DOM swap), pending state is cleared, and no resolution task remains; without it, server propagation stops siblings, and browser deferred resolution routes the exception to error handling with a log.

#### Scenario: Traced requirement 005 holds

- **WHEN** async setup raises with and without `error_fallback`, in server rendering and in live-client deferred resolution, with a following sibling in the server case
- **THEN** rendered error content, task-registry emptiness, propagated exception identity, sibling absence, and error-routing records SHALL match expectations exactly

### Requirement: Sequential siblings verification [TEST-SUSPENSE-006]

- **Traces**: `REQ-SUSPENSE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; strict sibling boundary sequence, parent-last continuation, intra-boundary concurrent setup start
- **Pass-Criteria**: The traced behavior SHALL hold exactly: recorded start and finish events show each sibling boundary finishing before the next sibling starts, the parent continuing only after all finish, and setups of one boundary overlapping concurrently.

#### Scenario: Traced requirement 006 holds

- **WHEN** three sibling boundaries each contain pending setups whose start and finish events are recorded
- **THEN** the event order SHALL show strict sibling sequencing, parent continuation last, and concurrent starts within one boundary

### Requirement: Resolving-key coordination verification [TEST-SUSPENSE-007]

- **Traces**: `REQ-SUSPENSE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `webcompy.di` key import, key `True` boundary-owned resolution, key absent/`False` child self-resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the key imports from `webcompy.di`; with the key `True` the child records no self-await and the boundary resolves its setup; with the key absent or `False` the child awaits its setup directly, the resolved template renders, and pending state is cleared.

#### Scenario: Traced requirement 007 holds

- **WHEN** a child with pending setup renders with the key `True`, absent, and `False`
- **THEN** who awaits the setup, the rendered template, and the cleared pending state SHALL match expectations exactly for each case

### Requirement: suspense() generator verification [TEST-SUSPENSE-008]

- **Traces**: `REQ-SUSPENSE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `webcompy.elements` exports, default `error_fallback`/`timeout`, explicit optional overrides, direct class construction
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `suspense` and `Suspense` both import from `webcompy.elements`; `suspense(fallback=..., children=...)` returns a `Suspense` with `error_fallback` `None` and `timeout` `10.0` by signature default, explicit values are retained, and direct `Suspense(` construction succeeds.

#### Scenario: Traced requirement 008 holds

- **WHEN** both names are imported, `suspense()` is called with default and explicit optional values, and `Suspense` is constructed directly
- **THEN** return types, signature defaults, and retained values SHALL match expectations exactly

### Requirement: Hydration resolved-data verification [TEST-SUSPENSE-009]

- **Traces**: `REQ-SUSPENSE-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; all-resolved SSR node retention, bare-id/missing-entry fallback + probe reuse, probe `provide()` scope restoration, cancelled/timed-out probe disposal, provisional fallback transfer IDs
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all-resolved keeps SSR nodes, no fallback, one hydration render; bare-match-only or missing entries hydrate fallback with render-scoped probe-reusing resolution; probe `provide()` restores pre-probe scope; cancelled/timed-out cases destroy probe once, fallback kept; fallbacks provisional, ordinals unchanged.

#### Scenario: Traced requirement 009 holds

- **WHEN** hydration runs in the browser harness with all-resolved, bare-match-only, and missing-entry payloads, and deferred resolution is cancelled, timed out via fake-scheduler completion, and completed, across hydration, browser, and server fallbacks
- **THEN** node identity, fallback presence, scheduled-task count and scope, probe-child identity, scope restoration, destruction records, and ordinal values SHALL match expectations exactly
