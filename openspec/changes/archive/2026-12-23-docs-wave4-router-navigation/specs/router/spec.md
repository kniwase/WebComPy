# Spec Delta

## ADDED Requirements

### Requirement: The router shall synchronize the browser URL with displayed content [REQ-ROUTER-001]

- **Boundary**: `end-user`

When the URL changes (link click, browser back/forward, programmatic), `Router` SHALL render the matched page without a full reload. Activation SHALL go through the router; history SHALL be pushed normally and replaced for redirects after guards pass. Non-JSON-serializable `params` SHALL log a warning and store state `None`.

#### Scenario: [EndUser] Clicking a navigation link

- **WHEN** a user clicks a `RouterLink`
- **THEN** the browser URL SHALL update without a full page reload
- **AND** the page component matching the new URL SHALL replace the displayed page

#### Scenario: [EndUser] Using browser back/forward buttons

- **WHEN** a user presses the browser back button
- **THEN** the router SHALL detect the URL change via `popstate`
- **AND** the previously displayed page component SHALL be restored

#### Scenario: [EndUser] Cancelled navigation leaves address bar unchanged

- **WHEN** a guard cancels a `RouterLink` navigation to `/admin`
- **THEN** the browser address bar SHALL remain on the current URL

#### Scenario: [EndUser] Programmatic navigation updates address bar

- **WHEN** app code calls `app.set_path("/about")` and guards pass
- **THEN** the browser address bar SHALL show the `/about` URL

#### Scenario: [EndUser] Anchor href unchanged

- **WHEN** a `RouterLink` is rendered
- **THEN** its `href` SHALL equal the mode-prefixed, base-url applied, query-encoded target URL

### Requirement: The router shall support hash-based and history-based routing [REQ-ROUTER-002]

- **Boundary**: `api`

`Router(mode="hash")` SHALL produce `#/path` URLs requiring no server configuration. `Router(mode="history")` SHALL produce clean `/path` URLs and SHALL require server fallback routing to the app entry point.

#### Scenario: [API] Deploying with hash mode

- **WHEN** an app is configured with `Router(mode="hash")`
- **THEN** all `RouterLink` URLs SHALL use the `#/path` format
- **AND** the app SHALL work on any static hosting service without server configuration

#### Scenario: [API] Deploying with history mode

- **WHEN** an app is configured with `Router(mode="history")`
- **THEN** `RouterLink` URLs SHALL use clean `/path` format
- **AND** the server SHALL redirect all routes to the app entry point

### Requirement: Route definitions shall support path parameters [REQ-ROUTER-003]

- **Boundary**: `api`

Route paths SHALL support dynamic segments such as `/users/{id}`. Captured values SHALL pass to the page component as `path_params`. `RouterLink` with `path_params` SHALL substitute segment values into its target path.

#### Scenario: [API] Navigating to a user profile

- **WHEN** a route is defined as `/users/{id}` and the URL is `/users/42`
- **THEN** the page component SHALL receive `path_params={"id": "42"}` in its router context
- **AND** `RouterLink(to="/users/{id}", path_params=id_reactive)` SHALL generate `/users/42`

### Requirement: RouterPage shall support nested children [REQ-ROUTER-004]

- **Boundary**: `api`

`RouterPage` SHALL accept recursive `children`. Child paths SHALL join under the parent path; a child with path `""` SHALL be the index route for the exact parent path. A page with `children` SHALL NOT render as a leaf; without an index child, the exact parent path SHALL use the router default.

#### Scenario: [API] Joined paths

- **WHEN** a page `{path: "/docs", component: DocsLayout, children: [{path: "/guide", component: GuidePage}]}` is defined and the URL is `/docs/guide`
- **THEN** the match chain SHALL be `[DocsLayout, GuidePage]`

#### Scenario: [API] Index route

- **WHEN** `/docs` has an index child `{path: "", component: DocsIndex}` and the URL is `/docs`
- **THEN** the match chain SHALL be `[DocsLayout, DocsIndex]`

#### Scenario: [API] Bare parent without index falls to default

- **WHEN** `/docs` has children but no `""` index child and the URL is exactly `/docs`
- **THEN** the router-level default SHALL be rendered

#### Scenario: [API] Flat routes unchanged

- **WHEN** pages are defined without `children`
- **THEN** matching, rendering, and context SHALL equal single-level chain behavior

### Requirement: Route context shall provide URL information to page components [REQ-ROUTER-005]

- **Boundary**: `api`

Each page component SHALL receive a router context exposing the current `path`, `path_params`, `query`, and navigation `params` state.

#### Scenario: [API] Accessing route information in a component

- **WHEN** a user navigates to `/search?q=python&page=2`
- **THEN** the page component SHALL receive `context.props.path` as the full path
- **AND** `context.props.query` as `{"q": "python", "page": "2"}`
- **AND** `context.props.path_params` as any path parameters

### Requirement: RouterContext path_params shall accumulate ancestor params [REQ-ROUTER-006]

- **Boundary**: `api`

A level-N component context SHALL contain `path_params` merged from levels 0 through N, with the child winning on name collision. `path`, `query`, and `params` SHALL be navigation-level values shared by all levels.

#### Scenario: [API] Child sees ancestor param

- **WHEN** the URL is `/users/42/docs/7` matching `/users/{uid}` -> `/docs/{doc_id}`
- **THEN** the leaf component `path_params` SHALL contain `uid` `"42"` and `doc_id` `"7"`

### Requirement: Navigation shall support passing state between pages [REQ-ROUTER-007]

- **Boundary**: `api`

`RouterLink` `params` holding JSON-serializable data SHALL be stored in `history.state` on navigation. The destination page SHALL read the data from its context `params`.

#### Scenario: [API] Passing data between pages

