## ADDED Requirements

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
