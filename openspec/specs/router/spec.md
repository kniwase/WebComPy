# Router

## Purpose

A front-end router solves a fundamental problem in single-page applications: synchronizing the browser's URL with the application's visible content. Without routing, navigating between "pages" requires a full page reload. With routing, only the relevant portion of the DOM changes while the browser URL updates, enabling a seamless user experience.

WebComPy provides two routing modes — hash mode for simple deployments (like static hosting services) and history mode for clean URLs (requiring server-side support). The router integrates with the reactive system so that URL changes automatically propagate to the UI: when a route changes, the page component updates without any manual wiring.

## Requirements

### Requirement: The router shall synchronize the browser URL with displayed content
When the URL changes — whether through user navigation (clicking links, using browser back/forward) or programmatic navigation — the router SHALL determine which page component to display and render it.

For app-initiated navigations, `RouterLink` activation SHALL call `Router.__set_path__()` without directly invoking `window.history.pushState`; the browser URL update SHALL be performed by the navigation pipeline after guards pass (see `router-hooks`): pushed for normal navigations, replaced for redirects. The anchor's `href` attribute generation SHALL be unchanged, so open-in-new-tab, copy-link, and SSR-rendered links behave identically. Validation of `params`/`query` argument shapes on activation SHALL be preserved, and non-JSON-serializable `params` SHALL log a warning with history state set to `None`.

#### Scenario: Clicking a navigation link
- **WHEN** a user clicks a `RouterLink`
- **THEN** the browser URL SHALL update without a full page reload
- **AND** the page component matching the new URL SHALL replace the currently displayed page

#### Scenario: Using browser back/forward buttons
- **WHEN** a user presses the browser back button
- **THEN** the router SHALL detect the URL change via `popstate`
- **AND** the previously displayed page component SHALL be restored

#### Scenario: Cancelled navigation leaves address bar unchanged
- **WHEN** a guard cancels a `RouterLink` navigation to `/admin`
- **THEN** the browser address bar SHALL remain on the current URL

#### Scenario: Programmatic navigation updates address bar
- **WHEN** app code calls `app.set_path("/about")` and guards pass
- **THEN** the browser address bar SHALL show the `/about` URL

#### Scenario: Anchor href unchanged
- **WHEN** a `RouterLink` is rendered
- **THEN** its `href` attribute SHALL be generated exactly as before (mode prefix, base_url, query encoding)

### Requirement: The router shall support hash-based and history-based routing
Hash mode SHALL use `#/path` URLs that work without server configuration. History mode SHALL use clean `/path` URLs that require server-side routing support.

#### Scenario: Deploying with hash mode
- **WHEN** an app is configured with `Router(mode="hash")`
- **THEN** all `RouterLink` URLs SHALL use the `#/path` format
- **AND** the app SHALL work on any static hosting service without server configuration

#### Scenario: Deploying with history mode
- **WHEN** an app is configured with `Router(mode="history")`
- **THEN** `RouterLink` URLs SHALL use clean `/path` format
- **AND** the server SHALL be configured to redirect all routes to the app's entry point

### Requirement: Route definitions shall support path parameters
Developers SHALL be able to define routes with dynamic segments (e.g., `/users/{id}`) that capture values from the URL and pass them to page components.

#### Scenario: Navigating to a user profile
- **WHEN** a route is defined as `/users/{id}` and the URL is `/users/42`
- **THEN** the page component SHALL receive `path_params={"id": "42"}` in its router context
- **AND** `RouterLink(to="/users/{id}", path_params=id_reactive)` SHALL generate `/users/42`

### Requirement: RouterPage shall support nested children
`RouterPage` SHALL accept an optional `children: list[RouterPage]` (recursive). Child paths SHALL be joined under the parent path (`/docs` + `/guide` → `/docs/guide`). A child with path `""` SHALL be the index route, rendered when the parent path matches exactly. A parent page that has `children` SHALL NOT be rendered as a leaf itself; a bare parent-path request with no index child SHALL fall through to the router-level default. Flat page definitions (no `children`) SHALL behave exactly as before.

#### Scenario: Joined paths
- **WHEN** a page `{path: "/docs", component: DocsLayout, children: [{path: "/guide", component: GuidePage}]}` is defined and the URL is `/docs/guide`
- **THEN** the match chain SHALL be `[DocsLayout, GuidePage]`

#### Scenario: Index route
- **WHEN** `/docs` has an index child `{path: "", component: DocsIndex}` and the URL is `/docs`
- **THEN** the match chain SHALL be `[DocsLayout, DocsIndex]`

#### Scenario: Bare parent without index falls to default
- **WHEN** `/docs` has children but no `""` index child and the URL is exactly `/docs`
- **THEN** the router-level default SHALL be rendered

#### Scenario: Flat routes unchanged
- **WHEN** pages are defined without `children`
- **THEN** matching, rendering, and context SHALL behave exactly as single-level chains

### Requirement: Route context shall provide URL information to page components
Each page component SHALL receive a router context containing the current path, path parameters, query parameters, and navigation state.

#### Scenario: Accessing route information in a component
- **WHEN** a user navigates to `/search?q=python&page=2`
- **THEN** the page component SHALL receive `context.props.path` as the full path
- **AND** `context.props.query` as `{"q": "python", "page": "2"}`
- **AND** `context.props.path_params` as any path parameters

### Requirement: RouterContext path_params shall accumulate ancestor params
The `RouterContext` passed to a level-N component SHALL contain `path_params` merged from levels 0 through N (child wins on name collision). `path` SHALL be the full current path; `query` and `params` (state) SHALL be navigation-level values shared by all levels.