- **WHEN** a `RouterLink` includes `params` with JSON-serializable data
- **THEN** that data SHALL be stored in `history.state`
- **AND** the destination page SHALL access it via `context.props.params`

### Requirement: The router shall support lazy-loaded route components [REQ-ROUTER-008]

- **Boundary**: `api`

`lazy(import_path, caller_file)` SHALL return a lazy `ComponentGenerator` whose module imports only on first render or preload. `import_path` SHALL be an absolute `module:Attribute` path; relative paths SHALL be rejected. Format errors SHALL raise `WebComPyRouterException` at call time.

#### Scenario: [API] Defining a lazy route

- **WHEN** a developer writes `RouterPage(path="/docs", component=lazy("myapp.pages.docs:DocsPage", __file__))`
- **THEN** the `myapp.pages.docs` module SHALL NOT be imported at startup
- **AND** on first navigation to `/docs`, the module SHALL be imported and `DocsPage` SHALL be rendered

#### Scenario: [API] Invalid import_path format

- **WHEN** a developer writes `lazy("DocsPage", __file__)` (missing module path)
- **THEN** `WebComPyRouterException` SHALL be raised at call time

#### Scenario: [API] Lazy route resolves to non-ComponentGenerator

- **WHEN** `lazy("myapp.pages.docs:some_function", __file__)` resolves to a non-`ComponentGenerator` attribute
- **THEN** `WebComPyRouterException` SHALL be raised at resolution time

#### Scenario: [API] Preloading a lazy route without rendering

- **WHEN** preload is requested for a lazy route path and no navigation or render occurs
- **THEN** the module SHALL be imported and cached without triggering a render

### Requirement: The router shall auto-preload lazy routes after initial render [REQ-ROUTER-009]

- **Boundary**: `api`

With `preload=True` (default), `Router` SHALL preload unresolved lazy routes after initial render; live-client preloading SHALL be scheduled as a macro task, otherwise immediate. With `preload=False`, lazy routes SHALL load only on first navigation. A failed preload SHALL NOT fail the app and SHALL be retried on navigation.

#### Scenario: [API] Auto-preloading lazy routes in the browser

- **WHEN** a developer creates `Router(RouterPage(path="/", component=HomePage), RouterPage(path="/docs", component=lazy("myapp.pages.docs:DocsPage", __file__)), preload=True)`
- **THEN** after the home page renders, the `myapp.pages.docs` module SHALL be imported by a scheduled macro task
- **AND** subsequent navigation to `/docs` SHALL find the module already loaded

#### Scenario: [API] Auto-preloading disabled

- **WHEN** a developer creates `Router(..., preload=False)`
- **THEN** lazy routes SHALL NOT be auto-preloaded after initial render
- **AND** lazy routes SHALL be imported only on first navigation

#### Scenario: [API] Auto-preloading in SSG

- **WHEN** `Router.preload_lazy_routes()` is called in a non-browser environment
- **THEN** all unresolved lazy routes SHALL be resolved immediately, with no macro task
- **AND** all page components SHALL be available for SSG rendering

#### Scenario: [API] A lazy route fails to preload

- **WHEN** preloading a lazy route fails (e.g., `ModuleNotFoundError`)
- **THEN** the application SHALL NOT crash and later auto-preload passes SHALL skip that route
- **AND** other lazy routes SHALL continue to preload
- **AND** subsequent navigation to that route SHALL attempt resolution again

### Requirement: RouterLink shall preload lazy routes on hover [REQ-ROUTER-010]

- **Boundary**: `end-user`

`RouterLink` SHALL preload its target route on `mouseenter` and `focus` via `Router.preload_route(path)`. Preloading SHALL resolve unresolved lazy components in the matched chain and, in live-client contexts with resource and scheduler ports present, SHALL schedule `ResourcePort.preload` for deduplicated chain `resources`.

#### Scenario: [EndUser] Hovering over a RouterLink with a lazy route

- **WHEN** a user hovers over a `RouterLink` whose target component is lazy
- **THEN** the target module SHALL be imported before navigation
- **AND** navigation to that route SHALL use the cached import when import has completed

#### Scenario: [EndUser] Hovering or focusing a RouterLink preloads declared route resources

- **WHEN** a user hovers (`mouseenter`) or focuses (`focus`) a `RouterLink` targeting a route whose chain declares `resources=["documents/a.md"]`
- **THEN** `ResourcePort.preload(["documents/a.md"])` SHALL be scheduled asynchronously in the browser
- **AND** navigating to that route SHALL consume the cached resource with no second network request

#### Scenario: [EndUser] Hovering over a RouterLink with an eager route

- **WHEN** a user hovers over a `RouterLink` whose target component is eager and declares no `resources`
- **THEN** no additional module import or resource preload SHALL occur

### Requirement: RouterLink shall support active-state styling [REQ-ROUTER-011]

- **Boundary**: `end-user`

`RouterLink` SHALL accept `active_class=None`, `exact=False`. Active anchors SHALL carry the class and `aria-current="page"`; inactive SHALL carry neither. No subscription SHALL exist without `active_class`. SSR SHALL reflect the request path.

| Case | Active |
| :--- | :--- |
| `exact=False`, `/docs` | equal or `/docs/` prefix |
| `exact=True` | equal only |
| target `/` | equal only |
| query / trailing slash | ignored / normalized |
| no match | never |

#### Scenario: [EndUser] Prefix match activates parent link

- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docs/getting-started`
- **THEN** the anchor `class` SHALL include `active`
- **AND** the anchor SHALL carry `aria-current="page"`

#### Scenario: [EndUser] Segment boundary prevents false positives

- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docsx`
- **THEN** the anchor SHALL NOT include `active` and SHALL NOT carry `aria-current`

#### Scenario: [EndUser] Trailing slash normalization

- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docs/` (trailing slash)
- **THEN** the anchor SHALL include `active`

#### Scenario: [EndUser] Root link matches exactly

- **GIVEN** a `RouterLink` with `to="/"` and `active_class="active"`
- **WHEN** the current route is `/about`
- **THEN** the anchor SHALL NOT include `active`

#### Scenario: [EndUser] Exact matching

- **GIVEN** a `RouterLink` with `to="/docs"`, `active_class="active"`, and `exact=True`
- **WHEN** the current route is `/docs/getting-started`
- **THEN** the anchor SHALL NOT include `active`

#### Scenario: [EndUser] Query string ignored

- **GIVEN** a `RouterLink` with `to="/search"` and `active_class="active"`
- **WHEN** the current route is `/search?q=python`
- **THEN** the anchor SHALL include `active`

#### Scenario: [EndUser] Reactive update on navigation

- **GIVEN** two links with `active_class`, pointing to `/a` and `/b`, rendered while on `/a`
- **WHEN** the user navigates to `/b`
- **THEN** the `/a` link SHALL lose the active class and `aria-current`
- **AND** the `/b` link SHALL gain them

#### Scenario: [EndUser] SSR renders correct initial state

- **GIVEN** a page with a `RouterLink` to `/about` with `active_class="active"`
- **WHEN** the page is server-rendered for request path `/about`
- **THEN** the generated HTML SHALL include `class` containing `active` and `aria-current="page"`

### Requirement: RouterView shall be a DynamicElement (not an Element) [REQ-ROUTER-012]

- **Boundary**: `end-user`

`RouterView` SHALL be a `DynamicElement`, not an `Element`. It SHALL NOT create a wrapper DOM node; the matched component SHALL be placed directly in the parent node in browser rendering and in server-generated HTML.

#### Scenario: [EndUser] RouterView does not produce a DOM node

- **WHEN** a `RouterView` is rendered in the browser
- **THEN** it SHALL NOT create a `<div>` element
- **AND** the matched page component SHALL be positioned directly in the parent node

#### Scenario: [EndUser] RouterView SSG output

- **WHEN** server HTML generation produces output containing a `RouterView`
- **THEN** the output SHALL NOT contain a router-view wrapper `<div>`
- **AND** the route content SHALL render directly with no extra `<div>`

### Requirement: RouterView shall render its chain level by ancestor depth [REQ-ROUTER-013]

- **Boundary**: `end-user`

A `RouterView` SHALL render chain level N, where N is its count of `RouterView` ancestors computed at match time. If the chain has N or fewer levels, the view SHALL render nothing and SHALL NOT raise. Multiple views at depth N SHALL each render level N of the single current match.

#### Scenario: [EndUser] Layout with nested view

- **WHEN** the URL is `/docs/guide` matching chain `[DocsLayout, GuidePage]`
- **THEN** the root `RouterView` (depth 0) SHALL render `DocsLayout`
- **AND** the `RouterView` inside `DocsLayout` (depth 1) SHALL render `GuidePage`

#### Scenario: [EndUser] View deeper than chain renders empty

- **WHEN** a depth-2 `RouterView` exists but the match chain has 2 levels
- **THEN** it SHALL render nothing and SHALL NOT raise

### Requirement: Chain levels shall be reused only on identical match [REQ-ROUTER-014]

- **Boundary**: `end-user`

A level SHALL persist only when route record, accumulated `path_params` (0..N), and `query` match the previous navigation, with no setup re-run; otherwise it and deeper levels SHALL remount once each.

| Inputs | Result |
| :--- | :--- |
| all identical | preserve instance |
| any differs at N | remount N and deeper |

#### Scenario: [EndUser] Sibling navigation preserves parent

- **WHEN** navigating from `/docs/guide` to `/docs/api` (level 0 identical: `DocsLayout`, no params, same query)
- **THEN** the `DocsLayout` instance SHALL be preserved (state and open UI persist)
- **AND** level 1 SHALL be destroyed and re-created as `ApiPage` (setup runs)

#### Scenario: [EndUser] Param change remounts the level

- **WHEN** navigating from `/docs/api/x` to `/docs/api/y` with route `/docs/api/{name}`
- **THEN** level 0 (`DocsLayout`) SHALL be preserved (accumulated params unchanged)
- **AND** level 1 (`ApiPage`) SHALL be destroyed and re-created with fresh context

#### Scenario: [EndUser] Query change remounts

- **WHEN** navigating from `/docs/guide?tab=a` to `/docs/guide?tab=b`
- **THEN** the level rendering `GuidePage` SHALL be remounted

#### Scenario: [EndUser] Ancestor param change remounts descendants

- **WHEN** navigating from `/users/1/docs` to `/users/2/docs`
- **THEN** the `/users/{uid}` level and ALL deeper levels SHALL be remounted

#### Scenario: [EndUser] Descendant levels are re-created once per navigation

- **WHEN** a query or ancestor-param change remounts an ancestor level
- **THEN** the ancestor and each descendant level SHALL be re-created exactly once
- **AND** setup SHALL NOT run twice for the same level in one navigation

### Requirement: In-flight route renders shall be invalidated by newer navigation [REQ-ROUTER-015]

- **Boundary**: `end-user`

While an incoming route component renders asynchronously off-DOM, `RouterView` SHALL keep the outgoing component mounted and visible. A newer navigation SHALL cancel the stale render; only the latest generation SHALL commit DOM changes and deferred after-rendering callbacks. Stale renders SHALL be discarded without touching live DOM or leaking cancellation to callers.

#### Scenario: [EndUser] Outgoing route DOM stays visible during async route load

- **GIVEN** the user is viewing route `/a` rendered in `RouterView`
- **WHEN** the user navigates to `/b` whose component setup awaits an asynchronous resource load
- **THEN** while `/b` setup is awaiting, `/a` DOM nodes SHALL remain attached and visible (no empty view frame)
- **AND** once `/b` completes off-DOM, `/a` SHALL be destroyed and `/b` DOM nodes SHALL replace `/a` in the same turn

#### Scenario: [EndUser] Outgoing SSR-prerendered DOM nodes are not falsely adopted during staging

- **GIVEN** route `/a` was hydrated from SSR HTML with prerendered DOM nodes
- **WHEN** the user navigates to `/b` with matching outer tag structure (such as `<div class="docs-page">`)
- **THEN** `/b` off-DOM staging SHALL create fresh nodes without mutating or adopting `/a` live SSR nodes before `/a` removal

#### Scenario: [EndUser] Rapid navigation during an async route render

- **WHEN** navigating from A to B where B render is slow (async setup), then navigating from B to C while B still awaits
- **THEN** B in-flight render SHALL be cancelled and B staging subtree SHALL be disposed
- **AND** B SHALL NOT commit DOM positioning or deferred `on_after_rendering` callbacks after C commits
- **AND** no unhandled `CancelledError` SHALL reach signal dispatchers or `asyncio.gather` callers

#### Scenario: [EndUser] Navigating back to still-mounted route before async commit preserves instance

- **GIVEN** route A is mounted and navigation to slow async route B starts off-DOM staging
- **WHEN** navigation returns to route A (same route identity) before B finishes rendering
- **THEN** B staging render SHALL be cancelled
- **AND** the mounted instance of route A SHALL remain mounted with no teardown or remount

### Requirement: RouterView shall subscribe through its own holder Computed [REQ-ROUTER-016]

- **Boundary**: `contract`

Each `RouterView` SHALL subscribe to the current match through its own holder `Computed` rather than the shared match signal directly. Destroying a view SHALL remove only that view subscription; other views SHALL keep receiving match updates.

#### Scenario: [Contract] View destruction removes only its own subscription

- **WHEN** a `RouterView` is destroyed while other views at other depths remain mounted
- **THEN** only the destroyed view holder subscription edge SHALL be removed from the current match
- **AND** remaining views SHALL continue to receive notifications

### Requirement: Nested routes shall integrate with lazy loading, hooks, and SSG [REQ-ROUTER-017]

- **Boundary**: `contract`

Lazy components SHALL be allowed at any tree level; preload traversal SHALL visit the whole tree and resolve a shared lazy generator at most once per traversal. Resolved lazy generators SHALL re-register on every resolution. Navigation hooks SHALL fire once per navigation, not per level. Request-scoped clones SHALL copy hook registrations.

#### Scenario: [Contract] Lazy child preloads on hover

- **WHEN** a child route uses `lazy("app.pages.guide:GuidePage", __file__)` and a `RouterLink` to its full path is hovered
- **THEN** the child module SHALL preload through the flattened routes

#### Scenario: [Contract] Hooks fire once

- **WHEN** navigating from `/docs/guide` to `/docs/api`
- **THEN** `before_route_change` and `after_route_change` SHALL each fire exactly once

#### Scenario: [Contract] SSG renders nested paths

- **WHEN** static generation runs with history-mode nested routes `/docs` -> `["", "/guide"]`
- **THEN** static HTML SHALL be produced for `/docs/` and `/docs/guide/`, each with the full chain rendered

#### Scenario: [Contract] SSG expands nested dynamic parents

- **WHEN** a nested route has a dynamic parent with `path_params` (e.g., `/users/{uid}` -> `/docs` with `path_params=[{"uid": "alice"}, {"uid": "bob"}]`)
- **THEN** static generation SHALL produce one page per merged ancestor/leaf variant (`/users/alice/docs/` and `/users/bob/docs/`)
- **AND** `path_params` of multiple dynamic levels SHALL expand as the Cartesian product (child wins on name collision)
- **AND** flat routes SHALL keep single-level expansion

### Requirement: A default page shall be shown when no route matches [REQ-ROUTER-018]

- **Boundary**: `end-user`

When no route matches, `Router` SHALL render the configured default component with current path and query context, or the text `Not Found` when no default is configured.

#### Scenario: [EndUser] Navigating to an undefined route

- **WHEN** the URL matches no defined route and no default component is provided
- **THEN** the text `Not Found` SHALL be displayed

#### Scenario: [EndUser] Navigating to an undefined route with a default component

- **WHEN** the URL matches no defined route and a default component is provided
- **THEN** the default component SHALL be rendered with current path and query information

### Requirement: ComponentGenerator private attributes shall use single-underscore naming [REQ-ROUTER-019]

- **Boundary**: `contract`

Generator subclasses SHALL share base generator storage for name, identity, style, registration, and component definition. A lazy generator SHALL delegate these values to its resolved generator, so subclass access works after resolution with no public API change.

#### Scenario: [Contract] Subclass accessing ComponentGenerator attributes

- **WHEN** `LazyComponentGenerator` resolves its target generator
- **THEN** attribute access such as `scoped_style` reads and writes SHALL delegate to the resolved generator

### Requirement: Router receives HistoryPort via constructor [REQ-ROUTER-020]

- **Boundary**: `api`

`Router` SHALL accept a `HistoryPort` via its `history` constructor parameter and SHALL use that port for path state and navigation commits. When `history` is provided, the port mode SHALL apply instead of the `mode` argument.

#### Scenario: [API] Router constructed with HistoryPort

- **WHEN** `Router(pages..., history=history_port)` is instantiated
- **THEN** the router SHALL navigate, push, and replace through the provided `HistoryPort`
- **AND** the router mode SHALL equal the provided port mode

### Requirement: Location class removed [REQ-ROUTER-021]

- **Boundary**: `contract`

There SHALL be no router `Location` class. All path state and navigation SHALL be provided through `HistoryPort` (`value`, `state`, `navigate`, `push_url`, `replace_url`).

#### Scenario: [Contract] HistoryPort replaces Location references

- **WHEN** app code needs the current path, state, or a navigation
- **THEN** it SHALL use `HistoryPort` `value`, `state`, and `navigate()` (push/replace variants for history writes)

### Requirement: _browser/ directory removed [REQ-ROUTER-022]

- **Boundary**: `contract`

Router modules SHALL NOT depend on the removed browser module. Browser services (history, DOM, scheduling, resources) SHALL be obtained through injected ports.

#### Scenario: [Contract] _browser/ directory does not exist

- **WHEN** the framework is installed and imported
- **THEN** the removed browser directory SHALL NOT exist in the installed package
- **AND** router imports SHALL succeed

#### Scenario: [Contract] Router files use ports instead of browser object

- **WHEN** router code needs window-level browser services
- **THEN** it SHALL obtain them via injected ports (history, DOM, scheduler) instead of a removed global browser object

### Requirement: use_router shall provide typed router access via DI [REQ-ROUTER-023]

- **Boundary**: `api`

`use_router()` SHALL return the `Router` instance provided under `RouterKey` in the active DI scope. When no router is provided, it SHALL raise `InjectionError`.

#### Scenario: [API] Using use_router in a component

- **WHEN** a component setup function calls `use_router()`
- **AND** the app was created with a router
- **THEN** the `Router` instance SHALL be returned

#### Scenario: [API] Using use_router without a router

- **WHEN** a component setup function calls `use_router()`
- **AND** the app was created without a router
- **THEN** `InjectionError` SHALL be raised

#### Scenario: [API] use_router is a thin inject wrapper

- **WHEN** a developer inspects the `use_router` result in a scope with a router
- **THEN** the returned instance SHALL be identical to `inject(RouterKey)`

### Requirement: RouterView shall wrap each chain level in an implicit error boundary [REQ-ROUTER-024]

- **Boundary**: `end-user`

Each chain level SHALL render inside an implicit error boundary with an empty fallback. A level failure SHALL leave ancestors mounted with state intact. The boundary SHALL reset on navigation preserving level identity, retrying the level; remounted levels SHALL start with no error state.

#### Scenario: [EndUser] Level failure isolated

- **WHEN** the component at chain level N raises during render
- **THEN** levels 0..N-1 (layouts) SHALL remain mounted with state intact
- **AND** level N view SHALL render empty

#### Scenario: [EndUser] Navigation resets errored level

- **WHEN** level N is in boundary error state and a navigation preserves level N identity
- **THEN** the boundary SHALL reset and level N SHALL attempt to render again

#### Scenario: [EndUser] Remount drops error state

- **WHEN** a navigation changes level N identity (param change)
- **THEN** the new level-N instance SHALL render with no residual error state

### Requirement: RouterView hydration shall adopt prerendered route content [REQ-ROUTER-025]

- **Boundary**: `end-user`

During browser hydration, `RouterView` SHALL create the routed component for the current match before the parent reconciles child counts. Prerendered route DOM SHALL be adopted when structures match and SHALL NOT be removed by hydration cleanup, for synchronous and asynchronous route components.

#### Scenario: [EndUser] Sync route page SSR nodes survive hydration

- **WHEN** the browser hydrates an SSR page whose route component is synchronous
- **THEN** the prerendered DOM nodes of the route subtree SHALL be adopted (remain in the document)
- **AND** the route component hydration render SHALL complete its reactive setup

#### Scenario: [EndUser] Async route page SSR nodes survive hydration

- **WHEN** the browser hydrates an SSR page whose route component is async (`await` during setup, e.g., markdown loading)
- **THEN** the prerendered route DOM SHALL remain in the document while async setup resolves
- **AND** after resolution, the prerendered nodes SHALL be adopted (lazily) rather than removed and rebuilt
- **AND** no removal of route content SHALL occur during the hydration pass itself

#### Scenario: [EndUser] Route content is present when the loading indicator is removed

- **WHEN** `app.run()` hydrates a page and the scheduler drain runs before loading-indicator removal
- **THEN** the routed content SHALL already be in the DOM at the moment the loading indicator is removed

### Requirement: Hydrated route components shall complete setup via the hydration render [REQ-ROUTER-026]

- **Boundary**: `end-user`

The hydration render SHALL execute the route component render path, including lifecycle registration and composable wiring not restored from the transfer payload, on the adopted DOM. Adopted state SHALL NOT skip the hydration render.

#### Scenario: [EndUser] Interactive updates work on an adopted hydrated page

- **WHEN** a route component SSR DOM was adopted during hydration
- **AND** a user interaction changes a signal-driven part of the page after hydration
- **THEN** the DOM SHALL update reactively (no silently dead controls)

#### Scenario: [EndUser] on_before_rendering/on_after_rendering fire once during hydration render

- **WHEN** a route component defines `on_before_rendering` / `on_after_rendering` hooks
- **AND** its SSR DOM was adopted during hydration
- **THEN** the hooks SHALL fire exactly once for the hydration render

### Requirement: RouterPage shall support per-route prerender overrides with nested inheritance [REQ-ROUTER-027]

- **Boundary**: `api`

`RouterPage.prerender` SHALL be validated as a strict `bool` at `Router` construction; non-boolean values SHALL raise `WebComPyRouterException`. The effective chain override SHALL be the innermost explicit value, or `None` when no level specifies one.

#### Scenario: [API] Non-boolean prerender field fails at Router construction

- **WHEN** a `RouterPage` passes a non-boolean `prerender` value such as `"static"` or `1` (`1` is not a `bool`)
- **THEN** `Router` initialization SHALL raise `WebComPyRouterException`

#### Scenario: [API] Nested routes inherit ancestor prerender override unless overridden by a child

- **WHEN** a parent route `/admin` sets `prerender=False` and has child routes `""` (no `prerender` key) and `"/help"` (`prerender=True`)
- **THEN** `/admin` SHALL resolve an effective override of `False`
- **AND** `/admin/help` SHALL resolve an effective override of `True`

### Requirement: Dual Official Route Registration APIs with Unified `RouterPage` IR [REQ-ROUTER-028]

- **Boundary**: `api`

`Router` SHALL support dictionary-table pages and decorator/imperative registration (`page`, `add_page`, `add_lazy_page`, `include_router`, `not_found`) as equivalent official APIs. Both paths SHALL normalize into one page table, and mixing both on one `Router` SHALL preserve registration order.

#### Scenario: [API] Mixing dictionary-table pages and decorator pages on one Router

- **WHEN** a `Router` is instantiated with `RouterPage(path="/legacy", component=LegacyPage)` and then registers `@router.page("/modern")` and `router.include_router(sub)`
- **THEN** the compiled route table SHALL contain `/legacy`, `/modern`, and all routes from `sub` in registration order, treated identically by navigation, `RouterView`, `RouterLink`, and SSG

### Requirement: Lazy Route Compilation and Subclass-Compatible Properties [REQ-ROUTER-029]

- **Boundary**: `api`

Route tables SHALL compile lazily: registration mutations SHALL mark compiled routes, chains, and variants stale, and reading `__routes__`, `__chains__`, or `__route_variants__` SHALL recompile once and cache until the next mutation. These properties SHALL accept direct assignment via setters. `WebComPyApp.routes` SHALL read the live router tables.

#### Scenario: [API] Routes registered after WebComPyApp creation are visible to app.routes

- **WHEN** `app = WebComPyApp(router=router)` is created before `@router.page("/late")` is registered
- **THEN** accessing `app.routes` SHALL trigger lazy compilation and include `"/late"` with no `WebComPyApp` reconstruction

#### Scenario: [API] Router subclass directly assigning `__routes__` succeeds

- **WHEN** a subclass of `Router` assigns `self.__routes__ = []` in `__init__` or a method
- **THEN** the property setter SHALL accept the assignment without raising `AttributeError`

### Requirement: `@page`, `add_page`, and `add_lazy_page` Registration Contract [REQ-ROUTER-030]

- **Boundary**: `api`

`Router` and `SubRouter` SHALL both provide `page`, `add_page`, and `add_lazy_page`. `page`/`add_page` SHALL accept a raw sync/async setup function or an existing `ComponentGenerator` and return a `ComponentGenerator` without double-wrapping. Passing `custom_element_name` or `display` with a pre-decorated generator SHALL raise `WebComPyRouterException`.

#### Scenario: [API] Raw function decorated with `@router.page` returns a usable ComponentGenerator

- **WHEN** a raw sync or async function `home(context: ComponentContext[RouterContext])` is decorated with `@router.page("/")`
- **THEN** the returned object SHALL be a `ComponentGenerator` registered under `"/"`, supporting `.scoped_style` assignment and rendering via `RouterView`

#### Scenario: [API] Pre-decorated ComponentGenerator passed with conflicting element options fails closed

- **WHEN** a `ComponentGenerator` created via `@define_component(custom_element_name="custom-home")` is passed to `@router.page("/", custom_element_name="other-home")` or `@router.page("/", display="block")`
- **THEN** registration SHALL raise `WebComPyRouterException` without registering the route

#### Scenario: [API] Lazy page registered via `add_lazy_page`

- **WHEN** `sub.add_lazy_page("/heavy", "myapp.pages.heavy:HeavyPage", __file__, resources=["data.json"])` is called and `sub` is included on `router`
- **THEN** the compiled route SHALL store a lazy `ComponentGenerator` supporting `router.preload_lazy_routes()` and hover preloading

### Requirement: Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility [REQ-ROUTER-031]

- **Boundary**: `api`

Route decorators SHALL statically require setup functions taking one `ComponentContext[RouterContextT]` parameter bound to `TypedRouterContext`. `ComponentContext[None]`, `ComponentContext[int]`, and zero-argument functions SHALL fail type checking, while concrete `create_typed_route()` generators SHALL pass through `add_page`, layout, and include parameters.

#### Scenario: [API] Static type contract accepts valid signatures and rejects invalid signatures

- **WHEN** `pyright` checks `ComponentContext[RouterContext]` functions, `create_typed_route()` components, and invalid functions (`ComponentContext[None]`, `ComponentContext[int]`, zero-arg `def bad()`) passed to `@router.page`, `@sub.layout`, or `@router.not_found`
- **THEN** valid signatures SHALL produce 0 type errors and each invalid signature SHALL produce at least 1 type error

### Requirement: Path-Derived Custom Element Naming and Cross-Module Function Name Isolation [REQ-ROUTER-032]

- **Boundary**: `api`

Without an explicit `custom_element_name`, decorators SHALL derive the name from the effective path: slashes become hyphens, braces are stripped, underscores and camelCase become hyphens, names are lowercased, `-page` (or `-layout`) is appended, and a leading non-alphabetic character gets a `page-` prefix. Collisions SHALL raise directing callers to an explicit name.

#### Scenario: [API] Root and nested static paths derive page names

- **WHEN** pages are registered at `"/"` and `"/user/status"` without `custom_element_name`
- **THEN** the names SHALL be `"home-page"` and `"user-status-page"` respectively

#### Scenario: [API] Two modules define `def index` under different prefixes without collision

- **WHEN** `SubRouter(prefix="/docs")` and `SubRouter(prefix="/blog")` each decorate `def index(context: ComponentContext[RouterContext])` with `@sub.page("")`
- **THEN** they SHALL register as `"docs-page"` and `"blog-page"` with no duplicate component name error

#### Scenario: [API] Numeric-leading and dynamic paths derive valid tags

- **WHEN** `@router.page("/2026/news")` and `@router.page("/users/{user_id}")` are registered without `custom_element_name`
- **THEN** their custom element names SHALL be `"page-2026-news"` and `"users-user-id-page"`

#### Scenario: [API] Layout and not-found defaults derive fixed names

- **WHEN** a layout is registered under prefix `"/documents"` and under an empty prefix, and a not-found handler is registered
- **THEN** the names SHALL be `"documents-layout"`, `"root-layout"`, and `"not-found-page"` respectively

### Requirement: `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix) [REQ-ROUTER-033]

