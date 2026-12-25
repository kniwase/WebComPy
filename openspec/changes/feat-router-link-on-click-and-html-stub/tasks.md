# Tasks: `feat-router-link-on-click-and-html-stub`

## 1. RouterLink `on_click` hook (2-commit TDD)

- [ ] 1.1 Commit 1 (Red): Add `on_click: EventHandler | None = None` signature, docstring (`Args:`/`Raises:`), and temporary `NotImplementedError` stub in `TypedRouterLink.__init__`; add failing acceptance (`TEST-ROUTER-039`) and unit tests for sync/async hooks, error routing, subscript/reactive `to` preservation, `TypeError`, and zero intermediate edges.
  - Verify: `uv run pyright && python3 scripts/check_protected_tests.py && uv run python -m pytest tests/acceptance/router/test_router_link_dsl.py tests/unit/test_router_link.py -k "on_click"` (expected Red: `NotImplementedError`).
- [ ] 1.2 Commit 2 (Green): Implement `on_click` validation, forwarding in `__getitem__`, sync/async invocation in `_on_click`, and event-error routing via `route_error_sync`.
  - Verify: `uv run python -m pytest tests/acceptance/router/test_router_link_dsl.py tests/unit/test_router_link.py tests/unit/test_router_link_active.py && uv run pyright && uv run pydoclint packages/webcompy/src/webcompy/router/_link.py`.

## 2. Public `TEXT` stub in `elements/html/__init__.pyi` (2-commit TDD)

- [ ] 2.1 Commit 1 (Red): Extend `tests/acceptance/html_dsl/test_type_stubs.py` (`TEST-HTMLDSL-010`) to assert zero errors and zero `reportAttributeAccessIssue` warnings when importing and calling `TEXT` from both `webcompy.html` and `webcompy.elements.html`.
  - Verify: `uv run python -m pytest tests/acceptance/html_dsl/test_type_stubs.py` (expected Red: `reportAttributeAccessIssue`).
- [ ] 2.2 Commit 2 (Green): Replace the aliased `text as TEXT` import in `packages/webcompy/src/webcompy/elements/html/__init__.pyi` with an explicit `def TEXT(...) -> MultiLineTextElement | TextElement: ...` declaration and remove `TEXT` from `_ = (...)`.
  - Verify: `uv run python -m pytest tests/acceptance/html_dsl/test_type_stubs.py && uv run pyright packages/webcompy/src/webcompy/html/__init__.py packages/webcompy/src/webcompy/elements/html/__init__.py && uv run ruff check packages/webcompy/src/webcompy/elements/html/__init__.pyi`.

## 3. `docs_app` navigation cleanup and documentation

- [ ] 3.1 Replace all 5 `attrs={..., "@click": ...}` usages in `docs_app/components/navigation.py` with `on_click=lambda _ev: _close_all()` and document `on_click=` in `docs_app/documents/basic_routing.md`.
  - Verify: `rg -n '@click' docs_app/components/` (0 matches), `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check_llms_docs.py`.

## 4. Local CI, E2E, and live SSR/SSG verification

- [ ] 4.1 Run full local CI checks (ruff, pyright, docstrings, pydoclint, doc-spec refs, llms docs, protected tests, unit/acceptance tests, browser probes, `webcompy generate`), E2E (`e2e/docs/test_home.py`, `e2e/core/test_router.py` in `prod` and `static`), and live Playwright SSR/SSG navbar verification.
  - Verify: All commands exit 0 with zero page/console/hydration errors.

## 5. Review, sync, and archive

- [ ] 5.1 Complete `webcompy-review` spec-driven review loop with zero open issues.
- [ ] 5.2 Sync delta specs into `openspec/specs/` and archive `feat-router-link-on-click-and-html-stub`.
  - Verify: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check_protected_tests.py --trace && python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py`.
