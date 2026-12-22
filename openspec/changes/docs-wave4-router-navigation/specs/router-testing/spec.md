# Spec Delta

## ADDED Requirements

### Requirement: browser URL synchronization verification [TEST-ROUTER-001]

- **Traces**: `REQ-ROUTER-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; link click, popstate back/forward, programmatic navigation, guard cancel, guard redirect
- **Pass-Criteria**: The traced behavior SHALL hold exactly: click, back/forward, and programmatic navigation render the matched page with no full reload; a cancelled navigation leaves the URL unchanged; normal navigations push and redirects replace history entries; anchor `href` equals the expected encoded target.

#### Scenario: Traced requirement 001 holds

- **WHEN** click, back/forward, programmatic, cancelled, and redirected navigations are exercised in a browser document
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: hash and history mode verification [TEST-ROUTER-002]

- **Traces**: `REQ-ROUTER-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; `mode="hash"`, `mode="history"`, with and without `base_url`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `RouterLink` hrefs use `#/path` form in hash mode and clean `/path` form in history mode for identical target and query inputs, with `base_url` applied once in history mode.

#### Scenario: Traced requirement 002 holds

- **WHEN** identical links render under hash-mode and history-mode routers with a fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: path parameter capture verification [TEST-ROUTER-003]

- **Traces**: `REQ-ROUTER-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; single dynamic segment, multiple dynamic segments, link-side substitution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `/users/42` against `/users/{id}` yields `path_params` `{"id": "42"}`; a link with reactive `path_params` generates the substituted target path.

#### Scenario: Traced requirement 003 holds

- **WHEN** dynamic routes are matched and linked with concrete segment values
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: nested children path joining verification [TEST-ROUTER-004]

- **Traces**: `REQ-ROUTER-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; joined child path, empty-path index child, bare parent without index, flat pages
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `/docs/guide` yields chain `[DocsLayout, GuidePage]`; index child yields `[DocsLayout, DocsIndex]` at `/docs`; bare `/docs` without index yields the router default; flat pages yield single-level chains.

#### Scenario: Traced requirement 004 holds

- **WHEN** nested and flat page tables are matched at joined, index, bare-parent, and flat paths
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: route context information verification [TEST-ROUTER-005]

- **Traces**: `REQ-ROUTER-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; path, query, path_params, navigation state present together and absent
- **Pass-Criteria**: The traced behavior SHALL hold exactly: navigating to `/search?q=python&page=2` yields context `path` `/search`, `query` `{"q": "python", "page": "2"}`, empty `path_params`, and empty `params` state.

#### Scenario: Traced requirement 005 holds

- **WHEN** a component captures its router context after navigation to a query-bearing path
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ancestor path parameter accumulation verification [TEST-ROUTER-006]

- **Traces**: `REQ-ROUTER-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; two-level accumulation, name collision (child wins), shared navigation values
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `/users/42/docs/7` yields leaf `path_params` `{"uid": "42", "doc_id": "7"}`; on collision the child value wins; `path`, `query`, and `params` are equal at every level.

#### Scenario: Traced requirement 006 holds

- **WHEN** parent and leaf contexts are captured for a two-level parameterized match, including a colliding name case
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: navigation state passing verification [TEST-ROUTER-007]

- **Traces**: `REQ-ROUTER-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; JSON-serializable params, absent params, non-serializable params
- **Pass-Criteria**: The traced behavior SHALL hold exactly: link `params` are stored verbatim in history state and read back from the destination context `params`; absent params yield empty state; non-serializable params log a warning and store `None`.

#### Scenario: Traced requirement 007 holds

- **WHEN** navigations carry serializable, absent, and non-serializable params through a browser history
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: lazy route definition and resolution verification [TEST-ROUTER-008]

- **Traces**: `REQ-ROUTER-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; deferred import, missing colon, empty module/attribute, relative path, empty caller file, non-generator attribute
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the target module is absent from `sys.modules` before first use and present after render or preload; each malformed `import_path` raises `WebComPyRouterException` at call time; a non-generator attribute raises at resolution time.

#### Scenario: Traced requirement 008 holds

- **WHEN** lazy routes with valid and malformed import paths are defined, preloaded, and navigated to using unique test modules
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: lazy auto-preload verification [TEST-ROUTER-009]

