# Tasks: Advanced Navigation/Input Controls and Streaming Chat UI Suite

## 1. `Combobox` and `RangeSlider` (<= 2h)

- [ ] **1.1 (Red)** Add failing tier-1 tests for `Combobox` (including `Teleport`, `positioning="anchor"|"none"`, stable `aria-controls`/`aria-activedescendant`, and listener teardown) (`TEST-UIADV-001`) and `RangeSlider` (`TEST-UIADV-002`).
  - Verify: `uv run pytest tests/ui/test_combobox_rangeslider.py` (expected Red).
- [ ] **1.2 (Green)** Implement three-namespace `Combobox` (reusing `Chip` and shared overlay anchor) and `RangeSlider`.
  - Verify: `uv run pytest tests/ui/test_combobox_rangeslider.py && uv run pyright`

## 2. `TreeView`, `Breadcrumb`, `Stepper`, and `CodeInput` (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `TreeView` (`TEST-UIADV-003`), `Breadcrumb` (`TEST-UIADV-004`), `Stepper` (`TEST-UIADV-005`), and `CodeInput` + three-namespace identity/separation parity (`TEST-UIADV-006`).
  - Verify: `uv run pytest tests/ui/test_navigation_code.py` (expected Red).
- [ ] **2.2 (Green)** Implement three-namespace `TreeView`, `Breadcrumb`, `Stepper`, and `CodeInput` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
  - Verify: `uv run pytest tests/ui/test_navigation_code.py && uv run pyright`

## 3. `ChatMessage`, `ChatInput`, `ChatThread`, and Governance Sync (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for XSS-safe `ChatMessage` (`TEST-UICHAT-001`), IME-safe (`isComposing` + `keyCode == 229`) auto-growing `ChatInput` (`TEST-UICHAT-002`), and `ChatThread` (`bottom_threshold`, streaming append + in-place growth, SSR safety, unmount cleanup, 3-namespace parity) (`TEST-UICHAT-003`).
  - Verify: `uv run pytest tests/ui/test_chat_views.py` (expected Red).
- [ ] **3.2 (Green)** Implement three-namespace `ChatMessage`, `ChatInput`, and `ChatThread`, and sync `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages.
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