- **Boundary**: `api`

`SubRouter` SHALL be exported from `webcompy.router` and SHALL support `@sub.layout` in bare and parameterized forms. Inclusion SHALL expand by effective layout per the table.

| Effective `layout` | Mode | Result |
| :--- | :--- | :--- |
| present | Nested | One parent page at effective prefix with `children`; multi-level chains |
| `None` | Flat prefix | Each child path prefixed; emitted as flat pages |

#### Scenario: [API] SubRouter with layout produces nested RouterView chain

- **WHEN** `docs = SubRouter(prefix="/docs")` defines `@docs.layout` and `@docs.page("/{slug}")`, included via `router.include_router(docs)`
- **THEN** navigating to `"/docs/intro"` SHALL match a 2-level chain `[DocsLayout, ArticlePage]` preserving `DocsLayout` across sibling navigations

#### Scenario: [API] SubRouter without layout expands flat prefixed routes

- **WHEN** `api = SubRouter(prefix="/v1")` defines `@api.page("/users")` with no layout, included via `router.include_router(api)`
- **THEN** navigating to `"/v1/users"` SHALL match a 1-level chain `[UsersPage]` at `"/v1/users"`

### Requirement: `SubRouter` Group Default Inheritance, Include-Time Overrides, and Recursive Nesting [REQ-ROUTER-034]

