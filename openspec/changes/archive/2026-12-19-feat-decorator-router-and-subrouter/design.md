# Design: Decorator-Based Router API, `SubRouter`, and Lazy Compilation

## Context

WebComPy's router compiles a tree of `RouterPage` dictionaries into flat matched routes (`__routes__`), nested component chains (`__chains__`), and SSG/prebuild variants (`__route_variants__`). Previously, `Router.__init__()` compiled routes eagerly at construction time and `WebComPyApp.__init__()` captured `self._router_pages = router.__routes__` as a static snapshot.

Introducing FastAPI-style decorators (`@router.page(...)`, `@sub.layout`, `router.include_router(sub)`) means routes are registered *after* `Router(...)` and `SubRouter(...)` are constructed—and potentially even after `WebComPyApp(router=router)` is instantiated. At the same time, WebComPy must preserve 100% compatibility with:

- Existing dictionary-table `Router(*pages: RouterPage, ...)` definitions and data-driven manifests (`docs_app/docs_manifest.py`).
- Existing `RouterView`, `RouterLink`, `LazyComponentGenerator`, and `webcompy-cli` (`_generate.py`, `_prebuild.py`).
- Static type checking via `pyright` (strict mode, including `create_typed_route()` concrete `ComponentGenerator` instances) and `pydoclint` (`DOC502`).
- Existing `Router` subclasses in tests/user code that assign `__routes__` directly.

## Goals / Non-Goals

### Goals

1. Unify dictionary-table and decorator/imperative registration onto a single internal `RouterPage` IR with lazy compilation.
2. Separate app-level routing runtime concerns (`Router`) from modular route grouping (`SubRouter`) via a shared internal `_RouteCollector` base class.
3. Enforce strict `ComponentContext[TypedRouterContext[Any, Any, Any]]` typing on route decorators while allowing concrete `ComponentGenerator[RouterContextT]` objects.
4. Derive deterministic, spec-compliant kebab-case custom element names from effective paths when `custom_element_name` is omitted, preventing cross-module function name collisions (`def index`).
5. Provide verb-named hook registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) without breaking existing hook list attributes.

### Non-Goals

- Individual path/query argument injection into page functions.
- Scoped per-`SubRouter` navigation hooks or middleware.
- Modifying `webcompy-cli` SSG/Prebuild pipelines.
- Replacing `ComponentStore` duplicate-tag detection.

## Decisions

### 1. Single IR (`_pages: list[RouterPage]`) with Lazy Compilation & Subclass-Safe Property Setters

- `Router` stores registered `RouterPage` entries in `self._pages: list[RouterPage]` and tracks compilation state with `self._dirty: bool`.
- Any mutation (`add_page`, `add_lazy_page`, `include_router`) sets `self._dirty = True`.
- `_ensure_compiled()` runs `_generate_routes()` only when `self._dirty` is `True`, caches `_routes_cache`, `_chains_cache`, and `_route_variants_cache`, and resets `self._dirty = False`.
- `__pages__`, `__routes__`, `__chains__`, and `__route_variants__` are exposed as `@property` getters with paired `@*.setter` methods.
  - **Spike finding**: `tests/test_plugin_system.py` defines a `BadRouter(Router)` subclass that executes `self.__routes__ = []`. Without `@*.setter`, converting `__routes__` to a read-only property breaks existing subclass patterns. Setting `__pages__` updates `_pages` and marks `_dirty = True`; setting `__routes__`, `__chains__`, or `__route_variants__` updates the corresponding cache directly.
- `WebComPyApp.__init__` drops `self._router_pages`; `WebComPyApp.routes` dynamically returns `self._router.__routes__ if self._router is not None else None`.
- `_clone_for_request()` copies `self._pages` and the three hook lists (`before_route_change`, `after_route_change`, `on_route_error`) so request-scoped clones see all decorator-registered routes and hooks.

### 2. Class Hierarchy: `_RouteCollector` -> `Router` / `SubRouter`

- `_RouteCollector` implements:
  - `page(path, *, custom_element_name=None, display=None, path_params=None, meta=None, resources=None, prerender=None)`
  - `add_page(path, component, *, custom_element_name=None, display=None, path_params=None, meta=None, resources=None, prerender=None)`
  - `add_lazy_page(path, import_path, caller_file, *, path_params=None, meta=None, resources=None, prerender=None)`
  - `include_router(sub_router, *, prefix="", layout=None, path_params=None, meta=None, resources=None, prerender=None)`
- `SubRouter(_RouteCollector)` adds:
  - Constructor arguments: `*pages: RouterPage`, `prefix: str = ""`, `layout: ComponentGenerator[RouterContextT] | None = None`, `path_params`, `meta`, `resources`, `prerender`.
  - `@sub.layout` / `@sub.layout(custom_element_name=..., display=...)` decorator attaching the layout component (rejecting duplicate layout registration unless explicitly replaced or raising `WebComPyRouterException`—see spec).
  - `_build_pages(...)` implementing two-mode expansion:
    - **Layout mode (`effective_layout is not None`)**: Produces a single parent `RouterPage(path=effective_prefix, component=effective_layout, children=[...], ...)` so `RouterView` nesting, layout preservation across sibling navigations, and per-level error boundaries work identically to dictionary `children`.
    - **Flat prefix mode (`effective_layout is None`)**: Prepends `effective_prefix` to each child route's path and propagates group-level `prerender` (when child is `None`), `resources` (merged parent-first with deduplication or child override), `meta` (shallow merge `{**parent_meta, **child_meta}`), and `path_params` (`list[dict[str, str]]`, merged via Cartesian product `[{**p, **c} for p in parent_params for c in child_params]` with child keys winning, matching `Router._compute_route_variants()`).
  - Self-inclusion (`sub.include_router(sub)`) and circular `SubRouter` graphs raise `WebComPyRouterException`.