#### Scenario: Child sees ancestor param
- **WHEN** the URL is `/users/42/docs/7` matching `/users/{uid}` → `/docs/{doc_id}`
- **THEN** the leaf component's `context.props.path_params` SHALL contain both `uid` (`"42"`) and `doc_id` (`"7"`)

### Requirement: Navigation shall support passing state between pages
When navigating via `RouterLink`, developers SHALL be able to pass state data that persists across navigation events (accessible via `history.state`).

#### Scenario: Passing data between pages
- **WHEN** a `RouterLink` includes `params` with JSON-serializable data
- **THEN** that data SHALL be stored in `history.state`
- **AND** the destination page SHALL be able to access it via `context.props.params`

### Requirement: The router shall support lazy-loaded route components
Developers SHALL be able to define routes that defer module import until the route is first matched, reducing initial startup time. A `lazy()` helper SHALL accept an absolute module path string (e.g., `"myapp.pages.docs:DocsPage"`) and a `caller_file` parameter, returning a `LazyComponentGenerator` (subclass of `ComponentGenerator`) that defers `importlib.import_module()` until first use.

`LazyComponentGenerator._resolve()` SHALL perform the actual import and cache the result. `_preload()` SHALL resolve without rendering, enabling speculative loading.

The `import_path` parameter in `lazy()` SHALL use an absolute dotted module path. Relative paths (starting with `.`) SHALL NOT be supported.

`lazy()` SHALL validate the `import_path` format at call time, raising `WebComPyRouterException` if the format is invalid (missing `:` separator, empty module path, or empty attribute name). Module existence and attribute type validation SHALL occur at `_resolve()` time (when the module is actually imported).

#### Scenario: Defining a lazy route
- **WHEN** a developer writes `Router({"path": "/docs", "component": lazy("myapp.pages.docs:DocsPage", __file__)})`
- **THEN** the `myapp.pages.docs` module SHALL NOT be imported at startup
- **AND** on first navigation to `/docs`, the module SHALL be imported and `DocsPage` SHALL be rendered

#### Scenario: Invalid import_path format
- **WHEN** a developer writes `lazy("DocsPage", __file__)` (missing module path)
- **THEN** `WebComPyRouterException` SHALL be raised at call time with a descriptive error message

#### Scenario: Lazy route resolves to non-ComponentGenerator
- **WHEN** `lazy("myapp.pages.docs:some_function", __file__)` resolves to a non-`ComponentGenerator` attribute
- **THEN** `WebComPyRouterException` SHALL be raised at resolution time indicating the attribute is not a `ComponentGenerator`

#### Scenario: Preloading a lazy route without rendering
- **WHEN** `_preload()` is called on a `LazyComponentGenerator`
- **THEN** the module SHALL be imported and cached without triggering a render

### Requirement: The router shall auto-preload lazy routes after initial render
When `Router` is created with `preload=True` (the default), the router SHALL automatically preload (resolve) all unresolved lazy routes that have not previously failed after the initial page render completes. In the browser, preloading SHALL be scheduled after the initial render's loading screen is removed, using `setTimeout(0)` to avoid blocking. In non-browser (SSG) environments, preloading SHALL happen immediately during `RouterView._on_set_parent()`.

#### Scenario: Auto-preloading lazy routes in the browser
- **WHEN** a developer creates `Router({"path": "/", "component": HomePage}, {"path": "/docs", "component": lazy("myapp.pages.docs:DocsPage", __file__)}, preload=True)`
- **THEN** after the home page renders and the loading screen is removed, `setTimeout(0)` SHALL be used to import the `myapp.pages.docs` module
- **AND** subsequent navigation to `/docs` SHALL be instant (module already loaded)

#### Scenario: Auto-preloading disabled
- **WHEN** a developer creates `Router(..., preload=False)`
- **THEN** lazy routes SHALL NOT be auto-preloaded after the initial render
- **AND** lazy routes SHALL only be imported on first navigation

#### Scenario: Auto-preloading in SSG
- **WHEN** `Router.preload_lazy_routes()` is called in a non-browser environment
- **THEN** all unresolved lazy routes SHALL be resolved immediately (no `setTimeout`)
- **AND** all page components SHALL be available for SSG rendering

#### Scenario: A lazy route fails to preload
- **WHEN** preloading a `LazyComponentGenerator` fails (e.g., `ModuleNotFoundError`)
- **THEN** the application SHALL NOT crash
- **AND** the `LazyComponentGenerator._resolve_error` flag SHALL be set to `True`
- **AND** other lazy routes SHALL continue to be preloaded without interruption
- **AND** subsequent navigation to that route SHALL attempt resolution again via `_resolve()`

### Requirement: RouterLink shall preload lazy routes on hover
`RouterLink` SHALL bind `mouseenter` and `focus` event handlers (via the `events` parameter, which uses `addEventListener`) that preload the target route resolved by path. `Router` SHALL provide `preload_route(path)` (and retain `_get_component_for_path(path)` returning the target `ComponentGenerator`), and `RouterPage` SHALL accept an optional `resources: Sequence[str]` field declaring package-relative resource paths required by that route level. When preloading a target path, the router SHALL invoke `_preload()` on any unresolved `LazyComponentGenerator` in the matched route chain and, when a browser `ResourcePort` and `AsyncSchedulerPort` are present in the active DI scope, schedule `ResourcePort.preload(resources)` asynchronously for the deduplicated resource paths declared across matched chain levels.

