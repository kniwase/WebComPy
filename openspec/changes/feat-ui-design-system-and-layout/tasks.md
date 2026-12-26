# Tasks: Standard CSS Design System, Theme Presets, and Layout Primitives

## 1. 2nd-Gen Design Tokens, Typed `webcompy.ui.tokens`, and Theme Presets (<= 2h)

- [ ] **1.1 (Red)** Add failing tier-1 tests for expanded token categories and runtime parity (`TEST-TOKENS-002`, `TEST-TOKENS-006`) and `ThemeManager` presets/density with WCAG 2.1 AA contrast & SSR/CSR parity (`TEST-THEME-009`).
  - Verify: `uv run pytest tests/ui/test_design_tokens.py tests/ui/test_theme_system.py` (expected Red).
- [ ] **1.2 (Green)** Expand `tokens.css` and `webcompy.ui.theme` runtime token definitions, create `webcompy.ui.tokens` typed constants from the shared token registry, and add `preset` (`default`/`slate`/`scientific`) and `density` (`comfortable`/`compact`) support to `ThemeManager`.
  - Verify: `uv run pytest tests/ui/test_design_tokens.py tests/ui/test_theme_system.py && uv run pyright`

## 2. `layout.css`, `AppShell`, `Sidebar`, and Layout Primitives (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `layout.css` cascade placement, asset serving, SSG copy, and single-file inlining (`TEST-UILAYOUT-001`), `AppShell`/`Sidebar` with `aria-controls` and responsive drawer (`TEST-UILAYOUT-002`), and `Container`/`Stack`/`Grid`/`Divider` (`TEST-UILAYOUT-003`).
  - Verify: `uv run pytest tests/ui/test_layout_primitives.py` (expected Red).
- [ ] **2.2 (Green)** Author `layout.css` in `@layer layout` (wired into `/_webcompy-ui/layout.css`, SSG copy, and single-file inlining) and implement Light DOM headless (`headless-*`) + themed (`webcompy-*`) pairs for `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, and `Divider`.
  - Verify: `uv run pytest tests/ui/test_layout_primitives.py && uv run pyright`

## 3. Typography, `Avatar`, `Button` Family, and `ThemeSwitch` (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for `Heading`/`Text`/`Code`/`Kbd` (`TEST-UILAYOUT-004`), `Avatar` (`TEST-UILAYOUT-005`), `Button`/`IconButton`/`ButtonGroup` (`TEST-UILAYOUT-006`), and `ThemeSwitch` (`use_theme()`/`ThemeManager.value`) + three-namespace export identity/separation parity (`TEST-UILAYOUT-007`).
  - Verify: `uv run pytest tests/ui/test_typography_actions.py` (expected Red).
- [ ] **3.2 (Green)** Implement Light DOM headless (`headless-*`) + themed (`webcompy-*`) pairs for `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, and `ThemeSwitch`, wiring exports across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
  - Verify: `uv run pytest tests/ui/test_typography_actions.py && uv run pyright`

## 4. Docs, Governance Sync & Full Suite Verification (<= 1h)

- [ ] **4.1** Update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages with new tokens, presets, and layout/action components.
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
