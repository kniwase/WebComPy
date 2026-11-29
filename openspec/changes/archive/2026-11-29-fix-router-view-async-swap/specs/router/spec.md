# Spec Delta

## MODIFIED Requirements

### Requirement: In-flight route renders shall be invalidated by newer navigation
During a client-side navigation that mounts a new route component at a `RouterView`'s depth (including async components whose setup awaits network or resource I/O), `RouterView` SHALL keep the currently mounted outgoing route component and its DOM nodes intact and visible while rendering the incoming candidate component off-DOM in an isolated staging container (preventing partial mounts and preventing false adoption of outgoing SSR-prerendered DOM nodes).

`RouterView._on_match_changed()` SHALL track a per-view navigation generation, incrementing it for every match change, and SHALL track the active in-flight render task so that a superseding navigation (or view destruction) cancels the stale task immediately. Once the candidate's awaited `_render()` completes and its generation matches the latest navigation generation, `RouterView` SHALL atomically tear down the outgoing component, attach and position the new component's DOM nodes into the live parent, re-index children, and dispatch deferred `on_after_rendering` callbacks. If a newer navigation superseded or cancelled the awaited render (or if an intermediate navigation returned to the still-mounted identity before committing), the stale staging subtree SHALL be destroyed without touching the live DOM, `CancelledError` SHALL be handled cleanly without leaking to callers, and no deferred `on_after_rendering` callbacks or DOM positioning from the stale render SHALL commit. The deferred-rendering scope (`start_defer_after_rendering()` / `end_defer_after_rendering()`) SHALL always remain balanced even when the awaited render raises or is cancelled. When a navigation resolves to no component at the view's depth (`match is None` without a default fallback or `depth >= len(match.chain)`), `RouterView` SHALL tear down the outgoing component immediately.

#### Scenario: Outgoing route DOM stays visible without blank frames during async route load
- **GIVEN** the user is viewing route `/a` rendered in `RouterView`
- **WHEN** the user navigates to `/b` whose component setup awaits an asynchronous resource load
- **THEN** while `/b`'s setup is awaiting, `/a`'s DOM nodes SHALL remain attached and visible (no empty view frame)
- **AND** once `/b` completes off-DOM rendering, `/a` SHALL be destroyed and `/b`'s DOM nodes SHALL replace `/a` in the same turn

#### Scenario: Outgoing SSR-prerendered DOM nodes are not falsely adopted during staging
- **GIVEN** the current route `/a` was hydrated from SSR HTML containing elements marked as prerendered DOM nodes
- **WHEN** the user navigates client-side to `/b` with matching outer tag structure (such as `<div class="docs-page">`)
- **THEN** `/b`'s off-DOM staging render SHALL create fresh nodes for `/b` without mutating or adopting `/a`'s live SSR-prerendered nodes before `/a` is removed

#### Scenario: Rapid navigation during an async route render
- **WHEN** navigating from A to B where B's render is slow (async setup), then navigating from B to C while B's render is still awaiting
- **THEN** B's in-flight render task SHALL be cancelled and B's unmounted staging subtree SHALL be disposed cleanly
- **AND** B's stale render SHALL NOT commit DOM positioning or deferred `on_after_rendering` callbacks after C has committed
- **AND** the defer scope SHALL be balanced (depth returns to its pre-navigation value) and callers such as signal dispatchers or `asyncio.gather` SHALL NOT receive an unhandled `CancelledError`

#### Scenario: Navigating back to still-mounted route before async render commits preserves mounted instance
- **GIVEN** route A is mounted and navigation to slow async route B starts off-DOM staging
- **WHEN** navigation returns to route A (same route identity) before B finishes rendering
- **THEN** B's in-flight staging render SHALL be cancelled
- **AND** the already-mounted instance of route A SHALL remain mounted without redundant teardown or remount
