# Spec Delta

## ADDED Requirements

### Requirement: Documentation site shall document FileInput and FileDropzone with dual-mode E2E coverage

`docs_app/` SHALL document `FileInput` and `FileDropzone` (props, `Field` validation, `accept` / `on_reject` handling, and `LocalFile` consumption) with synchronized API reference and `llms.txt` entries, verified by Playwright E2E tests across both `pyodide` and `micropython-worker` runtime modes.

#### Scenario: File control documentation and E2E verification succeed
- **WHEN** `docs_app` is built and Playwright E2E tests exercise `FileInput` and `FileDropzone`
- **THEN** file selection, drag-and-drop without browser navigation, and clear/re-selection SHALL succeed with zero console errors