- **Boundary**: `api`

Defaults SHALL merge with precedence child, include-time override, group default. `SubRouter.include_router` SHALL nest recursively and SHALL raise `WebComPyRouterException` on self-inclusion or cycles.

| Field | Merge |
| :--- | :--- |
| `prerender` | only when child `None` |
| `meta` | shallow, child wins |
| `path_params` | Cartesian, parent-first, child wins |
| `resources` | parent-first, deduplicated |

#### Scenario: [API] Multi-level nested SubRouters with include-time prefix and prerender override

- **WHEN** `child = SubRouter(prefix="/v2")` has `@child.page("/items")`, `parent = SubRouter(prefix="/api", prerender=False)` calls `parent.include_router(child)`, and `router.include_router(parent, prefix="/app")`
- **THEN** the compiled route SHALL resolve at `"/app/api/v2/items"` with `prerender == False`

#### Scenario: [API] Self-inclusion or cyclic SubRouter raises WebComPyRouterException

- **WHEN** `sub.include_router(sub)` is called (or `a.include_router(b)` then `b.include_router(a)`)
- **THEN** `WebComPyRouterException` SHALL be raised

### Requirement: `@router.not_found` Fallback Registration [REQ-ROUTER-035]

- **Boundary**: `api`

`Router.not_found` SHALL support bare and parameterized decorator forms, return the registered `ComponentGenerator` without double-wrapping, and default the custom element name to `"not-found-page"`.

