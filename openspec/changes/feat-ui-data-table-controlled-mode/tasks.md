# Tasks: `feat-ui-data-table-controlled-mode`

## 1. Headless & Themed DataTable Controlled Mode (< 2h)

- [ ] 1.1 Add failing unit tests in `tests/unit/test_ui_data_table.py` for manual flags, `total_rows`, non-slicing, page-local `row_key=None`, controlled `page`/sort callbacks without pre-writes, `draft_filter` + `FakeTransitionPort` debounce/cancel/echo-back/atomic notification, `filter_debounce_ms` validation, `on_export`, explicit `loading`/`fetching` SWR, and themed forwarding.
- [ ] 1.2 Implement all 14 controlled-mode props and behaviors in `headless/_data_table.py` and `components/_data_table.py`, including Google-style docstrings.

## 2. FlowUI Integration & Acceptance Tests (< 1h)

- [ ] 2.1 Add `filter_query` and all 14 controlled-mode parameters across all three `@overload`s, implementation, forwarding dict, and docstring of `FlowUI.data_table()` with zero `# type: ignore`.
- [ ] 2.2 Add unit tests in `tests/unit/test_flow_controls_and_widgets.py`, typing tests in `tests/unit/test_flow_typing.py`, and acceptance tests in `tests/acceptance/components/test_ui_data_table_controlled.py` (`TEST-UIDATA-010`, `TEST-UIDATA-011`, `TEST-FLOW-012`).

## 3. Docs, API Reference & Dual-Run Baseline (< 1h)

- [ ] 3.1 Update `docs_app/documents/ui_data.md` and `docs_app/documents/basic_flow_ui.md` in natural English with controlled-mode and `use_query(..., keep_previous_data=True)` guidance.
- [ ] 3.2 Regenerate API reference (`generate_api_reference.py`), search index (`generate_docs_search_index.py`), and `tests/.dualrun/` baseline (`classify_tests(Path('.'))`).

## 4. Verification, Review Loop & Archive (< 1h)

- [ ] 4.1 Run full local CI checks (`ruff`, `ty`, `pydoclint`, docstrings, browser imports, doc-spec refs, llms docs, api-ref, search index, protected tests + `--trace`, OpenSpec validate, audit_specs, full `pytest tests/`).
- [ ] 4.2 Verify controlled `DataTable` in real Pyodide/Chromium (`webcompy inspect`) for both SSR and SSG (`--single-file`) and `docs_app` `/documents/ui/data` & `/documents/api/ui`.
- [ ] 4.3 Run fresh `research` subagent review loop until 0 Must Fix & 0 Should Improve.
- [ ] 4.4 Sync specs, archive OpenSpec change, re-verify CI checks, run final post-archive flat review, write `.tmp/report-feat-ui-data-table-controlled-mode.md`, and draft PR body.
