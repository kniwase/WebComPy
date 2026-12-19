# Docs LLMs Txt Specification

## Purpose

Defines the LLM-facing documentation suite published under https://webcompy.net/ — including /llms.txt, /llms-small.txt, /llms-full.txt, and URL-mirrored .md page endpoints — together with cross-surface discovery links and continuous freshness governance.

## Requirements

### Requirement: Docs site SHALL serve llmstxt.org-compliant index and context bundles

The documentation application SHALL publish `/llms.txt`, `/llms-small.txt`, and `/llms-full.txt` in UTF-8 plain text without a byte-order mark, served with `200 OK` and no redirects. `/llms.txt` SHALL follow the `llmstxt.org` hierarchy: a single `# WebComPy` H1, a summary blockquote, a heading-free preamble, `##` category link sections derived from `DOCS_SECTIONS`, and a final `## Optional` section.

#### Scenario: Serving /llms.txt with valid llmstxt.org structure

- **WHEN** a client requests `GET /llms.txt`
- **THEN** the response status SHALL be `200 OK` without redirects, encoded as UTF-8 without BOM
- **AND** the document SHALL start with `# WebComPy` followed by a summary blockquote, a heading-free preamble, categorized `##` sections linking `https://webcompy.net/documents/<category>/<slug>.md` with frontmatter descriptions, and a final `## Optional` section containing Examples, Migration, and context bundle links

#### Scenario: Serving /llms-small.txt compact bundle

- **WHEN** a client requests `GET /llms-small.txt`
- **THEN** the response status SHALL be `200 OK`
- **AND** the output SHALL include the preamble plus full normalized contents of `Getting Started`, `Basic Usage`, and `Server & Tooling` alongside `.md` index links for remaining categories

#### Scenario: Serving /llms-full.txt complete bundle

- **WHEN** a client requests `GET /llms-full.txt`
- **THEN** the response status SHALL be `200 OK`
- **AND** the output SHALL include the preamble plus full normalized contents of all manifest documentation pages in `DOCS_SECTIONS` with inlined demo sources

### Requirement: Preamble SHALL provide concepts, guardrails, minimal example, and essential API cheat sheet

The authored preamble (`docs_app/llms_preamble.md`) placed before the first `##` section SHALL remain free of Markdown heading lines outside fenced code blocks and SHALL cover WebComPy's dual-environment and dual-client-runtime model (`runtime_mode="pyodide"` default main-thread Pyodide vs experimental opt-in `runtime_mode="micropython-worker"` MicroPython main-thread + Pyodide App Worker mode, and `is_live_client()` vs `ENVIRONMENT == "pyscript"` / `IS_WORKER`), reactivity-by-default and Light DOM principles, P2P `MessageChannel` worker RPC (`use_worker`, `inject_worker_peer`), anti-hallucination guardrails (including port-based storage via `StoragePort` and async layout measurement via `await DomNodeRef.get_bounding_client_rect()`), a runnable minimal example, an essential public API cheat sheet, and bundle pointers, while keeping generated `/llms.txt` (`<= 50,000` UTF-8 bytes) and `/llms-small.txt` (`<= 300,000` UTF-8 bytes) within their byte budgets.

#### Scenario: Heading-free preamble complies with llmstxt.org parser rules and symbol verification

- **WHEN** `scripts/check_llms_docs.py` validates `docs_app/llms_preamble.md`, `/llms.txt`, `/llms-small.txt`, and `/llms-full.txt`
- **THEN** no `##` or deeper Markdown heading lines SHALL appear outside fenced code blocks inside the preamble, every public symbol referenced in the essential API cheat sheet (including `is_live_client`, `inject_worker_peer`, `StoragePort`, `FakeStoragePort`, and `BoundingClientRect`) SHALL resolve as an exported member of its row's declared module(s), all manifest pages and demo-backed pages registered in `DOCS_SECTIONS` SHALL be included, and `/llms.txt` and `/llms-small.txt` SHALL remain within their byte budgets

### Requirement: Every manifest documentation page SHALL have a normalized mirrored Markdown endpoint

Every page in `DOCS_SECTIONS` (all manifest pages, including component-backed UI pages) SHALL be exposed at `/documents/<category>/<slug>.md` with normalized Markdown body text: HTML generator/author markers stripped and, for demo-backed pages (Guides, Examples, and Migration), the referenced `_demos/**/app.py` source appended as a fenced Python code block.

#### Scenario: Mirroring standard and component-backed Markdown pages

- **WHEN** a client requests `/documents/getting-started/what-is-webcompy.md` or `/documents/basic/ui-primitives.md`
- **THEN** the server SHALL return `200 OK` with `text/markdown; charset=utf-8` and the normalized Markdown content

#### Scenario: Inlining runnable demo sources on demo-backed pages

- **WHEN** a client requests any page whose module attaches a `_demos/` application (Guides steps, Examples, or `from-jinja2-fastapi.md`)
- **THEN** the Markdown response SHALL include the corresponding `docs_app/static/_demos/**/app.py` source as a fenced `python` code block

#### Scenario: Stripping generator markers from API Reference endpoints

- **WHEN** a client requests `/documents/api/*.md`
- **THEN** internal `<!-- author:* -->` and `<!-- generated:* -->` HTML comment markers SHALL be removed from the response body

