# Router Testing

## Purpose

Verification specification covering decorator-based routing, `SubRouter`, lazy compilation, and verb-named router hook requirements in `router` and `router-hooks` with concrete boundary classes and environment-independent pass criteria.

## Requirements

### Requirement: Dual API Coexistence Verification

- **Traces**: `router` — Dual Official Route Registration APIs with Unified `RouterPage` IR
- **Tier**: `unit`
- **Boundary-Classes**: table-only `Router`, decorator-only `Router`, mixed table + decorator + `SubRouter` registration order
- **Pass-Criteria**: Compiled `__routes__` and `__chains__` contain all routes in registration order; navigation via `FakeHistoryPort` resolves both table-registered and decorator-registered pages identically.

#### Scenario: Mixed table and decorator routes resolve cleanly

- **WHEN** a `Router` combines a constructor `RouterPage`, `@router.page`, and `router.include_router(sub)`
- **THEN** all routes SHALL match and render their expected components without error

### Requirement: Lazy Compilation & Subclass Setter Verification

- **Traces**: `router` — Lazy Route Compilation and Subclass-Compatible Properties
- **Tier**: `unit`
- **Boundary-Classes**: post-`WebComPyApp` route registration, repeated property reads without recompilation when `_dirty == False`, `Router` subclass directly assigning `self.__routes__ = []` / `__chains__` / `__route_variants__` / `__pages__`
- **Pass-Criteria**: `app.routes` reflects routes added after `WebComPyApp(router=router)`; subclass direct assignments succeed without `AttributeError`; existing `tests/test_plugin_system.py` passes unchanged.

#### Scenario: Dynamic `app.routes` and subclass setter compatibility

- **WHEN** `@router.page("/late")` is called after `WebComPyApp(router=router)` and a `Router` subclass assigns `self.__routes__ = []`
- **THEN** `app.routes` SHALL include `"/late"` and the subclass assignment SHALL succeed

### Requirement: `@page`, `add_page`, and `add_lazy_page` Contract Verification

- **Traces**: `router` — `@page`, `add_page`, and `add_lazy_page` Registration Contract
- **Tier**: `unit`
- **Boundary-Classes**: raw sync function, raw async function, pre-decorated `ComponentGenerator` (no double-wrap), pre-decorated `ComponentGenerator` with conflicting `custom_element_name` or `display` (error), `add_lazy_page` with `resources`
- **Pass-Criteria**: Decorated functions return `ComponentGenerator` supporting `.scoped_style`; pre-decorated components keep their original identity; conflicting kwargs raise `WebComPyRouterException` without mutating `_pages`; `add_lazy_page` produces a `LazyComponentGenerator`.

#### Scenario: Double-wrap prevention and conflicting option rejection

- **WHEN** a pre-decorated `ComponentGenerator` is registered with and without conflicting `custom_element_name`/`display`
- **THEN** the valid registration SHALL return the identical `ComponentGenerator` and the conflicting registration SHALL raise `WebComPyRouterException`

### Requirement: Static Type Contract & Invariance Verification

- **Traces**: `router` — Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility
- **Tier**: `typecheck`
- **Boundary-Classes**: valid sync/async `ComponentContext[RouterContext]`, valid `create_typed_route()` concrete `ComponentGenerator` passed to `add_page` / `SubRouter(layout=...)` / `include_router(layout=...)`, bare and parameterized `@sub.layout` / `@router.not_found`; invalid `ComponentContext[None]`, zero-arg function, `ComponentContext[int]`
- **Pass-Criteria**: `uv run pyright` reports 0 errors on all valid fixtures and reports at least 1 type error on each of the 3 invalid fixtures.

#### Scenario: Pyright enforces strict RouterContext signature and invariance

- **WHEN** `uv run pyright` runs against valid and invalid route decorator fixtures
- **THEN** valid fixtures SHALL pass with 0 errors and all 3 invalid fixtures SHALL fail type checking

### Requirement: Path-Derived Custom Element Naming & Collision Isolation