- **Traces**: `REQ-ROUTER-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; `preload=True`, `preload=False`, non-browser immediate preload, failing module
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `preload=True` lazy modules import after initial render via scheduled macro task in a live client and immediately otherwise; with `preload=False` imports wait for navigation; a failing module raises no app error, is skipped by later passes, and is retried on navigation.

#### Scenario: Traced requirement 009 holds

- **WHEN** routers with each preload setting render initially, preload in a non-browser context, and navigate to a failing lazy route
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: hover and focus preload verification [TEST-ROUTER-010]

- **Traces**: `REQ-ROUTER-010`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; mouseenter, focus, lazy target, eager target, declared resources, duplicate resources
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `mouseenter` and `focus` import the target lazy module; an eager target imports nothing; declared chain `resources` are passed deduplicated to `ResourcePort.preload` exactly once per preload trigger.

#### Scenario: Traced requirement 010 holds

- **WHEN** hover and focus events dispatch on links to lazy, eager, and resource-declaring routes in a browser document
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: active-state link styling verification [TEST-ROUTER-011]

- **Traces**: `REQ-ROUTER-011`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; prefix, boundary, trailing slash, root, exact, query, no-match, absent active_class
- **Pass-Criteria**: The traced behavior SHALL hold exactly: table cases produce the stated `class`/`aria-current` presence; navigation flips both links; SSR HTML has active attributes; no `active_class` yields neither attribute.

#### Scenario: Traced requirement 011 holds

- **WHEN** links are rendered and navigated across each table case in a browser document and via SSR
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: router view wrapper-free rendering verification [TEST-ROUTER-012]

- **Traces**: `REQ-ROUTER-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; browser render, server-generated HTML
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the rendered parent contains the matched component nodes directly with no wrapper element node; server HTML contains the route content with no router-view wrapper element.

#### Scenario: Traced requirement 012 holds

- **WHEN** a matched route renders in a browser document and via server HTML generation
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: chain level by depth verification [TEST-ROUTER-013]

- **Traces**: `REQ-ROUTER-013`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; depth 0, depth 1, depth equal to chain length, depth beyond chain, duplicate depth views
- **Pass-Criteria**: The traced behavior SHALL hold exactly: depth 0 renders chain level 0 and depth 1 renders level 1; a view at or beyond chain length renders nothing and raises nothing; two views at one depth render the same level.

#### Scenario: Traced requirement 013 holds

- **WHEN** nested layouts with views at depths 0, 1, and beyond the chain render a two-level match
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: chain level reuse and remount verification [TEST-ROUTER-014]

- **Traces**: `REQ-ROUTER-014`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; identical level, leaf param change, query change, ancestor param change
- **Pass-Criteria**: The traced behavior SHALL hold exactly: preserved levels keep instance identity and run no setup; changed levels and all deeper levels remount with setup run exactly once per level per navigation, per the identity table in `REQ-ROUTER-014`.

#### Scenario: Traced requirement 014 holds

- **WHEN** navigations change only a leaf, only the query, and only an ancestor param while setup counts are recorded
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: in-flight render invalidation verification [TEST-ROUTER-015]

- **Traces**: `REQ-ROUTER-015`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; pending setup, SSR outgoing DOM, superseding navigation, return to mounted route
- **Pass-Criteria**: The traced behavior SHALL hold exactly: while incoming setup awaits a test-controlled future, outgoing nodes remain attached; commit replaces them atomically; superseded renders commit nothing and propagate no `CancelledError`; return preserves the mounted instance.

#### Scenario: Traced requirement 015 holds

- **WHEN** navigation to a future-gated route is superseded, then repeated with a return to the mounted route
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: per-view match subscription verification [TEST-ROUTER-016]

- **Traces**: `REQ-ROUTER-016`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; two views subscribed, one view destroyed, surviving view updates
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after one view is destroyed, a match change updates only the surviving view (its render count increments by 1) and the destroyed view renders no further updates.

#### Scenario: Traced requirement 016 holds

- **WHEN** one of two subscribed views is destroyed and the current match changes via a fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: nested lazy, hook, and SSG integration verification [TEST-ROUTER-017]

- **Traces**: `REQ-ROUTER-017`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; lazy child, shared lazy generator, hook counts, nested SSG paths, dynamic parent variants
- **Pass-Criteria**: The traced behavior SHALL hold exactly: hover preload imports the lazy child module; sibling navigation fires each hook exactly once; SSG emits `/docs/` and `/docs/guide/`; dynamic parents expand to `/users/alice/docs/` and `/users/bob/docs/` in declaration order.

#### Scenario: Traced requirement 017 holds

- **WHEN** a nested lazy route is hovered, sibling navigation runs with counting hooks, and SSG generates the nested routes
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: unmatched route default verification [TEST-ROUTER-018]