### Requirement: Site UI, head metadata, and READMEs SHALL link to LLM documentation

The docs site SHALL advertise `/llms.txt` in `<head>` via `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">`, in the shared site footer across Home and `/documents/*`, and in a dedicated discovery card on `/documents` listing `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and `.md` URL usage. `README.md` and `README.ja.md` SHALL also link to these endpoints.

#### Scenario: Head alternate link and shared site footer discovery

- **WHEN** any docs site HTML page is rendered
- **THEN** `<head>` SHALL contain `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` without a `?v=` cache-busting query string
- **AND** the shared footer SHALL render a direct `<a href="/llms.txt">llms.txt</a>` anchor outside SPA router interception

#### Scenario: Documents index card and README discovery

- **WHEN** `/documents`, `README.md`, or `README.ja.md` is inspected
- **THEN** `/documents` SHALL render a "For LLMs & AI Coding Agents" card with sequential `H1 -> H2` heading hierarchy linking `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and `.md` endpoints
- **AND** both `README.md` and `README.ja.md` SHALL link to `https://webcompy.net/llms.txt`, `https://webcompy.net/llms-small.txt`, and `https://webcompy.net/llms-full.txt`

### Requirement: Python packages and CLI help SHALL surface llms.txt discovery references

All six published workspace packages (`webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`, `webcompy_data`, `webcompy_data_server`) SHALL reference `https://webcompy.net/llms.txt` in their top-level `__init__.py` docstrings, primary entry-point docstrings (`WebComPyApp`, `define_component`, `Router`, `Signal`, `create_asgi_app`, `generate_static_site`, `TestRenderer`, `QueryContract`, `SqliteWorkerConnection`, `DataServerPlugin`), and `[project.urls]` (`Documentation` and `LLM Docs`), alongside `python -m webcompy --help` displaying these URLs in its epilog.

#### Scenario: Package and entry-point docstrings preserve docstring conventions

- **WHEN** `scripts/check-docstrings.py` and `uv run pydoclint` run after updating package and entry-point docstrings across all six packages
- **THEN** all docstring checks SHALL pass with zero violations and no OpenSpec artifact references
- **AND** `help(...)` on each workspace package and primary entry point SHALL expose `https://webcompy.net/llms.txt`

#### Scenario: Package metadata and CLI help surface LLM URLs

- **WHEN** `[project.urls]` metadata across all six workspace `pyproject.toml` files or `python -m webcompy --help` output is inspected
- **THEN** `Documentation` (`https://webcompy.net/documents/`) and `LLM Docs` (`https://webcompy.net/llms.txt`) SHALL be present

### Requirement: Multi-layer CI and governance checks SHALL keep LLM docs synchronized

A validation script (`scripts/check_llms_docs.py`) SHALL run in CI and local CI to verify `llmstxt.org` format (ignoring headings inside fenced code blocks), complete `DOCS_SECTIONS` coverage, dynamic resolution of every demo-backed page referencing `_demos/`, per-module public symbol export membership against `scripts/_api_surface.py` and package `__init__.py` exports, and byte budgets for `llms.txt` and `llms-small.txt`. Review skills, OpenSpec task rules, and contributor guides SHALL enforce keeping `llms_preamble.md` current when public APIs or docs change.

#### Scenario: CI drift gate detects stale or invalid LLM documentation

- **WHEN** a manifest page is missing, a page module referencing `_demos/` fails to resolve an `app.py` source, a cheat-sheet symbol does not resolve on its row's declared module(s), `llmstxt.org` format rules are violated outside fenced code blocks, or size budgets are exceeded
- **THEN** `scripts/check_llms_docs.py` SHALL report the violation and exit non-zero

#### Scenario: Governance rules require synchronous updates

- **WHEN** a PR modifies public APIs, core framework idioms, or `docs_app/` structure
- **THEN** OpenSpec task generation rules (`openspec/config.yaml`) and AI code review rules (`.agents/skills/webcompy-review/SKILL.md`) SHALL require verifying and updating `docs_app/llms_preamble.md` in the same PR

### Requirement: LLM preamble and check_llms_docs.py SHALL cover webcompy_data and webcompy_data_server idioms and guardrails

`docs_app/llms_preamble.md` and `scripts/check_llms_docs.py` SHALL include `webcompy_data` and `webcompy_data_server` in the heading-free architectural overview, anti-hallucination guardrails (no raw-SQL RPC endpoints, root `WorkerDataSource` `shared=True` Pinning, placing `connections.toml` outside `app_package_path`), and essential API cheat-sheet export verification while staying within `/llms.txt` and `/llms-small.txt` byte budgets.

#### Scenario: check_llms_docs.py verifies data-package cheat-sheet exports and inlined SQLite demo sources

- **WHEN** `python3 scripts/check_llms_docs.py` runs
- **THEN** every `webcompy_data` and `webcompy_data_server` symbol in `docs_app/llms_preamble.md` SHALL resolve on its declared module, `/documents/examples/local-sqlite-analytics.md` and `/llms-full.txt` SHALL inline the demo's `app.py` and `db_worker.py` sources, all 91 manifest pages and 23 demo-backed pages SHALL be included, and all format and byte-budget checks SHALL pass
