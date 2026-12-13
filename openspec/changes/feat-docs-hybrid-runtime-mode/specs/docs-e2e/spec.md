# Spec Delta

## ADDED Requirements

### Requirement: Docs E2E suite shall verify production micropython-worker docs_app, Hybrid Runtime guide and showcase, and pyodide override smoke

All primary `e2e/docs/` test groups (`docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, and `docs-fetch`) SHALL execute against `docs_app`'s production `runtime_mode="micropython-worker"` configuration. `e2e/docs/test_hybrid_runtime.py` and `e2e/docs/test_docs_app_hybrid_mode.py` (in `docs-documents`, running against `prod` and `static`) SHALL verify `/documents/advanced/hybrid-runtime` rendering, TOC navigation, Prev/Next links (`Web Workers` and `Dependency Injection Deep Dive`), outer-shell `<script type="mpy" config="...">` + `<script id="wc-manifest">` presence, Home -> `/documents` SPA navigation, `ThemeToggle` cookie persistence and static reload with zero hydration mismatches, `DocsSearch` client-side filtering, `CodeBlock(copyable=True)` copy button, TOC/scroll restoration, and zero console errors. `e2e/docs/test_examples_hybrid_runtime.py` (in `docs-fetch`, running against `static`) SHALL verify `/documents/examples/hybrid-runtime` live iframe boot on `<script type="mpy">`, Phase 1 `data-wc-local` / `data-wc-replay` handoff, App Worker + P2P Compute Worker execution, `get_bounding_client_rect()` layout measurement, and zero console errors. `e2e/docs/test_docs_app_pyodide_smoke.py` (in the `docs-pyodide` CI group, running with `WEBCOMPY_DOCS_RUNTIME_MODE=pyodide` against `static`) SHALL verify that overriding `docs_app` back to `--runtime-mode pyodide` renders `<script type="py" config="...">`, navigates across Home and `/documents`, and boots embedded `_demos/` iframes with zero console errors.

#### Scenario: Primary docs E2E groups pass against production micropython-worker docs_app
- **WHEN** `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, and `docs-fetch` run in Playwright against `docs_app` without overriding `WEBCOMPY_DOCS_RUNTIME_MODE`
- **THEN** `docs_app` SHALL boot via `<script type="mpy" config="...">` and `<script id="wc-manifest">` on the outer shell, render `/documents/advanced/hybrid-runtime` cleanly in `prod` and `static` modes, execute the live `/documents/examples/hybrid-runtime` showcase iframe and all existing 21 demos, and pass all navigation, theme, search, clipboard, and scroll-restoration assertions with zero hydration mismatches and zero console errors

#### Scenario: docs-pyodide smoke group verifies --runtime-mode pyodide override parity
- **WHEN** `scripts/run-e2e-tests.sh docs-pyodide` runs with `WEBCOMPY_DOCS_RUNTIME_MODE=pyodide`
- **THEN** `docs_app` SHALL emit `<script type="py" config="...">`, navigate across Home and `/documents`, and boot embedded `_demos/` iframes cleanly with zero console errors

## MODIFIED Requirements

### Requirement: Docs E2E CI matrix shall cover all test groups

The CI workflow SHALL include matrix entries for docs E2E tests split into parallel groups: `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-pyodide`. The `docs-documents` group SHALL run against both `prod` and `static` serving modes under `docs_app`'s production `micropython-worker` runtime mode; `docs-home`, `docs-demos`, `docs-matplotlib`, and `docs-fetch` SHALL run against `static` under `micropython-worker`; and `docs-pyodide` SHALL run against `static` with `WEBCOMPY_DOCS_RUNTIME_MODE=pyodide`.

#### Scenario: CI matrix configuration for docs E2E on production micropython-worker plus docs-pyodide smoke
- **WHEN** the CI workflow runs
- **THEN** there SHALL be matrix entries for `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-pyodide`
- **AND** `docs-documents` SHALL run with `serving_mode: [prod, static]` while `docs-home`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-pyodide` (`WEBCOMPY_DOCS_RUNTIME_MODE=pyodide`) run against `static`
