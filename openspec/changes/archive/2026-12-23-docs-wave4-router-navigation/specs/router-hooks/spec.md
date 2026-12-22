# Spec Delta

## ADDED Requirements

### Requirement: The router shall support navigation guard callbacks [REQ-RHOOKS-001]

- **Boundary**: `api`

`Router.before_route_change`, `after_route_change`, and `on_route_error` SHALL be instance lists open to `append(...)`. A guard SHALL receive `(from_path, to_path)`; returning `False` SHALL cancel navigation and stop later guards. Returning `True` or `None` SHALL allow it.

#### Scenario: [API] Authentication guard cancels navigation

- **WHEN** a plugin appends `guard(from_path, to_path)` to `router.before_route_change` and it returns `False` for `/admin/`
- **THEN** the navigation SHALL be cancelled
- **AND** `after_route_change` callbacks SHALL NOT fire

#### Scenario: [API] Multiple guards run in order

- **WHEN** `router.before_route_change` contains `[guard_a, guard_b]` and `guard_a` returns `False`
- **THEN** `guard_b` SHALL NOT be called
- **AND** the navigation SHALL be cancelled

#### Scenario: [API] All guards pass

- **WHEN** `router.before_route_change` contains `[guard_a, guard_b]` and both return `True` or `None`
- **THEN** the navigation SHALL proceed, the URL SHALL update, and `after_route_change` callbacks SHALL fire

### Requirement: The router shall support after-navigation callbacks [REQ-RHOOKS-002]

- **Boundary**: `api`

`Router.after_route_change` SHALL hold callbacks invoked in registration order with the committed target path after a successful navigation. A cancelled or superseded navigation SHALL NOT invoke them for its original target.

#### Scenario: [API] Analytics page view tracking

- **WHEN** a plugin appends `track_page_view(path)` to `router.after_route_change` and the user navigates to `/about`
- **THEN** `track_page_view` SHALL be called with `"/about/"` after the route resolves
- **AND** it SHALL NOT be called if a guard cancelled the navigation

#### Scenario: [API] Multiple after-navigation callbacks

- **WHEN** `router.after_route_change` contains multiple callbacks and navigation succeeds
- **THEN** all callbacks SHALL be called in registration order, each with the new path

### Requirement: The router shall support error callbacks [REQ-RHOOKS-003]

- **Boundary**: `api`

`Router.on_route_error` SHALL hold handlers receiving the raised exception. A handler returning `True` SHALL suppress the exception; `False` or `None` SHALL leave it to propagate. Handlers SHALL run in order until one returns `True`.

#### Scenario: [API] Handling a routing error

- **WHEN** route resolution raises `WebComPyRouterException` and an `on_route_error` handler returns `True`
- **THEN** the handler SHALL be called with the exception and the exception SHALL be suppressed

#### Scenario: [API] Error handler does not suppress

- **WHEN** route resolution raises `WebComPyRouterException` and every handler returns `False` or `None`
- **THEN** the exception SHALL propagate

### Requirement: Router hooks shall dispatch synchronously [REQ-RHOOKS-004]

- **Boundary**: `api`

When every guard returns a non-awaitable result, navigation SHALL complete synchronously: guards, URL update, route signal change, and after callbacks SHALL finish before the navigation call returns. An awaitable guard result SHALL defer completion until it resolves.

#### Scenario: [API] Sync fast-path remains synchronous

- **WHEN** all guards are synchronous and allow the navigation
- **THEN** the URL update, signal change, and `after_route_change` callbacks SHALL complete before the navigation call returns

#### Scenario: [API] Async guard defers completion

- **WHEN** a `before_route_change` guard returns an awaitable
- **THEN** the navigation SHALL NOT apply until the awaitable resolves
- **AND** `after_route_change` callbacks SHALL fire after resolution only if the navigation was allowed

### Requirement: Router hooks shall be compatible with both hash and history modes [REQ-RHOOKS-005]

- **Boundary**: `api`

Hooks SHALL run for both `"hash"` and `"history"` modes. Guards and after callbacks SHALL receive app-internal normalized paths in both modes: hash prefix and base URL stripped, and a trailing slash appended to a non-empty pathname.

#### Scenario: [API] Guard in hash mode

- **WHEN** a `"hash"` mode router with a guard navigates to `/admin`
- **THEN** the guard SHALL receive `"/admin/"` without a hash prefix, identically to `"history"` mode

### Requirement: Router hooks shall be accessible to plugins during initialization [REQ-RHOOKS-006]

- **Boundary**: `api`

`app.router` SHALL expose the configured `Router` before plugin initialization runs during `WebComPyApp` construction. A plugin SHALL be able to append hooks to that router during init, and those hooks SHALL apply to every later navigation.