#### Scenario: Hovering over a RouterLink with a lazy route
- **WHEN** a user hovers over a `RouterLink` whose target component is a `LazyComponentGenerator`
- **THEN** `_preload()` SHALL be called on the `LazyComponentGenerator`
- **AND** the module SHALL begin importing in the background
- **AND** navigation to that route SHALL use the cached import if it has completed

#### Scenario: Hovering or focusing a RouterLink preloads declared route resources
- **WHEN** a user hovers (`mouseenter`) or focuses (`focus`) a `RouterLink` targeting a route whose `RouterPage` chain declares `resources=["documents/a.md"]`
- **THEN** `ResourcePort.preload(["documents/a.md"])` SHALL be scheduled asynchronously in the browser environment
- **AND** subsequently navigating to that route SHALL consume the preloaded resource from cache without waiting on a second network round trip

#### Scenario: Hovering over a RouterLink with an eager route
- **WHEN** a user hovers over a `RouterLink` whose target component is a regular `ComponentGenerator` with no declared `resources`
- **THEN** no additional module import or resource preload SHALL be performed

### Requirement: RouterLink shall support active-state styling
`RouterLink` SHALL accept optional keyword arguments `active_class: str | SignalBase[str] | None = None` and `exact: bool = False`. While the link's target path matches the current route, the rendered anchor SHALL include the active class in its `class` attribute and SHALL carry `aria-current="page"`; when not active, neither SHALL be present. When `active_class` is `None`, the link SHALL render exactly as before (no subscription, no matching).

Matching SHALL compare path portions only (query string ignored). With `exact=False` (default), a target `T` matches current path `C` when `C == T` or `C` starts with `T + "/"`. Both `C` and `T` SHALL be normalized (leading slash, no trailing slash) before comparison, so `to="/docs"` matches the current path `/docs/`. The root target `/` SHALL always be matched exactly. With `exact=True`, only `C == T` matches. When no route matches (`current_match is None`), the link SHALL NOT be active.

Active state SHALL be reactive: after any client-side navigation, affected links SHALL update their attributes without user code. The initial SSR/SSG render SHALL compute active state from the request path so generated HTML is already correct.

#### Scenario: Prefix match activates parent link
- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docs/getting-started`
- **THEN** the anchor's `class` SHALL include `active`
- **AND** the anchor SHALL carry `aria-current="page"`

#### Scenario: Segment boundary prevents false positives
- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docsx`
- **THEN** the anchor SHALL NOT include `active` and SHALL NOT carry `aria-current`

#### Scenario: Trailing slash normalization
- **GIVEN** a `RouterLink` with `to="/docs"` and `active_class="active"`
- **WHEN** the current route is `/docs/` (trailing slash)
- **THEN** the anchor SHALL include `active`

#### Scenario: Root link matches exactly
- **GIVEN** a `RouterLink` with `to="/"` and `active_class="active"`
- **WHEN** the current route is `/about`
- **THEN** the anchor SHALL NOT include `active`

#### Scenario: Exact matching
- **GIVEN** a `RouterLink` with `to="/docs"`, `active_class="active"`, and `exact=True`
- **WHEN** the current route is `/docs/getting-started`
- **THEN** the anchor SHALL NOT include `active`

#### Scenario: Query string ignored
- **GIVEN** a `RouterLink` with `to="/search"` and `active_class="active"`
- **WHEN** the current route is `/search?q=python`
- **THEN** the anchor SHALL include `active`

#### Scenario: Reactive update on navigation
- **GIVEN** two links with `active_class`, pointing to `/a` and `/b`, rendered while on `/a`
- **WHEN** the user navigates to `/b`
- **THEN** the `/a` link SHALL lose the active class and `aria-current`
- **AND** the `/b` link SHALL gain them

#### Scenario: SSR renders correct initial state
- **GIVEN** a page with a `RouterLink` to `/about` with `active_class="active"`
- **WHEN** the page is server-rendered for request path `/about`
- **THEN** the generated HTML SHALL already include `class` containing `active` and `aria-current="page"`

### Requirement: RouterView shall be a DynamicElement (not an Element)
`RouterView` SHALL extend `DynamicElement` instead of `Element`. This removes the unnecessary `<div webcompy-routerview>` wrapper from the DOM and provides the `_on_set_parent()` lifecycle hook. In non-browser environments, `_on_set_parent()` SHALL schedule auto-preload. In browser environments, auto-preload SHALL be deferred until after the initial render completes and the loading indicator is removed.

#### Scenario: RouterView does not produce a DOM node
- **WHEN** a `RouterView` is rendered in the browser
- **THEN** it SHALL NOT create a `<div>` element
- **AND** the matched page component SHALL be positioned directly in the parent node
- **AND** `RouterView._on_set_parent()` SHALL initialize children and, in non-browser environments, schedule lazy route preloading

#### Scenario: RouterView SSG output
- **WHEN** `generate_html()` produces output containing a `RouterView`
- **THEN** the output SHALL NOT contain a `<div webcompy-routerview>` wrapper
- **AND** the route content SHALL be rendered directly without an extra `<div>`

### Requirement: RouterView shall render its chain level by ancestor depth
`RouterView` SHALL determine its depth by counting `RouterView` ancestors in the element tree (computed at match time, not in `_on_set_parent`, where the parent chain is incomplete during component setup). A depth-N `RouterView` SHALL render the component at chain level N of the current match. If the chain has N or fewer levels, the `RouterView` SHALL render nothing (not an error). Multiple `RouterView`s at the same depth SHALL each render their level of the single current match.

