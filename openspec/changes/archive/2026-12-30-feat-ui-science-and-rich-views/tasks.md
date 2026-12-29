# Tasks: Scientific Figures, Native MathML, Markdown, JSON Viewer, and StatusBox

## 1. Pure-Python LaTeX-to-MathML Core & `Math` / `MathRenderer` (<= 2h)

- [x] **1.1 (Red)** Add stubs for lazy `webcompy.ui.math` (`MathRenderer`, `MATH_RENDERER_KEY: InjectKey[MathRenderer]`) and `TypedDict` `Math` (`headless-*`/`webcompy-*`) passing `uv run ty check`, plus failing tier-1 tests in `tests/unit/test_ui_math.py` (new) covering `TEST-UISCI-002` (incl. `\prod`/`\text`/`\mathbf`, recursion bound, `javascript:`/`data:`/`vbscript:` escaping) and `TEST-UISCI-003` (lazy load, `InjectKey`, `ElementAbstract`).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_math.py` (expected Red).
- [x] **1.2 (Green)** Implement pure-Python LaTeX-to-MathML Core compiler (with bounded recursion depth), `MathRenderer` protocol & `MATH_RENDERER_KEY` (`InjectKey[MathRenderer]`) in lazily loaded `webcompy.ui.math`, and three-namespace `Math` without weakening protected tests.
  - Verify: `uv run python -m pytest tests/unit/test_ui_math.py && uv run ty check`

## 2. `Figure` and Reactive Pre-Sanitized `ui.Markdown` (<= 2h)

- [x] **2.1 (Red)** Add `TypedDict` stubs for `Figure` and `ui.Markdown` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_figure.py` (new) and `tests/unit/test_ui_markdown_view.py` (new) covering `TEST-UISCI-001` (static/signal `bytes`, SVG via `<img alt="...">`, explicit MIME download) and `TEST-UISCI-004` (pre-sanitization outside code spans/fences, all `REJECTED_TAGS`, `href`/`src` schemes, template syntax, malformed HTML).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_figure.py tests/unit/test_ui_markdown_view.py` (expected Red).
- [x] **2.2 (Green)** Implement three-namespace `Figure` (`use_blob_url`, SVG `<img>`, zoom `Modal`, explicit `"image/png"`/`"image/svg+xml"` `download_bytes`) and `ui.Markdown` (pre-sanitizing before `webcompy.template.render_markdown`).
  - Verify: `uv run python -m pytest tests/unit/test_ui_figure.py tests/unit/test_ui_markdown_view.py && uv run ty check`

## 3. `JsonViewer`, `StatusBox`, and Governance Sync (<= 2h)

- [x] **3.1 (Red)** Add `TypedDict` stubs for `JsonViewer` and `StatusBox` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_json_status.py` (new) covering `TEST-UISCI-005` (cycles/non-JSON, `AsyncSchedulerPort` copy), `TEST-UISCI-006` (`"error"`/`"complete" -> "running"`), and `TEST-UISCI-007` (3-namespace parity for all 5 components).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_json_status.py` (expected Red).
- [x] **3.2 (Green)** Implement three-namespace `JsonViewer` and `StatusBox` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (`_SUBMODULES`/`_LAZY_ATTRS`/`__all__`).
  - Verify: `uv run python -m pytest tests/unit/test_ui_json_status.py && uv run ty check`
- [x] **3.3** Register `UISCI` in `openspec/SPEC_INDEX.md`, update `openspec/SPEC_INDEX.md` mappings, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages (`python3 scripts/generate_api_reference.py`).
  - Verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check-docstrings.py && python3 scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
