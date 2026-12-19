# Tasks

## 1. `SubRouter`, `_RouteCollector`, and Path-Derived Custom Element Naming

- [x] 1.1 Create `packages/webcompy/src/webcompy/router/_sub_router.py` implementing `_derive_custom_element_name()`, `_resolve_route_component()` (preventing double-wrapping of `ComponentGenerator`, rejecting `custom_element_name`/`display` overrides on pre-decorated components, and assigning the derived tag to `_name` to avoid cross-module `def index` collisions), and `_validate_page_fields()`.
- [x] 1.2 Implement `_RouteCollector` (`page`, `add_page`, `add_lazy_page`, `include_router`) and `SubRouter` (`*pages`, `prefix`, `layout`, `path_params`, `meta`, `resources`, `prerender`, bare/parameterized `@layout`, two-mode `_build_pages()` expansion for layout-nested vs flat-prefix routes, group default inheritance, include-time overrides, recursive nesting, and cycle/self-inclusion detection) with `ComponentGenerator[RouterContextT]` invariance handling and `pydoclint`-compliant Google-style docstrings.
- [x] 1.3 Export `SubRouter` from `packages/webcompy/src/webcompy/router/__init__.py` (`__all__`).

## 2. `Router` Lazy Compilation, `@not_found`, Verb Hooks, and `WebComPyApp.routes`

- [x] 2.1 Refactor `packages/webcompy/src/webcompy/router/_router.py` so `Router` inherits `_RouteCollector`, stores `_pages: list[RouterPage]` + `_dirty: bool`, compiles lazily via `_ensure_compiled()`, and exposes `__pages__`, `__routes__`, `__chains__`, and `__route_variants__` as `@property` getters with paired `@*.setter` methods for subclass compatibility.
- [x] 2.2 Implement bare/parameterized `@router.not_found` and verb-named hook registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) on `Router`, and verify `_clone_for_request()` inherits all dynamically registered pages and hooks.
- [x] 2.3 Update `packages/webcompy/src/webcompy/app/_app.py` to remove the `self._router_pages` constructor snapshot and have `app.routes` read `self._router.__routes__` dynamically.

## 3. Unit, Type-Contract, and SSR/Hydration Tests (`router-testing`)

- [x] 3.1 Add `tests/test_router_decorator.py` with comprehensive unit and integration tests covering `[TEST-ROUTER-001]` through `[TEST-ROUTER-010]`, `[TEST-RHOOK-001]` through `[TEST-RHOOK-002]`, and `[TEST-ROUTER-FLOW-001]` (decorator registration, `SubRouter` two-mode expansion, recursive nesting, include-time overrides, path-derived custom element names and edge cases, double-wrap prevention, lazy routes, mixed table+decorator API, dynamic `app.routes`, SSR rendering with `ctx.dispose()` cleanup, subclass `__routes__` assignment, and verb hook registration).
- [x] 3.2 Add static type-contract verification tests (via `pyright`) ensuring valid sync/async `ComponentContext[RouterContext]` and `create_typed_route()` components pass with 0 errors while invalid signatures (`ComponentContext[None]`, no-arg functions, `ComponentContext[int]`) fail type checking.
- [x] 3.3 Sync `tests/.dualrun/eligible.txt` and `tests/.dualrun/ineligible.json` baseline for `tests/test_router_decorator.py` (confirming `tests/test_browser_probes_classifier.py` passes) and verify `uv run pytest --ignore=tests/browser`, `uv run pyright`, `uv run ruff check`, `uv run pydoclint packages/webcompy/src/webcompy/router`, and `python3 scripts/check-browser-imports.py` all pass.

## 4. Documentation, API Reference, and Spec Index Synchronization

- [ ] 4.1 Run `uv run python scripts/generate_api_reference.py` to update `docs_app/documents/api_core_elements_routing.md` with `SubRouter` and new `Router` methods, and verify `uv run python scripts/generate_api_reference.py --check` and `uv run pytest tests/test_docs_api_reference.py` pass.
- [ ] 4.2 Update `docs_app/documents/basic_routing.md`, `docs_app/documents/routing_deep_dive.md`, and `docs_app/llms_preamble.md` to document decorator/`SubRouter` patterns alongside dictionary-table registration, and verify `python3 scripts/check_llms_docs.py` passes.
- [ ] 4.3 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to map `packages/webcompy/src/webcompy/router/_sub_router.py`, register `router-testing`, and sync modified `router`, `router-hooks`, and `docs-api-reference` specs.