#### Scenario: Layout with nested view
- **WHEN** the URL is `/docs/guide` matching chain `[DocsLayout, GuidePage]`
- **THEN** the root `RouterView` (depth 0) SHALL render `DocsLayout`
- **AND** the `RouterView` inside `DocsLayout` (depth 1) SHALL render `GuidePage`

#### Scenario: View deeper than chain renders empty
- **WHEN** a depth-2 `RouterView` exists but the match chain has 2 levels
- **THEN** it SHALL render nothing and SHALL NOT raise

### Requirement: Chain levels shall be reused only on identical match
For each chain level, the mounted component instance SHALL be preserved across a navigation only when the level's route record, the accumulated `path_params` (levels 0..N), and the `query` dict are all identical to the previous navigation. Otherwise, that level and all deeper levels SHALL be destroyed and re-created. Preservation SHALL use signal identity (the same instance object), so no re-render or setup re-execution occurs for preserved levels. When a level is re-created, its descendants SHALL NOT be instantiated transiently before the remounting ancestor destroys the old subtree — each level SHALL be re-created at most once per navigation.

#### Scenario: Sibling navigation preserves parent
- **WHEN** navigating from `/docs/guide` to `/docs/api` (chain level 0 identical: `DocsLayout`, no params, same query)
- **THEN** the `DocsLayout` instance SHALL be preserved (its state, scroll, and open UI persist)
- **AND** level 1 SHALL be destroyed and re-created as `ApiPage` (setup runs)

#### Scenario: Param change remounts the level
- **WHEN** navigating from `/docs/api/x` to `/docs/api/y` with route `/docs/api/{name}`
- **THEN** level 0 (`DocsLayout`) SHALL be preserved (its accumulated params are unchanged)
- **AND** level 1 (`ApiPage`) SHALL be destroyed and re-created with fresh context (setup re-runs)

#### Scenario: Query change remounts
- **WHEN** navigating from `/docs/guide?tab=a` to `/docs/guide?tab=b`
- **THEN** the level rendering `GuidePage` SHALL be remounted (query is part of context identity)

#### Scenario: Ancestor param change remounts descendants
- **WHEN** navigating from `/users/1/docs` to `/users/2/docs`
- **THEN** the `/users/{uid}` level and ALL deeper levels SHALL be remounted

#### Scenario: Descendant levels are re-created once per navigation
- **WHEN** a query or ancestor-param change remounts an ancestor level
- **THEN** the ancestor and each descendant level SHALL be re-created exactly once
- **AND** no transient duplicate instance SHALL be created for any descendant level (setup SHALL NOT run twice for the same navigation)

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

### Requirement: RouterView shall subscribe through its own holder Computed

Each `RouterView` SHALL subscribe to `router.current_match` through its OWN holder `Computed` (`self._level_match = Computed(lambda: router.current_match.value)`) rather than registering directly on the shared `router.current_match`. The holder SHALL keep the view's subscription local to the view's lifetime — destroying the view SHALL destroy only its holder edge — and SHALL preserve per-view notification semantics.

#### Scenario: View destruction removes only its own subscription

- **WHEN** a `RouterView` is destroyed while other views at other depths remain mounted
- **THEN** the destroyed view's holder `Computed` edge SHALL be removed from `router.current_match`
- **AND** the remaining views' subscriptions SHALL continue to receive notifications

### Requirement: Nested routes shall integrate with lazy loading, hooks, and SSG
Lazy components (`lazy()`) SHALL be allowed at any tree level; preloading SHALL traverse the whole tree, deduplicating a `LazyComponentGenerator` shared by multiple sibling branches (preloaded at most once per traversal). Already-resolved lazy generators SHALL be re-registered into the active render-context component store on every resolution (idempotent by name), so a lazy component resolved during an earlier request remains registered in later requests' fresh stores. Router hooks SHALL fire once per navigation (not per level). `Router._clone_for_request()` SHALL copy the navigation hook registrations so hooks registered on `app.router` exist on the injected per-request router.

#### Scenario: Lazy child preloads on hover
- **WHEN** a child route uses `lazy("app.pages.guide:GuidePage", __file__)` and a `RouterLink` to its full path is hovered
- **THEN** the child module SHALL preload (existing hover behavior, resolved through the flattened routes)

#### Scenario: Hooks fire once
- **WHEN** navigating from `/docs/guide` to `/docs/api`
- **THEN** `before_route_change` and `after_route_change` SHALL each fire exactly once

#### Scenario: SSG renders nested paths
- **WHEN** `webcompy generate` runs with history-mode nested routes `/docs` → `["", "/guide"]`
- **THEN** static HTML SHALL be produced for `/docs/` and `/docs/guide/`, each with the full chain rendered

#### Scenario: SSG expands nested dynamic parents
- **WHEN** a nested route has a dynamic parent with `path_params` (e.g., `/users/{uid}` → `/docs` with `path_params=[{"uid": "alice"}, {"uid": "bob"}]`)
- **THEN** `webcompy generate` SHALL produce one page per merged ancestor/leaf variant (`/users/alice/docs/` and `/users/bob/docs/`)
- **AND** `path_params` of multiple dynamic levels SHALL expand as the Cartesian product (child wins on name collision)
- **AND** flat routes SHALL keep the previous single-level expansion unchanged

### Requirement: A default page shall be shown when no route matches
When the current URL does not match any defined route, the router SHALL render a default component or display "Not Found".

