# Spec Delta

## MODIFIED Requirements

### Requirement: Preamble SHALL provide concepts, guardrails, minimal example, and essential API cheat sheet

The authored preamble (`docs_app/llms_preamble.md`) placed before the first `##` section SHALL remain free of Markdown heading lines outside fenced code blocks and SHALL cover WebComPy's dual-environment and dual-client-runtime model (`runtime_mode="pyodide"` default main-thread Pyodide vs opt-in `runtime_mode="micropython-worker"` MicroPython main-thread + Pyodide App Worker mode, and `is_live_client()` vs `ENVIRONMENT == "pyscript"` / `IS_WORKER`), reactivity-by-default and Light DOM principles, P2P `MessageChannel` worker RPC (`use_worker`, `inject_worker_peer`), anti-hallucination guardrails (including port-based storage via `StoragePort` and async layout measurement via `await DomNodeRef.get_bounding_client_rect()`), a runnable minimal example, an essential public API cheat sheet, and bundle pointers, while keeping generated `/llms.txt` (`<= 50,000` UTF-8 bytes) and `/llms-small.txt` (`<= 300,000` UTF-8 bytes) within their byte budgets.

#### Scenario: Heading-free preamble complies with llmstxt.org parser rules and symbol verification
- **WHEN** `scripts/check_llms_docs.py` validates `docs_app/llms_preamble.md`, `/llms.txt`, `/llms-small.txt`, and `/llms-full.txt`
- **THEN** no `##` or deeper Markdown heading lines SHALL appear outside fenced code blocks inside the preamble, every public symbol referenced in the essential API cheat sheet (including `is_live_client`, `inject_worker_peer`, `StoragePort`, `FakeStoragePort`, and `BoundingClientRect`) SHALL resolve as an exported member of its row's declared module(s), all 84 manifest pages and 22 demo-backed pages SHALL be included, and `/llms.txt` and `/llms-small.txt` SHALL remain within their byte budgets