#### Scenario: [API] Auth plugin registers guard

- **WHEN** a plugin's `on_app_init(app)` appends `auth_guard` to `app.router.before_route_change`
- **THEN** the guard SHALL be active for every later navigation and persist for the application's lifetime

### Requirement: Request-scoped router clones shall inherit hook registrations [REQ-RHOOKS-007]

- **Boundary**: `contract`

Each render context SHALL receive a request-scoped router clone whose three hook lists copy the source router's registrations at clone time. Hooks registered before cloning SHALL run on clone navigation. Appending to a clone's lists SHALL NOT mutate the source lists, and vice versa.

#### Scenario: [Contract] Guard registered on app.router fires on injected router navigation

- **WHEN** a plugin appends a guard to `app.router.before_route_change` before a render context is created and navigation runs on its injected clone
- **THEN** the guard SHALL be called with the current and target paths
- **AND** appending to the clone afterwards SHALL NOT mutate the source router's lists

### Requirement: Guards shall support redirect results [REQ-RHOOKS-008]

- **Boundary**: `api`

A guard MAY return a string path to redirect. The router SHALL cancel the original navigation, re-run the full guard chain for that target, and commit the redirect by replacing the history entry. A chain exceeding 10 redirects SHALL raise `WebComPyRouterException` to error handlers.

#### Scenario: [API] Login redirect

- **WHEN** a guard returns `"/login"` for a navigation to `/admin`
- **THEN** the `/admin` navigation SHALL be cancelled and a `/login` navigation SHALL run the full guard chain
- **AND** the history entry SHALL be replaced, not pushed

#### Scenario: [API] Redirect loop protection

- **WHEN** guards redirect `/a` to `/b` and back repeatedly
- **THEN** the router SHALL raise `WebComPyRouterException` via `on_route_error` once the depth exceeds 10

### Requirement: Concurrent async navigations shall resolve latest-wins [REQ-RHOOKS-009]

- **Boundary**: `contract`

Each navigation attempt SHALL carry a monotonic token. When a newer navigation starts, a pending earlier async chain SHALL be superseded: on resume it SHALL NOT update the URL or route signal and SHALL NOT fire after callbacks. Already-running guard code SHALL finish; only its effects are dropped.

#### Scenario: [Contract] Rapid double navigation

- **GIVEN** navigation A to `/slow` is pending on an async guard
- **WHEN** navigation B to `/fast` starts and completes, then A's guard resolves as allowed
- **THEN** the current route SHALL remain `/fast` and A's `after_route_change` callbacks SHALL NOT fire

### Requirement: Guard exceptions shall cancel the navigation and route to on_route_error [REQ-RHOOKS-010]

- **Boundary**: `api`

A guard that raises, synchronously or after awaiting, SHALL cancel navigation and pass the exception to `on_route_error` handlers. A handler returning `True` SHALL suppress it. Otherwise a synchronous raise SHALL propagate, and an awaited raise SHALL be logged without applying navigation.

#### Scenario: [API] Async guard failure

- **WHEN** an awaited guard raises `RuntimeError`
- **THEN** the navigation SHALL NOT apply and `on_route_error` handlers SHALL receive the exception

### Requirement: The router shall own browser URL updates after guards pass [REQ-RHOOKS-011]

- **Boundary**: `contract`

After guards allow navigation, the router SHALL push the URL for a normal navigation to a changed path and replace it for a redirect. Cancelled or superseded navigations SHALL NOT write the URL. Programmatic navigation SHALL write it identically to link navigation. Browser history traversal SHALL NOT run guards or write the URL.

#### Scenario: [Contract] Cancelled navigation leaves address bar unchanged

- **WHEN** a guard cancels a navigation to `/admin`
- **THEN** the browser address bar SHALL remain on the current URL

#### Scenario: [Contract] Programmatic navigation updates address bar

- **WHEN** app code navigates to `/about` programmatically and guards pass
- **THEN** the browser address bar SHALL show the `/about` URL

### Requirement: Verb-Named Hook Registration Methods on `Router` [REQ-RHOOKS-012]

- **Boundary**: `api`

`Router` SHALL provide `add_before_change_hook`, `add_after_change_hook`, and `add_route_error_hook`. Each SHALL append to the matching public list, return the passed callable unchanged, and work as a decorator or direct call, interleaved in order with direct `append(...)`.

#### Scenario: [API] Decorator and direct-call hook registration execute in registration order

- **WHEN** `@router.add_before_change_hook` registers `guard_a`, `router.add_before_change_hook(guard_b)` registers `guard_b`, and `router.before_route_change.append(guard_c)` follows
- **THEN** `router.before_route_change` SHALL equal `[guard_a, guard_b, guard_c]`, each method SHALL return the exact callable passed, and navigation SHALL invoke all three sequentially