#### Scenario: Navigating to an undefined route
- **WHEN** the URL matches no defined route and no default component is provided
- **THEN** the text "Not Found" SHALL be displayed

#### Scenario: Navigating to an undefined route with a default component
- **WHEN** the URL matches no defined route and a default component is provided
- **THEN** the default component SHALL be rendered with the current path and query information

### Requirement: ComponentGenerator private attributes shall use single-underscore naming
`ComponentGenerator` SHALL use single-underscore private attributes (`_name`, `_id`, `_style`, `_registered`, `_component_def`) instead of name-mangled attributes (`__name`, `__id`, etc.). `ComponentStore` SHALL use `_components` instead of `__components`. This enables `LazyComponentGenerator` (a subclass) to access and delegate to these attributes properly. This is a behavior-preserving refactor with no public API change.

#### Scenario: Subclass accessing ComponentGenerator attributes
- **WHEN** `LazyComponentGenerator` subclasses `ComponentGenerator`
- **THEN** it SHALL be able to read and write `_name`, `_id`, `_style`, `_registered`, `_component_def` on the parent class

### Requirement: Router receives HistoryPort via constructor
`Router` SHALL accept a `HistoryPort` instance as a constructor parameter rather than creating a `Location` internally.

#### Scenario: Router constructed with HistoryPort
- **WHEN** `Router(pages..., history=history_port)` is instantiated
- **THEN** `self._history` SHALL reference the provided `HistoryPort`
- **AND** `Router.__set_path__` SHALL delegate to `self._history.navigate()`

### Requirement: Location class removed
The `Location` class SHALL be removed. All path state and navigation functionality SHALL be provided by `HistoryPort`.

#### Scenario: HistoryPort replaces Location references
- **WHEN** code previously used `Location.__set_path__`
- **THEN** it SHALL use `HistoryPort.navigate()` instead

### Requirement: _browser/ directory removed
The `webcompy/_browser/` directory SHALL be fully deleted. All remaining `browser` references in Router files SHALL be migrated to `context.window.*` or port injection.

#### Scenario: _browser/ directory does not exist
- **WHEN** the framework is installed and imported
- **THEN** `webcompy/_browser/` SHALL not exist on disk

#### Scenario: Router files use context.window instead of browser
- **WHEN** Router files need window-level browser APIs
- **THEN** they SHALL access them via `pyscript.context.window` instead of the removed `browser` object

### Requirement: use_router shall provide typed router access via DI
`use_router()` SHALL be a composable function that returns the Router instance by calling `inject()` with the framework's router DI key. It SHALL raise `InjectionError` if no router is provided (i.e., the app was created without a router).

#### Scenario: Using use_router in a component
- **WHEN** a component setup function calls `use_router()`
- **AND** the app was created with a router
- **THEN** the Router instance SHALL be returned

#### Scenario: Using use_router without a router
- **WHEN** a component setup function calls `use_router()`
- **AND** the app was created without a router
- **THEN** `InjectionError` SHALL be raised

#### Scenario: use_router is a thin inject wrapper
- **WHEN** a developer inspects the `use_router` implementation
- **THEN** it SHALL be equivalent to `return inject(RouterKey)` where `RouterKey` is the framework's public router DI key

### Requirement: RouterView shall wrap each chain level in an implicit error boundary

Each route level component rendered by a `RouterView` SHALL be contained in an implicit error boundary (see the `error-handling` capability) whose fallback renders nothing. A failure in one level SHALL NOT destroy or unmount ancestor levels. The implicit boundary SHALL reset on navigation when in error state, so re-navigating (including re-selecting the current route) retries the level. The implicit boundary SHALL NOT alter the level-reuse rule: identity comparison, instance preservation, and remount semantics are unchanged; error state exists only on the boundary wrapping a preserved instance and is cleared by the navigation reset.

#### Scenario: Level failure isolated
- **WHEN** the component at chain level N raises during render
- **THEN** levels 0..N-1 (layouts) SHALL remain mounted with their state intact
- **AND** level N's view SHALL render empty

#### Scenario: Navigation resets errored level
- **WHEN** level N is in implicit-boundary error state and a navigation occurs that preserves level N's identity
- **THEN** the implicit boundary SHALL reset and level N SHALL attempt to render again

#### Scenario: Remount drops error state
- **WHEN** a navigation changes level N's identity (param change)
- **THEN** the new level-N instance SHALL render with no residual error state

### Requirement: RouterView hydration shall adopt prerendered route content

During browser hydration, `RouterView._hydrate_node()` SHALL create the routed component for the current match (as its render does) and SHALL hydrate it through the standard `DynamicElement` hydration pass: the child (route boundary → page component) SHALL be adopted from the prerendered DOM when the structures match, and its hydration render SHALL be scheduled through the `ASYNC_SCHEDULER_PORT_KEY`. Prerendered route content SHALL NOT be removed from the DOM by hydration's node-count cleanup: because hydration creates the routed component before the parent container reconciles its child counts, the route content SHALL be accounted for and preserved.

#### Scenario: Sync route page SSR nodes survive hydration
- **WHEN** the browser hydrates an SSR page whose route component is synchronous
- **THEN** the prerendered DOM nodes of the route subtree SHALL be adopted (remain in the document)
- **AND** the route component's hydration render SHALL complete its reactive setup