- Both `Router` and `SubRouter` expose thin delegating public methods (`page`, `add_page`, `add_lazy_page`, `include_router`) forwarding to `_RouteCollector` internal helpers so `scripts/_api_surface.py` AST inspection documents all public methods on both classes without duplicating logic.

### 3. Typing Contract & `ComponentGenerator` Invariance

- `RouterContextT = TypeVar("RouterContextT", bound=TypedRouterContext[Any, Any, Any])`
- Raw functions passed to `@page`, `@layout`, and `@not_found` must match:
  - `Callable[[ComponentContext[RouterContextT]], ComponentTemplateResult]` or
  - `Callable[[ComponentContext[RouterContextT]], Coroutine[Any, Any, ComponentTemplateResult]]`
- **Spike finding**: `ComponentGenerator[PropsType]` is invariant in `PropsType`. Therefore, `add_page`, `SubRouter.__init__(layout=...)`, and `include_router(layout=...)` accept `ComponentGenerator[RouterContextT]` (in addition to `LazyComponentGenerator` where applicable) and cast internally to `ComponentGenerator[TypedRouterContext[Any, Any, Any]]`. This allows concrete components created via `create_typed_route()` to type-check cleanly under `pyright`.
- Passing an already-decorated `ComponentGenerator` to `@page` / `@layout` / `@not_found` registers it without double-wrapping; simultaneously supplying `custom_element_name` or `display` raises `WebComPyRouterException`.
- `@sub.layout` and `@router.not_found` use `@overload` definitions to support both bare (`@sub.layout`, `@router.not_found`) and parameterized (`@sub.layout(...)`, `@router.not_found(...)`) decorator syntax.

### 4. Path-Derived Custom Element Naming & `ComponentStore` Collision Avoidance

When `custom_element_name` is omitted on a raw function:

1. Compute effective path (`join_prefix(sub_prefix, path)` for `@page`, `sub_prefix` for `@sub.layout`).
2. Normalize path segments:
   - Strip leading/trailing `/`, remove `{` and `}`, convert `_` and camelCase boundaries to `-`, lowercase, collapse consecutive `-`, and strip invalid characters.
   - Apply suffix rules:
     - `@page`: empty / `/` -> `"home-page"`; non-empty `<slug>` -> `f"{slug}-page"`.
     - `@sub.layout`: empty / `/` -> `"root-layout"`; non-empty `<slug>` -> `f"{slug}-layout"`.
     - `@router.not_found`: `"not-found-page"`.
   - If the resulting name does not start with `[a-z]` (e.g., `/404` or `/2026/news`), prepend `"page-"` (or `"layout-"` for layouts) and drop duplicate trailing `-page` if the prefix already ensures a valid custom element name (e.g., `/404` -> `"page-404"`, `/2026/news` -> `"page-2026-news"`).
3. **ComponentStore `_name` deduplication & fail-fast tag collision detection**: `ComponentStore.add_component()` rejects duplicate `_name` (normally `func.__name__`) as well as duplicate custom element tags. `_resolve_route_component()` passes the derived custom element tag as the component's internal `_name`, allowing multiple modules to define `def index(context: ...)` without false name collisions. Because `ComponentGenerator._try_register()` skips names already present in `store.components`, `_RouteCollector` also performs instance-scoped fail-fast duplicate `custom_element_name` detection across distinct non-lazy `ComponentGenerator` instances (ignoring test `MagicMock`s) at `add_page` / `include_router` time, raising `WebComPyRouterException` with an actionable `custom_element_name="..."` hint.

### 5. Hook Registration & `pydoclint` / CI Gate Alignment

- `add_before_change_hook(guard)`, `add_after_change_hook(callback)`, and `add_route_error_hook(handler)` append to `self.before_route_change`, `self.after_route_change`, and `self.on_route_error` respectively and return the passed callable unchanged so they work both as `@router.add_before_change_hook` and `router.add_before_change_hook(fn)`.
- **Spike finding (`pydoclint` `DOC502`)**: Methods that delegate validation to shared internal helpers (`_validate_page_fields`, `_resolve_route_component`) must not declare a `Raises:` docstring section unless the method body contains a direct `raise` statement (e.g., `include_router`).
- **Spike finding (CI Gates)**:
  - Adding `SubRouter` to `webcompy.router.__all__` requires running `uv run python scripts/generate_api_reference.py` to update `docs_app/documents/api_core_elements_routing.md` (`tests/test_docs_api_reference.py` enforces 100% public symbol coverage).
  - Adding new files under `tests/` affects `tests/test_browser_probes_classifier.py`; tests should either be integrated into existing router test modules or accompanied by an updated dual-run classifier baseline.
  - SSR tests using `ServerRenderContext` must call `ctx.dispose()` in a `try ... finally:` block to avoid leaking active render context into subsequent tests.

## Risks / Trade-offs

- **Import-time module loading for decorators**: Decorator-registered pages are imported eagerly when their module is imported. Mitigation: provide `add_lazy_page()` and `add_page(path, lazy(...))` on both `Router` and `SubRouter` and document when to prefer lazy registration for large Pyodide apps.
- **Custom element tag collisions on structurally similar paths**: Paths like `/users/id` and `/users/{id}` both derive `users-id-page`. Mitigation: `ComponentStore` fails fast at registration time and directs the developer to specify an explicit `custom_element_name="..."`.
- **Late route registration after `RouterView` mount**: Calling `@router.page` after initial client mount invalidates `_dirty`, but mutating routes at runtime post-mount is discouraged in favor of registering all routes before `app.run()` / ASGI startup.
