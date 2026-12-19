## MODIFIED Requirements

### Requirement: Python packages and CLI help SHALL surface llms.txt discovery references

All six published workspace packages (`webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`, `webcompy_data`, `webcompy_data_server`) SHALL reference `https://webcompy.net/llms.txt` in their top-level `__init__.py` docstrings, primary entry-point docstrings (including `QueryContract`, `SqliteWorkerConnection`, and `DataServerPlugin`), and `[project.urls]` (`Documentation` and `LLM Docs`), alongside `python -m webcompy --help`.

#### Scenario: Package and entry-point docstrings preserve docstring conventions

- **WHEN** `scripts/check-docstrings.py` and `uv run pydoclint` run after updating package and entry-point docstrings across all six packages
- **THEN** all docstring checks SHALL pass with zero violations and no OpenSpec artifact references
- **AND** `help(...)` on each workspace package and primary entry point SHALL expose `https://webcompy.net/llms.txt`

#### Scenario: Package metadata and CLI help surface LLM URLs

- **WHEN** `[project.urls]` metadata across all six workspace `pyproject.toml` files or `python -m webcompy --help` output is inspected
- **THEN** `Documentation` (`https://webcompy.net/documents/`) and `LLM Docs` (`https://webcompy.net/llms.txt`) SHALL be present

## ADDED Requirements

### Requirement: LLM preamble and check_llms_docs.py SHALL cover webcompy_data and webcompy_data_server idioms and guardrails

`docs_app/llms_preamble.md` and `scripts/check_llms_docs.py` SHALL include `webcompy_data` and `webcompy_data_server` in the heading-free architectural overview, anti-hallucination guardrails (no raw-SQL RPC endpoints, root `WorkerDataSource` `shared=True` Pinning, placing `connections.toml` outside `app_package_path`), and essential API cheat-sheet export verification while staying within `/llms.txt` and `/llms-small.txt` byte budgets.

#### Scenario: check_llms_docs.py verifies data-package cheat-sheet exports and inlined SQLite demo sources

- **WHEN** `python3 scripts/check_llms_docs.py` runs
- **THEN** every `webcompy_data` and `webcompy_data_server` symbol in `docs_app/llms_preamble.md` SHALL resolve on its declared module, `/documents/examples/local-sqlite-analytics.md` and `/llms-full.txt` SHALL inline the demo's `app.py` and `db_worker.py` sources, all 91 manifest pages and 23 demo-backed pages SHALL be included, and all format and byte-budget checks SHALL pass