#### Scenario: Async route page SSR nodes survive hydration
- **WHEN** the browser hydrates an SSR page whose route component is async (`await` during setup, e.g., markdown loading)
- **THEN** the prerendered route DOM SHALL remain in the document while the async setup resolves
- **AND** after resolution, the prerendered nodes SHALL be adopted (lazily) rather than removed and rebuilt
- **AND** no removal of the route content SHALL occur during the hydration pass itself

#### Scenario: Route content is present when the loading indicator is removed
- **WHEN** `app.run()` hydrates a page and the scheduler drain runs before loading-indicator removal
- **THEN** the routed content SHALL already be in the DOM at the moment the loading indicator is removed

### Requirement: Hydrated route components shall complete setup via the hydration render

The hydration render of a route component SHALL execute the component's render path (including lifecycle hook registration and any `use_async`/`use_computed` wiring NOT restored from the transfer payload) on top of the adopted DOM, preserving the interactive-update guarantee that led nested-routes to schedule renders explicitly. Adopted (mounted) state SHALL NOT cause the hydration render to be skipped.

#### Scenario: Interactive updates work on an adopted hydrated page
- **WHEN** a route component's SSR DOM was adopted during hydration
- **AND** a user interaction changes a signal-driven part of the page after hydration
- **THEN** the DOM SHALL update reactively (no silently dead controls)

#### Scenario: on_before_rendering/on_after_rendering fire once during hydration render
- **WHEN** a route component defines `on_before_rendering` / `on_after_rendering` hooks
- **AND** its SSR DOM was adopted during hydration
- **THEN** the hooks SHALL fire exactly once for the hydration render

### Requirement: RouterPage shall support per-route prerender overrides with nested inheritance

`RouterPage` SHALL accept an optional `prerender: bool` field overriding the global build-time `prerender` setting for that route branch. `Router` SHALL validate that any provided `prerender` value is strictly a `bool` (`isinstance(value, bool)`), raising `WebComPyRouterException` otherwise. For nested route chains, `Router` SHALL resolve the effective per-route override by walking the matched chain from outermost ancestor to leaf node and selecting the last (innermost) explicit boolean value. When no node in a chain specifies `prerender`, the route's effective override SHALL be `None` (deferring to build configuration).

#### Scenario: Non-boolean prerender field fails at Router construction
- **WHEN** a `RouterPage` passes a non-boolean `prerender` value such as `"static"` or `1` (note: in Python `1` is not a `bool`, whereas `True`/`False` are valid booleans)
- **THEN** `Router` initialization SHALL raise `WebComPyRouterException`

#### Scenario: Nested routes inherit ancestor prerender override unless overridden by a child
- **WHEN** a parent route `/admin` sets `prerender=False` and has child routes `""` (no `prerender` key) and `"/help"` (`prerender=True`)
- **THEN** `/admin` SHALL resolve an effective override of `False`
- **AND** `/admin/help` SHALL resolve an effective override of `True`

### Requirement: [REQ-ROUTER-001] Dual Official Route Registration APIs with Unified `RouterPage` IR

`Router` SHALL support both the existing declarative dictionary-table API (`Router(*pages: RouterPage, ...)`) and the imperative/decorator API (`@router.page`, `router.add_page`, `router.add_lazy_page`, `router.include_router`, `@router.not_found`) as first-class official APIs. Both registration paths MUST normalize into the same internal `RouterPage` list (`_pages`), and callers MUST be able to freely mix dictionary-table pages and decorator/imperative registrations on the same `Router` instance.

#### Scenario: Mixing dictionary-table pages and decorator pages on one Router

- **WHEN** a `Router` is instantiated with `RouterPage(path="/legacy", component=LegacyPage)` and subsequently registers `@router.page("/modern")` and `router.include_router(sub)`
- **THEN** the compiled route table SHALL contain `/legacy`, `/modern`, and all routes from `sub` in registration order, and navigation, `RouterView`, `RouterLink`, and SSG SHALL treat them identically

### Requirement: [REQ-ROUTER-002] Lazy Route Compilation and Subclass-Compatible Properties

`Router` SHALL maintain a mutable internal `_pages: list[RouterPage]` list and a `_dirty: bool` flag. Mutating routes (`add_page`, `add_lazy_page`, `include_router`) MUST mark `_dirty = True`, and accessing `__routes__`, `__chains__`, or `__route_variants__` MUST lazily compile routes once via `_ensure_compiled()` and cache the results until the next mutation. `__pages__`, `__routes__`, `__chains__`, and `__route_variants__` MUST be exposed as `@property` getters paired with `@*.setter` methods so `Router` subclasses that directly assign `self.__routes__ = []` remain backward-compatible. `WebComPyApp.routes` MUST dynamically read `self._router.__routes__` rather than holding a constructor-time snapshot.

#### Scenario: Routes registered after WebComPyApp creation are visible to app.routes

- **WHEN** `app = WebComPyApp(router=router)` is created before `@router.page("/late")` is registered
- **THEN** accessing `app.routes` SHALL trigger lazy compilation and include `"/late"` without requiring `WebComPyApp` reconstruction

#### Scenario: Router subclass directly assigning `__routes__` succeeds

- **WHEN** a subclass of `Router` assigns `self.__routes__ = []` in `__init__` or a method
- **THEN** the property setter SHALL accept the assignment without raising `AttributeError`

### Requirement: [REQ-ROUTER-003] `@page`, `add_page`, and `add_lazy_page` Registration Contract