- **Traces**: `REQ-ROUTER-018`
- **Tier**: `tier-3`
- **Boundary-Classes**: `end-user`; no default configured, default component configured
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an unmatched URL renders the exact text `Not Found` with no default, and renders the default component with current path and query context when one is configured.

#### Scenario: Traced requirement 018 holds

- **WHEN** an undefined path is matched with and without a configured default component
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: lazy generator delegation verification [TEST-ROUTER-019]

- **Traces**: `REQ-ROUTER-019`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; resolved lazy generator attribute delegation, scoped style read/write
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after resolution, lazy generator `scoped_style` reads equal the resolved generator values and writes set the resolved generator values; rendering through the lazy generator produces the resolved component output.

#### Scenario: Traced requirement 019 holds

- **WHEN** a lazy generator is resolved and its style storage is read and written before rendering
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: history port constructor verification [TEST-ROUTER-020]

- **Traces**: `REQ-ROUTER-020`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; injected fake history port, mode taken from port, push/replace recording
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a router constructed with a fake `HistoryPort` reports the port mode and records `push_url`/`replace_url`/`navigate` calls with normalized target paths on that fake port.

#### Scenario: Traced requirement 020 holds

- **WHEN** normal and redirected navigations commit through a recording fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: location class absence verification [TEST-ROUTER-021]

- **Traces**: `REQ-ROUTER-021`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; package import surface, port-provided path and state
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the router package exposes no `Location` attribute; current path, state, and navigation in exercised flows come from `HistoryPort` values and methods.

#### Scenario: Traced requirement 021 holds

- **WHEN** the router package is imported in a fresh interpreter and navigation runs on a fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: removed browser module absence verification [TEST-ROUTER-022]

- **Traces**: `REQ-ROUTER-022`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; installed package contents, fresh-interpreter router import, port-based services
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the installed package contains no removed browser directory; router modules import in a fresh interpreter; exercised navigation obtains history services from injected ports with no removed browser module loaded for the router.

#### Scenario: Traced requirement 022 holds

- **WHEN** package contents are listed and router imports plus a fake-port navigation run in a fresh interpreter
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: router DI composable verification [TEST-ROUTER-023]

- **Traces**: `REQ-ROUTER-023`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; router provided under `RouterKey`, no router provided
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use_router()` returns the identical instance provided under `RouterKey`; in a scope with no router it raises `InjectionError`.

#### Scenario: Traced requirement 023 holds

- **WHEN** `use_router()` is called inside scopes with and without a provided router
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: per-level error boundary verification [TEST-ROUTER-024]

- **Traces**: `REQ-ROUTER-024`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; leaf raises, preserved-identity retry, identity-change remount
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a raising leaf leaves ancestor instance identity and state unchanged and renders empty at that level; a preserved-identity navigation retries the level; an identity change mounts a fresh instance with no error fallback shown.

#### Scenario: Traced requirement 024 holds

- **WHEN** a level raises during render, then recovers via preserved-identity navigation, and separately remounts via param change
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: hydration prerendered content adoption verification [TEST-ROUTER-025]

- **Traces**: `REQ-ROUTER-025`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; synchronous route hydration, asynchronously-gated route hydration, loading indicator timing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: prerendered route nodes remain the same document nodes after hydration for sync and future-gated async routes; routed content is present in the document before the loading-indicator removal callback executes.

#### Scenario: Traced requirement 025 holds

- **WHEN** SSR pages with sync and async routes hydrate in a browser document with node identity recorded
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: hydration render completion verification [TEST-ROUTER-026]

- **Traces**: `REQ-ROUTER-026`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; adopted DOM interactivity, lifecycle hook counts during hydration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after hydration, a signal change updates the adopted DOM; `on_before_rendering` and `on_after_rendering` each fire exactly once for the hydration render.

#### Scenario: Traced requirement 026 holds

- **WHEN** an adopted hydrated page with counting lifecycle hooks receives a signal-driven interaction
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: per-route prerender override verification [TEST-ROUTER-027]

- **Traces**: `REQ-ROUTER-027`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; non-boolean values `"static"` and `1`, ancestor value, child override, unspecified chain
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"static"` and `1` each raise `WebComPyRouterException` at construction; `/admin` resolves `False`, `/admin/help` resolves `True`, and a chain with no explicit value resolves `None`.

#### Scenario: Traced requirement 027 holds

- **WHEN** routers are constructed with invalid and nested-valid `prerender` values and effective overrides are read per route
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: dual registration API coexistence verification [TEST-ROUTER-028]

