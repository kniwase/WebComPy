# Proposal: Decorator-Based Router API, `SubRouter`, Lazy Route Compilation, and Verb Hook Registration

## Why

WebComPy's current router (`webcompy.router.Router`) uses a declarative dictionary-table API (`Router(*pages: RouterPage, ...)`) modeled after Vue Router and React Router. While that data-driven table style fits generated route manifests such as `docs_app/docs_manifest.py`, standard Python application development suffers from three ergonomic gaps:

1. **Double declaration overhead**: Developers define a page component with `@define_component(...)` and then re-register the same component in a separate `RouterPage` dictionary table.
2. **Unfamiliar Python routing ergonomics**: Python developers accustomed to FastAPI expect class-method decorators (`@router.page(...)`, `@router.not_found`, `@router.add_before_change_hook`) that co-locate route metadata with page functions.
3. **Nested dictionary coupling for modular apps**: Splitting routes across modules with shared prefixes, layouts, and route defaults currently requires manually assembling nested `children` lists instead of composing modular sub-routers.

A completed spike on `spike/decorator-router` confirmed that both the existing dictionary-table API and a FastAPI-style decorator/`SubRouter` API can coexist as first-class official APIs by normalizing onto WebComPy's existing `RouterPage` internal tree with lazy compilation—requiring zero changes to `RouterView`, `RouterLink`, `LazyComponentGenerator`, or `webcompy-cli`.

## What Changes

- **New `SubRouter` and shared `_RouteCollector` (`packages/webcompy/src/webcompy/router/_sub_router.py`, exported from `webcompy.router`)**:
  - Introduce `SubRouter(*pages, prefix="", layout=None, path_params=None, meta=None, resources=None, prerender=None)` for modular route grouping, prefixing, layout attachment (`@sub.layout` / `@sub.layout(...)`), and group-level defaults.
  - Extract shared imperative/decorator registration methods (`@page`, `add_page`, `add_lazy_page`, `include_router`) into an internal `_RouteCollector` base class inherited by both `Router` and `SubRouter`.
  - Enforce the strict `ComponentContext[TypedRouterContext[Any, Any, Any]]` (and `RouterContext`) signature on route decorators while accepting `ComponentGenerator[RouterContextT]` generically to preserve compatibility with `create_typed_route()` under invariant `PropsType`.
  - Automatically derive kebab-case custom element names from effective paths when `custom_element_name` is omitted (`/` or `""` -> `home-page`, `/user/status` -> `user-status-page`, `/users/{id}` -> `users-id-page`, numeric-leading `/404` -> `page-404`, `@sub.layout` -> `<prefix>-layout` / `root-layout`, `@router.not_found` -> `not-found-page`), and use the derived tag as the component's internal `_name` to prevent cross-module `def index(...)` collisions in `ComponentStore`.
- **Lazy Compilation, `@not_found`, and Verb Hook Methods on `Router` (`packages/webcompy/src/webcompy/router/_router.py`)**:
  - Convert `Router` to inherit `_RouteCollector`, store mutable `_pages: list[RouterPage]` with a `_dirty: bool` flag, and lazily compile `__routes__`, `__chains__`, and `__route_variants__` via `@property` getters with paired `@*.setter` methods (preserving compatibility with `Router` subclasses that assign attributes directly).
  - Add `@router.not_found` / `@router.not_found(...)` for fallback component registration.
  - Add verb-named hook registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) usable both as decorators and direct calls without conflicting with existing public list attributes (`before_route_change`, `after_route_change`, `on_route_error`).
- **Dynamic `app.routes` Lookup (`packages/webcompy/src/webcompy/app/_app.py`)**:
  - Remove the `self._router_pages` constructor snapshot in `WebComPyApp.__init__` so `app.routes` dynamically reads `self._router.__routes__` after post-construction decorator registrations.
- **API Reference, Docs, and Test Suite Updates**:
  - Regenerate `docs_app/documents/api_core_elements_routing.md` via `scripts/generate_api_reference.py` to document `SubRouter` and updated `Router` methods.
  - Update `docs_app/documents/basic_routing.md`, `docs_app/documents/routing_deep_dive.md`, and `docs_app/llms_preamble.md` to cover decorator/`SubRouter` usage alongside dictionary-table registration.
  - Add comprehensive unit, type-contract (Pyright), and SSR/hydration tests covering all new requirements with 1-to-1 traceability in `router-testing`.

## Capabilities

### New Capabilities

- `router-testing`: Strict 1-to-1 verification matrix (`[TEST-ROUTER-*]` and `[TEST-RHOOK-*]`) tracing every decorator, `SubRouter`, lazy compilation, custom-element derivation, type-contract, and hook registration requirement to concrete boundary classes and environment-independent pass criteria.

### Modified Capabilities

- `router`: Add decorator and imperative route registration (`@page`, `add_page`, `add_lazy_page`, `include_router`, `@not_found`), `SubRouter` (`prefix`, `@layout`, two-mode expansion, group inheritance, include-time overrides, recursive nesting), path-derived custom element naming, lazy route compilation with subclass-compatible property setters, and dynamic `WebComPyApp.routes`.
- `router-hooks`: Add verb-named hook registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) supporting both decorator and direct-call invocation while retaining existing list attributes and request-clone inheritance.
- `docs-api-reference`: Include `SubRouter` and new `Router` public methods in `/documents/api/elements-and-routing` with zero API surface drift.

## Known Issues Addressed

- **No New Global State / Multi-App Isolation**: All `_pages`, `_dirty` caches, and `SubRouter` registrations remain strictly instance-scoped on `Router` and `SubRouter` (and safely cloned in `_clone_for_request()`), avoiding any new module-level globals.
- Note: The existing known issue regarding `BrowserHistoryPort.__del__` popstate proxy cleanup is unrelated to route registration APIs and remains out of scope for this change.

## Non-goals

- **FastAPI-style path/query parameter function-argument injection**: Page functions MUST continue receiving a single `context: ComponentContext[RouterContext]` (or `TypedRouterContext[...]`) argument rather than injecting path/query parameters as individual Python function parameters.
- **Deprecating or removing the dictionary-table API**: `Router(*pages: RouterPage, ...)` remains a first-class official API alongside the decorator API for data-driven route tables.
- **Per-`SubRouter` navigation hooks**: Navigation guards, after-change callbacks, and route error handlers remain centralized on the root `Router` rather than scoped per `SubRouter`.
- **Changes to `webcompy-cli` SSG/Prebuild internals**: `webcompy-cli` already consumes `app.routes`, `__route_variants__`, `__chains__`, `get_route_prerender()`, and `preload_lazy_routes()`, and requires no modifications.