Both `Router` and `SubRouter` SHALL provide `@page(path, *, custom_element_name=None, display=None, path_params=None, meta=None, resources=None, prerender=None)`, `add_page(path, component, ...)`, and `add_lazy_page(path, import_path, caller_file, *, path_params=None, meta=None, resources=None, prerender=None)`. `@page` MUST accept either a raw sync/async setup function or an existing `ComponentGenerator` and MUST return a `ComponentGenerator` so attributes such as `.scoped_style` and direct unit-test invocation continue working. Passing a pre-decorated `ComponentGenerator` MUST NOT double-wrap it; simultaneously passing `custom_element_name` or `display` with a pre-decorated `ComponentGenerator` MUST raise `WebComPyRouterException`.

#### Scenario: Raw function decorated with `@router.page` returns a usable ComponentGenerator

- **WHEN** a raw sync or async function `home(context: ComponentContext[RouterContext])` is decorated with `@router.page("/")`
- **THEN** the returned object SHALL be a `ComponentGenerator` registered under `"/"`, supporting `.scoped_style` assignment and rendering via `RouterView`

#### Scenario: Pre-decorated ComponentGenerator passed with conflicting element options fails closed

- **WHEN** a `ComponentGenerator` created via `@define_component(custom_element_name="custom-home")` is passed to `@router.page("/", custom_element_name="other-home")` or `@router.page("/", display="block")`
- **THEN** registration SHALL raise `WebComPyRouterException` without modifying `_pages`

#### Scenario: Lazy page registered via `add_lazy_page`

- **WHEN** `sub.add_lazy_page("/heavy", "myapp.pages.heavy:HeavyPage", __file__, resources=["data.json"])` is called and `sub` is included on `router`
- **THEN** the compiled route SHALL store a `LazyComponentGenerator` supporting `router.preload_lazy_routes()` and hover preloading

### Requirement: [REQ-ROUTER-004] Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility

Route decorators (`@page`, `@layout`, `@not_found`) MUST statically require raw functions to accept a single `ComponentContext[RouterContextT]` parameter where `RouterContextT` is bound to `TypedRouterContext[Any, Any, Any]` (covering `RouterContext` and `create_typed_route()` context types), and MUST reject functions taking `ComponentContext[None]`, `ComponentContext[int]`, or zero arguments under `pyright`. Because `ComponentGenerator[PropsType]` is invariant in `PropsType`, `add_page`, `SubRouter.__init__(layout=...)`, and `include_router(layout=...)` MUST accept `ComponentGenerator[RouterContextT]` generically so concrete components created via `create_typed_route()` pass static type checking with zero errors.

#### Scenario: Static type contract accepts valid signatures and rejects invalid signatures

- **WHEN** `pyright` checks sync/async `ComponentContext[RouterContext]` functions, `create_typed_route()` components, and invalid functions (`ComponentContext[None]`, `ComponentContext[int]`, zero-arg `def bad()`) passed to `@router.page`, `@sub.layout`, or `@router.not_found`
- **THEN** all valid signatures SHALL produce 0 type errors and all invalid signatures SHALL produce type errors

### Requirement: [REQ-ROUTER-005] Path-Derived Custom Element Naming and Cross-Module Function Name Isolation

When a raw function is passed to `@page`, `@sub.layout`, or `@router.not_found` without an explicit `custom_element_name`, the router MUST deterministically derive a valid custom element name matching `^[a-z][a-z0-9._-]*$` with at least one hyphen according to the following decision table:

| Decorator | Effective Path (`SubRouter.prefix` + `path`) | Derived Custom Element Name | Rule |
| :--- | :--- | :--- | :--- |
| `@page` | `"/"` or `""` | `"home-page"` | Root default |
| `@page` | `"/user/status"` | `"user-status-page"` | `/` -> `-`, lowercase, append `-page` |
| `@page` | `"/users/{id}"` or `"/users/{userId}"` | `"users-id-page"` / `"users-user-id-page"` | Strip `{}` braces, convert `_` and camelCase to `-`, append `-page` |
| `@page` | `"/404"` or `"/2026/news"` | `"page-404"` / `"page-2026-news"` | Non-alphabetic leading character -> prepend `"page-"` |
| `@sub.layout` | `prefix="/documents"` | `"documents-layout"` | Prefix kebab-case + `"-layout"` |
| `@sub.layout` | `prefix=""` or `"/"` | `"root-layout"` | Empty prefix default |
| `@router.not_found` | N/A | `"not-found-page"` | Fixed default |

To prevent false `ComponentStore` duplicate-name errors when separate modules define identically named functions (e.g., `def index(...)`), `_resolve_route_component` MUST assign the derived custom element name as the component's internal `_name`. Genuine custom element tag collisions (e.g., `/users/id` and `/users/{id}` both deriving `users-id-page`) MUST raise an error guiding the caller to pass an explicit `custom_element_name`.

#### Scenario: Two modules define `def index` under different prefixes without collision

- **WHEN** `SubRouter(prefix="/docs")` and `SubRouter(prefix="/blog")` each decorate a function named `def index(context: ComponentContext[RouterContext])` with `@sub.page("")`
- **THEN** they SHALL register cleanly as `"docs-page"` and `"blog-page"` with no duplicate component name error

#### Scenario: Numeric-leading path and dynamic path parameter derive valid tags

- **WHEN** `@router.page("/2026/news")` and `@router.page("/users/{user_id}")` are registered without `custom_element_name`
- **THEN** their generated custom element names SHALL be `"page-2026-news"` and `"users-user-id-page"`

### Requirement: [REQ-ROUTER-006] `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix)