#### Scenario: [API] After-change and error hooks fire on navigation and guard failure

- **WHEN** callbacks are registered via `@router.add_after_change_hook` and `@router.add_route_error_hook`
- **THEN** successful navigation SHALL invoke the after-change callback with the committed path
- **AND** an exception raised inside a guard SHALL cancel navigation and invoke the route error hook

### Requirement: Request-Scoped Clones Inherit Verb-Registered Hooks [REQ-RHOOKS-013]

- **Boundary**: `contract`

Request-scoped clones SHALL inherit hooks registered through the three verb-named methods exactly as list-registered hooks. Clone navigation SHALL execute inherited and clone-added hooks in registration order. Appending through verb methods on a clone SHALL NOT mutate the source router's lists.

#### Scenario: [Contract] Cloned router executes verb-registered hooks in isolation

- **WHEN** a guard is registered via `@router.add_before_change_hook` and a request-scoped clone is created
- **THEN** navigation on the clone SHALL execute the guard, and appending an extra hook on the clone SHALL NOT mutate the source `router.before_route_change` list

## REMOVED Requirements

### Requirement: The router shall support navigation guard callbacks
**Reason**: Replaced by refreshed `REQ-RHOOKS-001` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RHOOKS-001` in ADDED Requirements above.

### Requirement: The router shall support after-navigation callbacks
**Reason**: Replaced by refreshed `REQ-RHOOKS-002` with a Boundary declaration, scenario prefixes, and normalized committed paths.
**Migration**: See `REQ-RHOOKS-002` in ADDED Requirements above.

### Requirement: The router shall support error callbacks
**Reason**: Replaced by refreshed `REQ-RHOOKS-003` with a Boundary declaration, scenario prefixes, and handler ordering stated once.
**Migration**: See `REQ-RHOOKS-003` in ADDED Requirements above.

### Requirement: Router hooks shall dispatch synchronously
**Reason**: Replaced by refreshed `REQ-RHOOKS-004` with a Boundary declaration, scenario prefixes, and no internal navigation method name.
**Migration**: See `REQ-RHOOKS-004` in ADDED Requirements above.

### Requirement: Router hooks shall be compatible with both hash and history modes
**Reason**: Replaced by refreshed `REQ-RHOOKS-005`; the stale hash-formatted guard argument is corrected to the verified normalized app-internal path.
**Migration**: See `REQ-RHOOKS-005` in ADDED Requirements above.

### Requirement: Router hooks shall be accessible to plugins during initialization
**Reason**: Replaced by refreshed `REQ-RHOOKS-006` with a Boundary declaration, scenario prefix, and construction-time plugin initialization wording.
**Migration**: See `REQ-RHOOKS-006` in ADDED Requirements above.

### Requirement: Request-scoped router clones shall inherit hook registrations
**Reason**: Replaced by refreshed `REQ-RHOOKS-007` with a Boundary declaration, scenario prefix, and no private clone method name.
**Migration**: See `REQ-RHOOKS-007` in ADDED Requirements above.

### Requirement: Guards shall support redirect results
**Reason**: Replaced by refreshed `REQ-RHOOKS-008` with a Boundary declaration, scenario prefixes, and the verified depth-exceeds-10 bound wording.
**Migration**: See `REQ-RHOOKS-008` in ADDED Requirements above.

### Requirement: Concurrent async navigations shall resolve latest-wins
**Reason**: Replaced by refreshed `REQ-RHOOKS-009` with a Boundary declaration, scenario prefix, and a body under 400 chars.
**Migration**: See `REQ-RHOOKS-009` in ADDED Requirements above.

### Requirement: Guard exceptions shall cancel the navigation and route to on_route_error
**Reason**: Replaced by refreshed `REQ-RHOOKS-010` with a Boundary declaration, scenario prefixes, and sync versus awaited raise outcomes split explicitly.
**Migration**: See `REQ-RHOOKS-010` in ADDED Requirements above.

### Requirement: The router shall own browser URL updates after guards pass
**Reason**: Replaced by refreshed `REQ-RHOOKS-011` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RHOOKS-011` in ADDED Requirements above.

### Requirement: Verb-Named Hook Registration Methods on `Router`
**Reason**: Replaced by refreshed `REQ-RHOOKS-012` with a Boundary declaration, scenario prefixes, and normalized after-callback paths.
**Migration**: See `REQ-RHOOKS-012` in ADDED Requirements above.

### Requirement: Request-Scoped Clones Inherit Verb-Registered Hooks
**Reason**: Replaced by refreshed `REQ-RHOOKS-013` with a Boundary declaration, scenario prefix, and no private clone method name.
**Migration**: See `REQ-RHOOKS-013` in ADDED Requirements above.