#### Scenario: [API] Bare and parameterized `@router.not_found` render on unmatched paths

- **WHEN** `@router.not_found` decorates `def missing(context: ComponentContext[RouterContext])`
- **THEN** the component SHALL receive custom element name `"not-found-page"` and SHALL render on unmatched paths

### Requirement: Request-Scoped Router Clones Preserve Dynamically Registered Routes [REQ-ROUTER-036]

- **Boundary**: `contract`

A request-scoped router clone SHALL copy every registered page, including decorator, imperative, lazy, and included `SubRouter` routes, plus the `not_found` fallback, so per-request rendering resolves the same routes as the root `Router`.

#### Scenario: [Contract] SSR render resolves decorator and SubRouter routes via request clone

- **WHEN** server rendering renders a path registered via `@router.page` or `router.include_router(sub)`
- **THEN** the rendered HTML SHALL contain the matched page custom element tag and content

### Requirement: `webcompy-cli` SSG and Prebuild Compatibility [REQ-ROUTER-037]

- **Boundary**: `contract`

Lazy compilation and `SubRouter` expansion SHALL be visible to static generation with no CLI changes: `__route_variants__`, `__chains__`, `get_route_prerender(index)`, and `preload_lazy_routes()` SHALL reflect decorator and `SubRouter` registrations, including group-inherited `prerender` and `resources`.

