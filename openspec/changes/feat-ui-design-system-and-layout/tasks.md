# Tasks: Standard CSS Design System, Theme Presets, and Layout Primitives

## 1. 2nd-Gen Design Tokens, Typed `webcompy.ui.tokens`, `app-config`, and Theme Presets (<= 2h)

- [x] **1.1 (Red)** Add interface/protocol stubs (`packages/webcompy/src/webcompy/ui/tokens/` lazy registry, `ThemePreset`/`Density` `Literal` types in `webcompy.ui.theme`, `ThemeManager` optional `preset`/`density` params + `ReadonlySignal` properties, `preset`/`density` keys in `_normalize_theme_config`) passing `uv run ty check`, plus failing tier-1 tests in `tests/unit/test_ui_styles.py`, `tests/unit/test_theme.py`, and `tests/unit/test_config_dataclasses.py` covering `TEST-TOKENS-001`/`002`/`003`/`006`, `TEST-THEME-009` (exact WCAG text and focus pairs, `("default", "comfortable")` base parity, pre-paint composition), and `TEST-CONFIG-023`.
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_styles.py tests/unit/test_theme.py tests/unit/test_config_dataclasses.py` (expected Red).
- [x] **1.2 (Green)** Expand `tokens.css` (incl. 8 `--z-*` tokens) and `LIGHT_TOKENS`/`DARK_TOKENS` in `webcompy.ui.theme` (updating `tests/unit/test_theme.py` legacy 29-key baseline assertion to a base-subset check), implement lazy `webcompy.ui.tokens` (`Tokens.*`) and register it in `webcompy/ui/__init__.py` (`_SUBMODULES`/`_LAZY_ATTRS`/`__all__`), update `packages/webcompy/src/webcompy/app/_config.py` (`_normalize_theme_config`) and `tests/unit/test_config_dataclasses.py` (2-key dict assertions for `preset`/`density`), and add `preset`/`density` support to `ThemeManager` and pre-paint style builder without weakening protected tests.
  - Verify: `uv run python -m pytest tests/unit/test_ui_styles.py tests/unit/test_theme.py tests/unit/test_config_dataclasses.py && uv run ty check`

## 2. `layout.css`, `AppShell`, `Sidebar`, and Layout Primitives (<= 2h)

- [ ] **2.1 (Red)** Add `TypedDict` props and custom-element stubs (`headless-*`/`webcompy-*`) for `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, and `Divider` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_layout_primitives.py` (new) covering `TEST-UILAYOUT-001` (plain `@import url("./layout.css");`, internal `@layer layout`, in-process delivery), `TEST-UILAYOUT-002` (`Escape`/focus restore, omitted slots), and `TEST-UILAYOUT-003` (`columns <= 0`, invalid preset/orientation).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_layout_primitives.py` (expected Red).
- [ ] **2.2 (Green)** Author `layout.css` (wrapped in `@layer layout { ... }`), import it via plain `@import url("./layout.css");` in `index.css`, register `"layout.css"` in `webcompy/ui/_styles/__init__.py` (`_STYLES_FILES`), and implement Light DOM headless (`headless-*`) + themed (`webcompy-*`) pairs for `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, and `Divider`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_layout_primitives.py && uv run ty check`

## 3. Typography, `Avatar`, `Button` Family, and `ThemeSwitch` (<= 2h)

- [ ] **3.1 (Red)** Add `TypedDict` props and custom-element stubs for `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, and `ThemeSwitch` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_typography_actions.py` (new) covering `TEST-UILAYOUT-004`..`008` (`bool` heading level, `"A"` avatar, `IconButton` loading/blank `aria_label`, `ThemeSwitch` `LookupError`, `cls`/`cls_*`, `class_name`/`class_*` `TypeError`, 3-namespace parity).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_typography_actions.py` (expected Red).
- [ ] **3.2 (Green)** Implement Light DOM headless (`headless-*`) + themed (`webcompy-*`) pairs for `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, and `ThemeSwitch`, wiring lazy exports across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (`_SUBMODULES`/`_LAZY_ATTRS`/`__all__`).
  - Verify: `uv run python -m pytest tests/unit/test_ui_typography_actions.py && uv run ty check`

## 4. Docs, Governance Sync & Full Suite Verification (<= 1h)

- [ ] **4.1** Register `UILAYOUT` in `openspec/SPEC_INDEX.md`, update `openspec/SPEC_INDEX.md` mappings, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages (`python3 scripts/generate_api_reference.py`) with new tokens, presets, and layout/action components.
  - Verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check-docstrings.py && python3 scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