`SubRouter(*pages, prefix="", layout=None, path_params=None, meta=None, resources=None, prerender=None)` SHALL be exported from `webcompy.router` and support `@sub.layout` (both bare `@sub.layout` and parameterized `@sub.layout(...)`). When included via `include_router(sub, ...)`, `SubRouter` MUST expand according to whether an effective `layout` is present:

| Effective `layout` | Expansion Mode | Resulting `RouterPage` Structure |
| :--- | :--- | :--- |
| Present (`SubRouter.layout` or `include_router(..., layout=...)`) | Nested `RouterView` mode | Single parent `RouterPage(path=effective_prefix, component=effective_layout, children=[...], ...)` producing multi-level `ChainEntry` chains |
| `None` | Flat prefix mode | Each child route's path is prefixed with `effective_prefix` and emitted as a flat `RouterPage` |

#### Scenario: SubRouter with layout produces nested RouterView chain

- **WHEN** `docs = SubRouter(prefix="/docs")` defines `@docs.layout` and `@docs.page("/{slug}")`, and is included via `router.include_router(docs)`
- **THEN** navigating to `"/docs/intro"` SHALL match a 2-level chain `[DocsLayout, ArticlePage]` preserving `DocsLayout` across sibling navigations

#### Scenario: SubRouter without layout expands flat prefixed routes

- **WHEN** `api = SubRouter(prefix="/v1")` defines `@api.page("/users")` with no layout and is included via `router.include_router(api)`
- **THEN** navigating to `"/v1/users"` SHALL match a 1-level chain `[UsersPage]` at `"/v1/users"`

### Requirement: [REQ-ROUTER-007] `SubRouter` Group Default Inheritance, Include-Time Overrides, and Recursive Nesting

In flat prefix mode, group-level `prerender`, `meta`, `resources`, and `path_params` defined on a `SubRouter` MUST propagate to child routes without overriding explicit child values (`meta` merges shallowly parent-first with child keys winning; `path_params` (`list[dict[str, str]]`) merges via Cartesian product parent-first with child keys winning, matching `Router._compute_route_variants()`; `prerender` inherits only when child `prerender is None`; `resources` merges parent-first without duplicates). `include_router(sub, *, prefix="", layout=None, path_params=None, meta=None, resources=None, prerender=None)` MUST allow the parent to prepend an additional `prefix` and override/merge group settings at include time. `SubRouter.include_router(child_sub)` MUST support arbitrary recursive nesting and MUST raise `WebComPyRouterException` on self-inclusion or circular `SubRouter` graphs.

#### Scenario: Multi-level nested SubRouters with include-time prefix and prerender override

- **WHEN** `child = SubRouter(prefix="/v2")` has `@child.page("/items")`, `parent = SubRouter(prefix="/api", prerender=False)` calls `parent.include_router(child)`, and `router.include_router(parent, prefix="/app")`
- **THEN** the compiled route SHALL resolve at `"/app/api/v2/items"` with `prerender == False`

#### Scenario: Self-inclusion or cyclic SubRouter raises WebComPyRouterException

- **WHEN** `sub.include_router(sub)` is called (or `a.include_router(b)` followed by `b.include_router(a)`)
- **THEN** `WebComPyRouterException` SHALL be raised

### Requirement: [REQ-ROUTER-008] `@router.not_found` Fallback Registration

`Router` SHALL provide `@router.not_found` supporting both bare (`@router.not_found`) and parameterized (`@router.not_found(custom_element_name=..., display=...)`) syntax to register the fallback component used when no route matches. The decorator MUST return the resulting `ComponentGenerator`, avoid double-wrapping pre-decorated `ComponentGenerator` instances, and default `custom_element_name` to `"not-found-page"`.

#### Scenario: Bare and parameterized `@router.not_found` render on unmatched paths

- **WHEN** `@router.not_found` decorates `def missing(context: ComponentContext[RouterContext])`
- **THEN** the component SHALL receive default custom element name `"not-found-page"` and SHALL render whenever navigation targets an unmatched path

### Requirement: [REQ-ROUTER-009] Request-Scoped Router Clones Preserve Dynamically Registered Routes

`Router._clone_for_request()` MUST clone all dynamically registered `_pages` (from `@page`, `add_page`, `add_lazy_page`, and `include_router`) as well as the fallback registered via `@router.not_found`, so SSR and per-request DI clones resolve identical routes to the root `Router`.

#### Scenario: SSR render resolves decorator and SubRouter routes via request clone

- **WHEN** `ServerRenderContext` renders a path registered via `@router.page` or `router.include_router(sub)`
- **THEN** the rendered HTML SHALL contain the matched page's custom element tag and content

### Requirement: [REQ-ROUTER-010] `webcompy-cli` SSG and Prebuild Compatibility

Lazy compilation and `SubRouter` expansion MUST remain 100% compatible with `webcompy-cli` (`_generate.py` and `_prebuild.py`) without modifying CLI code: `app.routes`, `router.__route_variants__`, `router.__chains__`, `router.get_route_prerender(index)`, and `router.preload_lazy_routes()` MUST reflect all decorator- and `SubRouter`-registered routes including group-inherited `prerender` flags and `resources`.

#### Scenario: Route variants and prerender flags reflect SubRouter group defaults

- **WHEN** `SubRouter(prefix="/docs", prerender=True, resources=["index.json"])` registers `@docs.page("/{slug}", path_params=[{"slug": "a"}, {"slug": "b"}])` and is included on `router`
- **THEN** `router.__route_variants__` SHALL expand `"/docs/a"` and `"/docs/b"` with `get_route_prerender()` returning `True`
