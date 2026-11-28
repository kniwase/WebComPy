# Spec Delta

## Purpose

Defines the LLM-facing documentation suite published under https://webcompy.net/ — including /llms.txt, /llms-small.txt, /llms-full.txt, and URL-mirrored .md page endpoints — together with cross-surface discovery links and continuous freshness governance.

## ADDED Requirements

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
- **AND** the output SHALL include the preamble plus full normalized contents of all 79 manifest documentation pages with inlined demo sources

### Requirement: Preamble SHALL provide concepts, guardrails, minimal example, and essential API cheat sheet

The authored preamble (`docs_app/llms_preamble.md`) placed before the first `##` section SHALL remain free of Markdown heading lines and SHALL cover WebComPy's dual-environment model, reactivity-by-default and Light DOM principles, anti-hallucination guardrails, a runnable minimal example, an essential public API cheat sheet, and bundle pointers.

#### Scenario: Heading-free preamble complies with llmstxt.org parser rules

- **WHEN** `docs_app/llms_preamble.md` and generated `/llms.txt` before the first `##` category heading are parsed
- **THEN** no `##` or deeper Markdown heading lines SHALL appear inside the preamble
- **AND** every public symbol referenced in the essential API cheat sheet SHALL resolve against the current codebase API surface

### Requirement: Every manifest documentation page SHALL have a normalized mirrored Markdown endpoint

Every page in `DOCS_SECTIONS` (all 79 pages, including component-backed UI pages) SHALL be exposed at `/documents/<category>/<slug>.md` with normalized Markdown body text: HTML generator/author markers stripped and, for demo-backed pages (Guides, Examples, and Migration), the referenced `_demos/**/app.py` source appended as a fenced Python code block.

#### Scenario: Mirroring standard and component-backed Markdown pages

- **WHEN** a client requests `/documents/getting-started/what-is-webcompy.md` or `/documents/basic/ui-primitives.md`
- **THEN** the server SHALL return `200 OK` with `text/markdown; charset=utf-8` and the normalized Markdown content

#### Scenario: Inlining runnable demo sources on demo-backed pages

- **WHEN** a client requests any of the 19 demo-backed `.md` endpoints (Guides steps 1–6, 12 Examples, or `from-jinja2-fastapi.md`)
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

All four packages (`webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`) SHALL reference `https://webcompy.net/llms.txt` in their top-level `__init__.py` docstrings, primary entry-point docstrings (`WebComPyApp`, `define_component`, `Router`, `Signal`, `create_asgi_app`, `generate_static_site`, `TestRenderer`), and `[project.urls]` (`Documentation` and `LLM Docs`). `python -m webcompy --help` SHALL display these URLs in its epilog.

#### Scenario: Package and entry-point docstrings preserve docstring conventions

- **WHEN** `scripts/check-docstrings.py` and `uv run pydoclint` run after updating package and entry-point docstrings
- **THEN** all docstring checks SHALL pass with zero violations and no OpenSpec artifact references
- **AND** `help(webcompy)` and the primary entry-point docstrings SHALL expose `https://webcompy.net/llms.txt`

#### Scenario: Package metadata and CLI help surface LLM URLs

- **WHEN** package `[project.urls]` metadata or `python -m webcompy --help` output is inspected
- **THEN** `Documentation` (`https://webcompy.net/documents/`) and `LLM Docs` (`https://webcompy.net/llms.txt`) SHALL be present

### Requirement: Multi-layer CI and governance checks SHALL keep LLM docs synchronized

A validation script (`scripts/check_llms_docs.py`) SHALL run in CI and local CI to verify `llmstxt.org` format, 79-page coverage, 19 demo resolutions, public symbol existence against `scripts/_api_surface.py`, and byte budgets for `llms.txt` and `llms-small.txt`. Review skills, OpenSpec task rules, and contributor guides SHALL enforce keeping `llms_preamble.md` current when public APIs or docs change.

#### Scenario: CI drift gate detects stale or invalid LLM documentation

- **WHEN** a manifest page is missing, a demo file cannot resolve, a cheat-sheet symbol does not exist in the public API surface, `llmstxt.org` format rules are violated, or size budgets are exceeded
- **THEN** `scripts/check_llms_docs.py` SHALL report the violation and exit non-zero

#### Scenario: Governance rules require synchronous updates

- **WHEN** a PR modifies public APIs, core framework idioms, or `docs_app/` structure
- **THEN** OpenSpec task generation rules (`openspec/config.yaml`) and AI code review rules (`.agents/skills/webcompy-review/SKILL.md`) SHALL require verifying and updating `docs_app/llms_preamble.md` in the same PR