- **Traces**: `REQ-ROUTER-028`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; table-only, decorator-only, mixed table plus decorator plus included SubRouter
- **Pass-Criteria**: The traced behavior SHALL hold exactly: table-only, decorator-only, and mixed routers compile to equal route and chain sequences for equivalent inputs, and the mixed router preserves registration order across all three sources.

#### Scenario: Traced requirement 028 holds

- **WHEN** equivalent routes are registered via each API style on separate routers with a fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: lazy compilation and subclass setter verification [TEST-ROUTER-029]

- **Traces**: `REQ-ROUTER-029`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; registration after app creation, repeated reads without mutation, subclass direct assignment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `app.routes` includes a route registered after `WebComPyApp(router=router)` creation; repeated `__routes__` reads without mutation return the identical cached list; subclass assignments to `__routes__`, `__chains__`, `__route_variants__`, and `__pages__` succeed.

#### Scenario: Traced requirement 029 holds

- **WHEN** a late route is registered after app creation, tables are read repeatedly, and a subclass assigns the four properties
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: page registration contract verification [TEST-ROUTER-030]

- **Traces**: `REQ-ROUTER-030`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; raw sync/async, pre-decorated, conflicting options, lazy page with resources
- **Pass-Criteria**: The traced behavior SHALL hold exactly: raw functions return a `ComponentGenerator` supporting `scoped_style`; pre-decorated input returns the identical object; conflicting options raise with route count unchanged; `add_lazy_page` resolves via preload.

#### Scenario: Traced requirement 030 holds

- **WHEN** raw, pre-decorated, conflicting, and lazy registrations run on both `Router` and `SubRouter`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: static typing and invariance verification [TEST-ROUTER-031]

- **Traces**: `REQ-ROUTER-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid sync/async signatures, typed-route generators, `None`/`int` context, zero-argument function
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `pyright` reports 0 errors for every valid fixture and at least 1 error for each invalid fixture (`ComponentContext[None]`, `ComponentContext[int]`, zero-arg).

#### Scenario: Traced requirement 031 holds

- **WHEN** `pyright` checks the valid and invalid decorator fixtures
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: path-derived element naming verification [TEST-ROUTER-032]

- **Traces**: `REQ-ROUTER-032`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; root, plain, dynamic, numeric paths; layout prefixes; not-found; duplicate names; collisions
- **Pass-Criteria**: The traced behavior SHALL hold exactly: derived tags equal the `REQ-ROUTER-032` table and match `^[a-z][a-z0-9._-]*$` with a hyphen; `def index` under `/docs` and `/blog` registers as `"docs-page"`/`"blog-page"`; colliding paths error naming `custom_element_name`.

#### Scenario: Traced requirement 032 holds

- **WHEN** each table path, both `def index` registrations, and the colliding pair are registered without explicit names
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: sub-router two-mode expansion verification [TEST-ROUTER-033]

- **Traces**: `REQ-ROUTER-033`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; bare layout, parameterized layout, layout-less flat group
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a layout group compiles to a 2-level chain with a parent page carrying `children`; a layout-less group compiles to 1-level chains at prefixed paths; bare and parameterized `layout` forms both register.

#### Scenario: Traced requirement 033 holds

- **WHEN** layout and flat `SubRouter` groups are included on one router and their chains are read
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: sub-router group inheritance and cycle rejection verification [TEST-ROUTER-034]

- **Traces**: `REQ-ROUTER-034`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; prerender/meta/path_params/resources merging, three-level nesting, self-inclusion, two-node cycle
- **Pass-Criteria**: The traced behavior SHALL hold exactly: inclusion resolves `/app/api/v2/items` (`prerender` `False` unless child `True`); meta child keys win; variant count equals the `path_params` product; resources parent-first deduplicated; self/cycle inclusion raises.

#### Scenario: Traced requirement 034 holds

- **WHEN** nested groups apply defaults and include-time overrides, then self and cyclic inclusions are attempted
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: not-found fallback registration verification [TEST-ROUTER-035]

- **Traces**: `REQ-ROUTER-035`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; bare decorator, parameterized decorator, pre-decorated generator, explicit custom name
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unmatched paths render the registered fallback; the default tag is `"not-found-page"` and an explicit `custom_element_name` replaces it; a pre-decorated generator is returned identical with no double-wrapping.

#### Scenario: Traced requirement 035 holds

- **WHEN** navigation targets an unmatched path under bare, parameterized, and explicit-name fallback registrations
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: request-clone route preservation verification [TEST-ROUTER-036]

- **Traces**: `REQ-ROUTER-036`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; decorator root route, nested SubRouter route, not-found fallback, clone mutation isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: per-request rendering of each registered path yields the same custom element tags and text as root-router rendering; registering an extra route on the clone leaves root routes unchanged; render contexts are disposed in `finally` blocks.

#### Scenario: Traced requirement 036 holds

- **WHEN** a request-scoped clone renders decorator, SubRouter, and fallback paths and then receives an extra registration
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SSG and prebuild compatibility verification [TEST-ROUTER-037]

- **Traces**: `REQ-ROUTER-037`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; dynamic variants, group prerender flags, lazy preload through `add_lazy_page`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `__route_variants__` expands `/docs/a` and `/docs/b` for the dynamic SubRouter route; `get_route_prerender` returns the group-inherited flags per index; `preload_lazy_routes()` resolves lazy modules registered via `add_lazy_page`.

#### Scenario: Traced requirement 037 holds

- **WHEN** variants, prerender flags, and lazy preloading are read from a router built with SubRouter group defaults
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: end-to-end multi-module routing flow verification [TEST-ROUTER-FLOW-001]

- **Traces**: `REQ-ROUTER-001`, `REQ-ROUTER-028`, `REQ-ROUTER-033`, `REQ-ROUTER-035`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`, `api`, `contract`; root, layout group, flat group, redirect, fallback; client + SSR
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `/` -> `/docs/intro` -> `/docs/guide` -> `/admin` -> `/unknown` render expected chains (layout preserved; `/admin` -> `/login`; `/unknown` -> `not-found-page`) in client renderer and SSR.

