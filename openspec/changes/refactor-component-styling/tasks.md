# Tasks: Replace `scoped_style` with Unified `webcompy.css` Styling and Unify `cls` Styling Hooks

## 1. Implement `webcompy.css` Core & Public Recursive `ClassValue` (<= 2h)

- [ ] **1.1 (Red)** Add failing tier-1 tests for `css()`, `CssClass`, `css.raw()`, `StyleSheet`, `GlobalStyleSheet`, and `keyframes()` (`TEST-CSSSTYLE-001`..`005`) plus public `ClassValue` export, recursive sequence composition (`[framework, themed, user]`), and `CssClass` rule registration (`TEST-HTMLDSL-005`).
  - Verify: `uv run pytest tests/test_component_styling.py tests/acceptance/html_dsl/test_rich_bindings.py` (expected Red).
- [ ] **1.2 (Green)** Implement `packages/webcompy/src/webcompy/css/` (`CssClass`, `css`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), export `webcompy.css` lazily via PEP 562, and export `ClassValue` in `webcompy.elements.__all__` (`_dsl.py` + `_tags.pyi`, without adding `elements/__init__.pyi`) with recursive sequence flattening and `CssClass` collection.
  - Verify: `uv run pytest tests/test_component_styling.py tests/acceptance/html_dsl/test_rich_bindings.py && uv run pyright`

## 2. Per-`RenderContext` Critical CSS, `@define_component(cls=...)`, Route Decorators, and `RouterLink(cls=...)` (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `@define_component(cls=...)` static `ClassValue` + `SignalBase` `TypeError` (`TEST-CSSSTYLE-006`), `@define_component(display=...)` without `webcompy-cid-*` (`TEST-COMP-038`), route decorator `cls=` forwarding/conflict rejection (`TEST-ROUTER-030`, `TEST-ROUTER-033`, `TEST-ROUTER-035`), `RouterLink(cls=...)` (`TEST-ROUTER-040`), per-`RenderContext` SSR/CSR Critical CSS collection (`TEST-CSSSTYLE-007`), reactive `--*` inline styles (`TEST-CSSSTYLE-008`), and `app.append_style(GlobalStyleSheet)` (`TEST-APPSTYLE-001`).
  - Verify: `uv run pytest tests/test_component_styling.py tests/test_app_styles.py tests/router/` (expected Red).
- [ ] **2.2 (Green)** Wire per-`RenderContext` Critical CSS collection into SSR (`<style data-webcompy-css>`) and CSR idempotent injection/hydration adoption, add `cls` to `@define_component` and `Router`/`SubRouter` (`page`, `add_page`, `layout`, `not_found`), add `cls: ClassValue = None` to `RouterLink`, update `display` kwarg to emit `@layer app` rules without `webcompy-cid-*`, and support `GlobalStyleSheet` in `app.append_style`.
  - Verify: `uv run pytest tests/test_component_styling.py tests/test_app_styles.py tests/router/ && uv run pyright`

## 3. Unify `webcompy.ui` & `CodeBlock` on `cls` / `cls_<part>: ClassValue` and Abolish `scoped_style` (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for `ui-primitives` `cls` and `cls_<part>: ClassValue` pass-through (static, `CssClass`, reactive `Signal`/dict/list, user classes ordered last, and `TypeError` rejection of legacy `class_name` / `class_*`) (`TEST-UIPRIM-002`, `TEST-UIPRIM-003`, `TEST-UIPRIM-007`), `CodeBlock(cls=..., cls_pre=..., cls_copy=...)` (`TEST-CODEBLK-011`), 6-layer cascade (`reset, tokens, layout, components, prose, app`) (`INV-CSSARCH-001`, `INV-CSSARCH-004`, `INV-CSSARCH-007`, `INV-CSSARCH-008`, `TEST-MDDOC-006`), and removal of `scoped_style`, `reactive_scoped_style`, `css_text`, `css_text_template`, `app.scoped_styles`, and `webcompy-cid-*`.
  - Verify: `uv run pytest tests/ui/ tests/code_block/ tests/test_css_architecture.py` (expected Red).
- [ ] **3.2 (Green)** Migrate all 22 `webcompy.ui` headless/themed component pairs and `CodeBlock` from `class_name`/`class_*` to `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`), move `.webcompy-sr-only` into shared UI CSS, remove `scoped_style`, `reactive_scoped_style`, `css_text`, `css_text_template`, internal CSS scoping parser/utils, `webcompy-cid-*` DOM attribute stamping, and `AppDocumentRoot.scoped_styles`, and update `index.css` / `prose.css` to the 6-layer order.
  - Verify: `uv run pytest tests/ui/ tests/code_block/ tests/test_css_architecture.py && uv run pyright`

## 4. Migrate `docs_app`, Demos, Templates & Sync Governance (<= 2h)

- [ ] **4.1** Migrate all `scoped_style`, `reactive_scoped_style`, `class_name`/`class_<part>`, and `RouterLink(..., attrs={"class": ...})` usages in `docs_app/`, demos, `templates/`, and remaining tests to `webcompy.css`, `cls`/`cls_<part>`, and reactive custom properties.
  - Verify: `! rg -n "scoped_style|reactive_scoped_style|css_text_template|webcompy-cid-|class_name" docs_app/components/ docs_app/templates/ docs_app/static/_demos/ templates/ && uv run pytest && uv run pyright`
- [ ] **4.2** Update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, `scripts/check_llms_docs.py`, and API reference / guide pages (`ui_headless_contract.md`, `ui_primitives.md`, `basic_routing.md`, retiring `reactive-scoped-style` and `class_name` references).
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