- **Traces**: `router` — Path-Derived Custom Element Naming and Cross-Module Function Name Isolation
- **Tier**: `unit`
- **Boundary-Classes**: `"/"` -> `"home-page"`, `""` -> `"home-page"`, `"/user/status"` -> `"user-status-page"`, `"/users/{id}"` -> `"users-id-page"`, `"/users/{userId}"` -> `"users-user-id-page"`, `"/404"` -> `"page-404"`, `"/2026/news"` -> `"page-2026-news"`, `@sub.layout` with `prefix="/docs"` -> `"docs-layout"`, `@sub.layout` with `prefix=""` -> `"root-layout"`, `@router.not_found` -> `"not-found-page"`, two `SubRouter`s both defining `def index(...)`, colliding paths `/users/id` and `/users/{id}`
- **Pass-Criteria**: Every derived tag matches the decision table and `^[a-z][a-z0-9._-]*$` with a hyphen; duplicate `def index` across distinct prefixes registers cleanly; genuine tag collision raises an error mentioning `custom_element_name`.

#### Scenario: All path-derivation cases and cross-module `def index` pass

- **WHEN** each boundary path and two distinct-prefix `def index` functions are registered
- **THEN** derived tags SHALL match the decision table and genuine tag collisions SHALL fail fast with guidance

### Requirement: `SubRouter` Two-Mode Expansion Verification

