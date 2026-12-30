# Tasks: Advanced Navigation/Input Controls and Streaming Chat UI Suite

## 1. `Combobox` and `RangeSlider` (<= 2h)

- [x] **1.1 (Red)** Add `TypedDict` props and custom-element stubs (`headless-*`/`webcompy-*`) for `Combobox` and `RangeSlider` passing `uv run ty check`, plus failing tier-1 tests in `tests/unit/test_ui_combobox_rangeslider.py` (new) covering `TEST-UIADV-001` and `TEST-UIADV-002` (incl. overlapping thumbs, crossing clamps), and tier-2 capture-phase browser tests in `tests/browser/test_ui_combobox_capture.py` (new) for `TEST-UIADV-FLOW-001`.
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_combobox_rangeslider.py && scripts/run-browser-tests.sh` (expected Red).
- [x] **1.2 (Green)** Implement three-namespace `Combobox` (reusing `Chip` and shared overlay anchor with `placement`/`align`, `to="body"`) and `RangeSlider` without weakening protected tests.
  - Verify: `uv run python -m pytest tests/unit/test_ui_combobox_rangeslider.py && scripts/run-browser-tests.sh && uv run ty check`

## 2. `TreeView`, `Breadcrumb`, `Stepper`, and `CodeInput` (<= 2h)

- [x] **2.1 (Red)** Add `TypedDict` props and custom-element stubs for `TreeView`, `Breadcrumb`, `Stepper`, and `CodeInput` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_navigation_code.py` (new) covering `TEST-UIADV-003`..`007` (empty tree, `Home`/`End`, gutter counts, `Escape` Tab exit, `RangeSlider` `min >= max`, 3-namespace parity for all 6 controls).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_navigation_code.py` (expected Red).
- [x] **2.2 (Green)** Implement three-namespace `TreeView`, `Breadcrumb`, `Stepper`, and `CodeInput` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_navigation_code.py && uv run ty check`

## 3. `ChatMessage`, `ChatInput`, `ChatThread`, and Governance Sync (<= 2h)

- [x] **3.1 (Red)** Add `TypedDict` props and custom-element stubs for `ChatMessage`, `ChatInput`, and `ChatThread` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_chat_views.py` (new) covering `TEST-UICHAT-001`..`004` (unsafe avatar URL, IME/whitespace/streaming `Enter`, `max_rows`, `bottom_threshold <= 0`, `aria-label`, growth observer cleanup, 3-namespace parity).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_chat_views.py` (expected Red).
- [x] **3.2 (Green)** Implement three-namespace `ChatMessage` (pre-sanitized `ui.Markdown`), `ChatInput`, and `ChatThread`, wiring lazy exports in `webcompy/ui/__init__.py`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_chat_views.py && uv run ty check`
- [x] **3.3** Register `UIADV` and `UICHAT` in `openspec/SPEC_INDEX.md`, update `openspec/SPEC_INDEX.md` mappings, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages (`python3 scripts/generate_api_reference.py`).
  - Verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check-docstrings.py && python3 scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