#### Scenario: [Contract] Route variants and prerender flags reflect SubRouter group defaults

- **WHEN** `SubRouter(prefix="/docs", prerender=True, resources=["index.json"])` registers `@docs.page("/{slug}", path_params=[{"slug": "a"}, {"slug": "b"}])` and is included on `router`
- **THEN** `__route_variants__` SHALL expand `"/docs/a"` and `"/docs/b"` with `get_route_prerender()` returning `True`

## REMOVED Requirements

### Requirement: The router shall synchronize the browser URL with displayed content
**Reason**: Replaced by refreshed `REQ-ROUTER-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-001` in ADDED Requirements above.

### Requirement: The router shall support hash-based and history-based routing
**Reason**: Replaced by refreshed `REQ-ROUTER-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-002` in ADDED Requirements above.

### Requirement: Route definitions shall support path parameters
**Reason**: Replaced by refreshed `REQ-ROUTER-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-003` in ADDED Requirements above.

### Requirement: RouterPage shall support nested children
**Reason**: Replaced by refreshed `REQ-ROUTER-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-004` in ADDED Requirements above.

### Requirement: Route context shall provide URL information to page components
**Reason**: Replaced by refreshed `REQ-ROUTER-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-005` in ADDED Requirements above.

### Requirement: RouterContext path_params shall accumulate ancestor params
**Reason**: Replaced by refreshed `REQ-ROUTER-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-006` in ADDED Requirements above.