- **Traces**: `router` — `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix)
- **Tier**: `unit`
- **Boundary-Classes**: `SubRouter` with `@sub.layout` (bare & parameterized) producing nested 2-level `ChainEntry`, `SubRouter` with `layout=None` producing flat 1-level prefixed `ChainEntry`
- **Pass-Criteria**: Layout mode generates a parent `RouterPage` with `children` and preserves the layout instance across sibling navigations; flat mode generates 1-level prefixed routes.

#### Scenario: Nested layout mode vs flat prefix mode chains

- **WHEN** a layout `SubRouter` and a flat `SubRouter` are included on a `Router`
- **THEN** `__chains__` SHALL contain a 2-level chain for the layout group and a 1-level chain for the flat group

### Requirement: Group Inheritance, Include-Time Overrides & Cycle Rejection

- **Traces**: `router` — `SubRouter` Group Default Inheritance, Include-Time Overrides, and Recursive Nesting
- **Tier**: `unit`
- **Boundary-Classes**: `prerender` inheritance and child override, `meta` / `path_params` shallow merge (child precedence), `resources` deduplicated merge, `include_router(..., prefix=..., layout=..., prerender=...)` overrides, 3-level nested `SubRouter`, self-inclusion (`sub.include_router(sub)`), 2-node cycle (`a -> b -> a`)
- **Pass-Criteria**: All inherited and overridden fields resolve with child > include-override > group-default precedence; self-inclusion and cycles raise `WebComPyRouterException`.

#### Scenario: Multi-level nesting, overrides, and cycle detection

- **WHEN** nested `SubRouter`s apply group defaults and include-time overrides, and cyclic inclusion is attempted
- **THEN** nested paths and metadata SHALL resolve accurately and cyclic inclusion SHALL raise `WebComPyRouterException`

### Requirement: `@router.not_found` Verification

- **Traces**: `router` — `@router.not_found` Fallback Registration
- **Tier**: `unit`
- **Boundary-Classes**: bare `@router.not_found`, parameterized `@router.not_found(custom_element_name="custom-404")`, pre-decorated `ComponentGenerator`
- **Pass-Criteria**: Unmatched paths render the registered fallback component; default tag is `"not-found-page"`.

#### Scenario: Fallback renders on unmatched route

- **WHEN** navigation targets `"/does-not-exist"` on a `Router` with `@router.not_found`
- **THEN** the fallback component SHALL render with tag `"not-found-page"` (or the explicit custom tag)

### Requirement: SSR & Request-Clone Route Preservation

- **Traces**: `router` — Request-Scoped Router Clones Preserve Dynamically Registered Routes
- **Tier**: `integration`
- **Boundary-Classes**: `ServerRenderContext` rendering decorator-registered root route, nested `SubRouter` layout + child route, and `@router.not_found` route, with mandatory `ctx.dispose()` in `finally`
- **Pass-Criteria**: Rendered HTML contains the expected custom element tags and text; no active render context leaks to subsequent tests.

#### Scenario: SSR renders decorator and SubRouter routes cleanly with disposal

- **WHEN** `ServerRenderContext` renders routes registered via `@router.page` and `SubRouter` and calls `ctx.dispose()` in `finally`
- **THEN** SSR HTML SHALL match expected output and subsequent test suites SHALL run with zero context leakage

### Requirement: SSG / Prebuild Variant & Prerender Compatibility

- **Traces**: `router` — `webcompy-cli` SSG and Prebuild Compatibility
- **Tier**: `integration`
- **Boundary-Classes**: `router.__route_variants__` expansion of `SubRouter` dynamic `path_params`, `router.get_route_prerender(i)` with group-inherited `prerender=True`/`False`, `router.preload_lazy_routes()` on `add_lazy_page`
- **Pass-Criteria**: Expanded variants, prerender booleans, and lazy preload results match equivalent dictionary-table definitions identically.

#### Scenario: Route variants and prerender flags match CLI expectations

- **WHEN** `SubRouter` registers dynamic `path_params` and `prerender` defaults
- **THEN** `__route_variants__` and `get_route_prerender()` SHALL return exact expected values for `webcompy-cli`

### Requirement: Verb-Named Hook Registration Verification

- **Traces**: `router-hooks` — Verb-Named Hook Registration Methods on `Router`
- **Tier**: `unit`
- **Boundary-Classes**: `@router.add_before_change_hook` (decorator & direct call, redirect & cancel), `@router.add_after_change_hook`, `@router.add_route_error_hook`, interleaved ordering with direct `.append(...)`
- **Pass-Criteria**: Each method returns the original callable, preserves exact FIFO execution order, executes redirects/cancellations/after-hooks/error-hooks identically to list registration.

#### Scenario: Decorator and direct verb hook calls fire in FIFO order

- **WHEN** hooks are registered via decorators, direct calls, and list `.append()`
- **THEN** all hooks SHALL execute in exact registration order and return their original callable

### Requirement: Request-Clone Hook Inheritance & Isolation

- **Traces**: `router-hooks` — Request-Scoped Clones Inherit Verb-Registered Hooks
- **Tier**: `unit`
- **Boundary-Classes**: `_clone_for_request()` inheriting verb-registered before/after/error hooks; mutating clone hook list without affecting parent `Router`
- **Pass-Criteria**: Cloned router invokes all inherited hooks; appending to clone's hook list leaves parent `Router` lists unmodified.

#### Scenario: Cloned router isolates hook mutations

- **WHEN** a hook is added to `router` via `add_before_change_hook`, cloned via `_clone_for_request()`, and another hook is appended on the clone
- **THEN** the clone SHALL execute both hooks while the parent `router` SHALL retain only the original hook

### Requirement: End-to-End Multi-Module App Routing Flow

- **Traces**: `router` — Dual Official Route Registration APIs with Unified `RouterPage` IR; `router` — Lazy Route Compilation and Subclass-Compatible Properties; `router` — Path-Derived Custom Element Naming and Cross-Module Function Name Isolation; `router` — `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix); `router` — `@router.not_found` Fallback Registration; `router-hooks` — Verb-Named Hook Registration Methods on `Router`
- **Tier**: `integration`
- **Boundary-Classes**: `WebComPyApp` combining root `@router.page`, layout `SubRouter`, flat `SubRouter`, `@router.not_found`, and `@router.add_before_change_hook` redirect guard across sequential navigations
- **Pass-Criteria**: Navigating `/` -> `/docs/intro` -> `/docs/guide` (layout preserved) -> `/admin` (redirected to `/login` by guard) -> `/unknown` (`not-found-page`) succeeds cleanly in both client (`TestRenderer` + `FakeHistoryPort`) and SSR (`ServerRenderContext` with `dispose()`).

#### Scenario: Full multi-module navigation lifecycle

- **WHEN** an app executes sequential navigations across root, nested layout, guarded redirect, and unmatched routes
- **THEN** every transition SHALL render the expected component chain and update history state accurately