#### Scenario: Traced flow holds

- **WHEN** the combined app executes the sequential navigations in a client renderer with a fake history port, then via SSR with disposal
- **THEN** every stated pass criterion SHALL hold with exact value equality at each step

## REMOVED Requirements

### Requirement: Dual API Coexistence Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-028` tracing `REQ-ROUTER-028` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-028` in ADDED Requirements above.

### Requirement: Lazy Compilation & Subclass Setter Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-029` tracing `REQ-ROUTER-029` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-029` in ADDED Requirements above.

### Requirement: `@page`, `add_page`, and `add_lazy_page` Contract Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-030` tracing `REQ-ROUTER-030` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-030` in ADDED Requirements above.

### Requirement: Static Type Contract & Invariance Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-031` tracing `REQ-ROUTER-031` with normalized `tier-1` (formerly `typecheck`).
**Migration**: See `TEST-ROUTER-031` in ADDED Requirements above.

### Requirement: Path-Derived Custom Element Naming & Collision Isolation
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-032` tracing `REQ-ROUTER-032` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-032` in ADDED Requirements above.

### Requirement: `SubRouter` Two-Mode Expansion Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-033` tracing `REQ-ROUTER-033` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-033` in ADDED Requirements above.

### Requirement: Group Inheritance, Include-Time Overrides & Cycle Rejection
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-034` tracing `REQ-ROUTER-034` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-034` in ADDED Requirements above.

### Requirement: `@router.not_found` Verification
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-035` tracing `REQ-ROUTER-035` with normalized `tier-3` and boundary classes.
**Migration**: See `TEST-ROUTER-035` in ADDED Requirements above.

### Requirement: SSR & Request-Clone Route Preservation
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-036` tracing `REQ-ROUTER-036` with normalized `tier-3` (formerly `integration`) and boundary classes.
**Migration**: See `TEST-ROUTER-036` in ADDED Requirements above.

### Requirement: SSG / Prebuild Variant & Prerender Compatibility
**Reason**: Replaced by 1-to-1 `TEST-ROUTER-037` tracing `REQ-ROUTER-037` with normalized `tier-3` (formerly `integration`) and boundary classes.
**Migration**: See `TEST-ROUTER-037` in ADDED Requirements above.

### Requirement: Verb-Named Hook Registration Verification
**Reason**: Migrated out of `router-testing`: verb-named hook registration verifies `router-hooks`, not `router`, and is owned by `router-hooks-testing`.
**Migration**: See `TEST-RHOOKS-012` in `router-hooks-testing`.

### Requirement: Request-Clone Hook Inheritance & Isolation
**Reason**: Migrated out of `router-testing`: request-clone hook inheritance verifies `router-hooks`, not `router`, and is owned by `router-hooks-testing`.
**Migration**: See `TEST-RHOOKS-013` in `router-hooks-testing`.

### Requirement: End-to-End Multi-Module App Routing Flow
**Reason**: Converted to a cross-cutting flow requirement exempt from 1-to-1 `REQ` matching; multiple traces are allowed in the flow form only.
**Migration**: See `TEST-ROUTER-FLOW-001` in ADDED Requirements above.
