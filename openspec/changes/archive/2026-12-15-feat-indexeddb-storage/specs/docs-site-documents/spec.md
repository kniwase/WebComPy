# Spec Delta

## ADDED Requirements

### Requirement: Documentation site shall cover IndexedDBPort and use_indexed_db

`docs_app/` SHALL document `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, `IndexedDBPort`, and `StorageQuotaError`—including main-thread reactive usage, worker-side `inject(INDEXED_DB_PORT_KEY)` binary persistence, and when to choose `use_indexed_db` vs `use_local_storage`—with synchronized API reference and `llms.txt` entries.

#### Scenario: Storage documentation builds and passes link/llms checks
- **WHEN** `webcompy generate` and `python3 scripts/check_llms_docs.py` run on `docs_app`
- **THEN** all storage cross-links, API reference entries, and `llms*.txt` budgets SHALL validate without error
