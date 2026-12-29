# Tasks: Workbench Overlays and Data Exploration Components

## 1. Shared Overlay Anchor Helper, `Tooltip`, and `Popover` (<= 2h)

- [x] **1.1 (Red)** Add `TypedDict` props and custom-element stubs (`headless-*`/`webcompy-*`) for `Tooltip` and `Popover` passing `uv run ty check`, plus failing tier-1 tests in `tests/unit/test_ui_overlay.py` covering `TEST-UIOVERLAY-012`, `TEST-UIOVERLAY-013`, and `TEST-UIOVERLAY-014`, and tier-2 capture-phase browser tests in `tests/browser/test_ui_overlay_capture.py` (new) for `TEST-UIOVERLAY-FLOW-001`.
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_overlay.py && scripts/run-browser-tests.sh` (expected Red).
- [x] **1.2 (Green)** Extract shared overlay anchor helper (`placement`/`align`, `to="body"`) from `Dropdown` and implement three-namespace `Tooltip` and `Popover` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` without weakening protected tests.
  - Verify: `uv run python -m pytest tests/unit/test_ui_overlay.py && scripts/run-browser-tests.sh && uv run ty check`

## 2. `SplitPane`, `KeyValue`, `EmptyState`, `Chip`, and `Stat` (<= 2h)

- [x] **2.1 (Red)** Add `TypedDict` props and custom-element stubs for `SplitPane`, `Stat`, `KeyValue`, `EmptyState`, and `Chip` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_workbench_kpi.py` (new) covering `TEST-UIDATA-001`, `TEST-UIDATA-005`, `TEST-UIDATA-006`, and `TEST-UIDATA-007`.
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_workbench_kpi.py` (expected Red).
- [x] **2.2 (Green)** Implement three-namespace `SplitPane`, `Stat` (neutral/inverse delta + guarded pure-SVG sparkline), `KeyValue` (`AsyncSchedulerPort` + `str()` + `ClipboardPort`), `EmptyState`, and `Chip`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_workbench_kpi.py && uv run ty check`

## 3. `DataTable` and `Pagination` (<= 2h)

- [x] **3.1 (Red)** Add `TypedDict` props and custom-element stubs for `DataTable`, `ColumnConfig`, and `Pagination` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_data_table.py` (new) covering `TEST-UIDATA-002`, `TEST-UIDATA-003`, `TEST-UIDATA-004`, and `TEST-UIDATA-008` (all 7 components `cls`/`cls_*` + 3-namespace parity).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_data_table.py` (expected Red).
- [x] **3.2 (Green)** Implement three-namespace `DataTable` (`ColumnConfig`, shallow `dataclasses.fields()`, `QueryResult[R]` with `AsyncSchedulerPort` retry, `text/csv;charset=utf-8` `DownloadPort` CSV export) and `Pagination`, wiring lazy exports in `webcompy/ui/__init__.py`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_data_table.py && uv run ty check`

## 4. Docs, Governance Sync & Full Suite Verification (<= 1h)

- [x] **4.1** Register `UIDATA` in `openspec/SPEC_INDEX.md`, update `openspec/SPEC_INDEX.md` mappings, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages (`python3 scripts/generate_api_reference.py`) with workbench and data components.
  - Verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check-docstrings.py && python3 scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
