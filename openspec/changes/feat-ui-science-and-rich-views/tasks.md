# Tasks: Scientific Figures, Native MathML, Markdown, JSON Viewer, and StatusBox

## 1. Pure-Python LaTeX-to-MathML Core & `Math` / `MathRenderer` (<= 2h)

- [ ] **1.1 (Red)** Add failing tier-1 tests for `Math` MathML Core compilation & XML/XSS escaping (`TEST-UISCI-002`) and `MathRenderer` (`ElementAbstract`) / `MATH_RENDERER_KEY` DI override (`TEST-UISCI-003`).
  - Verify: `uv run pytest tests/ui/test_math.py` (expected Red).
- [ ] **1.2 (Green)** Implement pure-Python LaTeX-to-MathML Core compiler, `MathRenderer` protocol & `MATH_RENDERER_KEY` in `webcompy.ui.math`, and three-namespace `Math`.
  - Verify: `uv run pytest tests/ui/test_math.py && uv run pyright`

## 2. `Figure` and Reactive Sanitized `ui.Markdown` (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `Figure` (`use_blob_url` macro-task/unmount revocation, SSR `noop`, zoom `Modal`, `FakeDownloadPort` MIME-aware download) (`TEST-UISCI-001`) and reactive sanitized `ui.Markdown` (`TEST-UISCI-004`).
  - Verify: `uv run pytest tests/ui/test_figure.py tests/ui/test_markdown_view.py` (expected Red).
- [ ] **2.2 (Green)** Implement three-namespace `Figure` (`use_blob_url`, zoom `Modal`, `download_bytes`) and `ui.Markdown` (delegating to `webcompy.template.render_markdown` with reactive XSS sanitization).
  - Verify: `uv run pytest tests/ui/test_figure.py tests/ui/test_markdown_view.py && uv run pyright`

## 3. `JsonViewer`, `StatusBox`, and Governance Sync (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for `JsonViewer` (`TEST-UISCI-005`) and `StatusBox` + three-namespace identity/separation export parity (`TEST-UISCI-006`).
  - Verify: `uv run pytest tests/ui/test_json_status.py` (expected Red).
- [ ] **3.2 (Green)** Implement three-namespace `JsonViewer` and `StatusBox` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`, and sync `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages.
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
