# Tasks: Workbench Overlays and Data Exploration Components

## 1. Shared Overlay Anchor Helper, `Tooltip`, and `Popover` (<= 2h)

- [ ] **1.1 (Red)** Add failing tests for `Tooltip` (`TEST-UIOVERLAY-012`) and `Popover` (`TEST-UIOVERLAY-013`) covering `Teleport`/`Transition`, hydration-stable IDs, `positioning="anchor"|"none"`, `data-state`, listener cleanup, and three-namespace parity.
  - Verify: `uv run pytest tests/ui/test_overlay.py` (expected Red).
- [ ] **1.2 (Green)** Extract shared overlay anchor helper from `Dropdown` and implement three-namespace `Tooltip` and `Popover` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
  - Verify: `uv run pytest tests/ui/test_overlay.py && uv run pyright`

## 2. `SplitPane`, `KeyValue`, `EmptyState`, `Chip`, and `Stat` (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `SplitPane` (`TEST-UIDATA-001`), `Stat` (`TEST-UIDATA-005`), `KeyValue` with `ClipboardPort` (`TEST-UIDATA-006`), and `EmptyState`/`Chip` + three-namespace parity (`TEST-UIDATA-007`).
  - Verify: `uv run pytest tests/ui/test_workbench_kpi.py` (expected Red).
- [ ] **2.2 (Green)** Implement three-namespace `SplitPane`, `Stat` (inverse delta + pure-SVG sparkline), `KeyValue` (`ClipboardPort`), `EmptyState`, and `Chip`.
  - Verify: `uv run pytest tests/ui/test_workbench_kpi.py && uv run pyright`

## 3. `DataTable` and `Pagination` (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for `DataTable` normalization + `QueryResult[R]` loading/fetching/error/`None` states (`TEST-UIDATA-002`), `row_key` + filter→sort→paginate + `DownloadPort` CSV export (`TEST-UIDATA-003`), and `Pagination` (`TEST-UIDATA-004`).
  - Verify: `uv run pytest tests/ui/test_data_table.py` (expected Red).
- [ ] **3.2 (Green)** Implement three-namespace `DataTable` (`ColumnConfig`, duck-typing, `QueryResult[R]`, `DownloadPort` CSV export) and `Pagination`.
  - Verify: `uv run pytest tests/ui/test_data_table.py && uv run pyright`

## 4. Docs, Governance Sync & Full Suite Verification (<= 1h)

- [ ] **4.1** Update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages with workbench and data components.
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