### Requirement: Navigation shall support passing state between pages
**Reason**: Replaced by refreshed `REQ-ROUTER-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-007` in ADDED Requirements above.

### Requirement: The router shall support lazy-loaded route components
**Reason**: Replaced by refreshed `REQ-ROUTER-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-008` in ADDED Requirements above.

### Requirement: The router shall auto-preload lazy routes after initial render
**Reason**: Replaced by refreshed `REQ-ROUTER-009` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-009` in ADDED Requirements above.

### Requirement: RouterLink shall preload lazy routes on hover
**Reason**: Replaced by refreshed `REQ-ROUTER-010` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-010` in ADDED Requirements above.

### Requirement: RouterLink shall support active-state styling
**Reason**: Replaced by refreshed `REQ-ROUTER-011` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-011` in ADDED Requirements above.

### Requirement: RouterView shall be a DynamicElement (not an Element)
**Reason**: Replaced by refreshed `REQ-ROUTER-012` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-012` in ADDED Requirements above.

### Requirement: RouterView shall render its chain level by ancestor depth
**Reason**: Replaced by refreshed `REQ-ROUTER-013` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-013` in ADDED Requirements above.

### Requirement: Chain levels shall be reused only on identical match
**Reason**: Replaced by refreshed `REQ-ROUTER-014` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-014` in ADDED Requirements above.

### Requirement: In-flight route renders shall be invalidated by newer navigation
**Reason**: Replaced by refreshed `REQ-ROUTER-015` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-015` in ADDED Requirements above.

### Requirement: RouterView shall subscribe through its own holder Computed
**Reason**: Replaced by refreshed `REQ-ROUTER-016` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-016` in ADDED Requirements above.

### Requirement: Nested routes shall integrate with lazy loading, hooks, and SSG
**Reason**: Replaced by refreshed `REQ-ROUTER-017` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-017` in ADDED Requirements above.

### Requirement: A default page shall be shown when no route matches
**Reason**: Replaced by refreshed `REQ-ROUTER-018` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-018` in ADDED Requirements above.

### Requirement: ComponentGenerator private attributes shall use single-underscore naming
**Reason**: Replaced by refreshed `REQ-ROUTER-019` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-019` in ADDED Requirements above.

### Requirement: Router receives HistoryPort via constructor
**Reason**: Replaced by refreshed `REQ-ROUTER-020` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-020` in ADDED Requirements above.

### Requirement: Location class removed
**Reason**: Replaced by refreshed `REQ-ROUTER-021` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-021` in ADDED Requirements above.

### Requirement: _browser/ directory removed
**Reason**: Replaced by refreshed `REQ-ROUTER-022` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-022` in ADDED Requirements above.

### Requirement: use_router shall provide typed router access via DI
**Reason**: Replaced by refreshed `REQ-ROUTER-023` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-023` in ADDED Requirements above.

### Requirement: RouterView shall wrap each chain level in an implicit error boundary
**Reason**: Replaced by refreshed `REQ-ROUTER-024` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-024` in ADDED Requirements above.

### Requirement: RouterView hydration shall adopt prerendered route content
**Reason**: Replaced by refreshed `REQ-ROUTER-025` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-025` in ADDED Requirements above.

### Requirement: Hydrated route components shall complete setup via the hydration render
**Reason**: Replaced by refreshed `REQ-ROUTER-026` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-026` in ADDED Requirements above.

### Requirement: RouterPage shall support per-route prerender overrides with nested inheritance
**Reason**: Replaced by refreshed `REQ-ROUTER-027` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-027` in ADDED Requirements above.

### Requirement: Dual Official Route Registration APIs with Unified `RouterPage` IR
**Reason**: Replaced by refreshed `REQ-ROUTER-028` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-028` in ADDED Requirements above.

### Requirement: Lazy Route Compilation and Subclass-Compatible Properties
**Reason**: Replaced by refreshed `REQ-ROUTER-029` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-029` in ADDED Requirements above.

### Requirement: `@page`, `add_page`, and `add_lazy_page` Registration Contract
**Reason**: Replaced by refreshed `REQ-ROUTER-030` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-030` in ADDED Requirements above.

### Requirement: Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility
**Reason**: Replaced by refreshed `REQ-ROUTER-031` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-031` in ADDED Requirements above.

### Requirement: Path-Derived Custom Element Naming and Cross-Module Function Name Isolation
**Reason**: Replaced by refreshed `REQ-ROUTER-032` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-032` in ADDED Requirements above.

### Requirement: `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix)
**Reason**: Replaced by refreshed `REQ-ROUTER-033` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-033` in ADDED Requirements above.

### Requirement: `SubRouter` Group Default Inheritance, Include-Time Overrides, and Recursive Nesting
**Reason**: Replaced by refreshed `REQ-ROUTER-034` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-034` in ADDED Requirements above.

### Requirement: `@router.not_found` Fallback Registration
**Reason**: Replaced by refreshed `REQ-ROUTER-035` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-035` in ADDED Requirements above.

### Requirement: Request-Scoped Router Clones Preserve Dynamically Registered Routes
**Reason**: Replaced by refreshed `REQ-ROUTER-036` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-036` in ADDED Requirements above.

### Requirement: `webcompy-cli` SSG and Prebuild Compatibility
**Reason**: Replaced by refreshed `REQ-ROUTER-037` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-ROUTER-037` in ADDED Requirements above.
