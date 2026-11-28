# Design

## Context

See `proposal.md` (`Why`) for motivation. The implementation builds directly on the current `main` architecture (`docs_app/` and `packages/webcompy-cli/`):

- `docs_app/docs_manifest.py` defines `DOCS_SECTIONS` across 8 categories and 79 pages. Three UI documentation pages (`ui-primitives`, `overlay`, `disclosure`) use `component` page entries that load matching Markdown documents (`documents/ui_primitives.md`, `documents/overlay.md`, `documents/disclosure.md`), while 19 pages (6 Guides steps, 12 Examples, and `migration_from_jinja2_fastapi`) attach runnable demos under `docs_app/static/_demos/**/app.py`.
- Recent `main` updates (`#317`–`#320`) already switched `docs_app/webcompy_config.py` to `resource_transfer="used"`, introduced `split_frontmatter` reuse in `scripts/generate_docs_search_index.py`, added `<main id="main-content">`, `.skip-link`, and sequential `H1 -> H2` heading hierarchy in `DocsRoot` / `docs_app`, enabled `?v=<hash>` cache busting for `static_files_dir` and `webcompy.ui._styles`, shipped `docs_app/static/_headers` for Cloudflare Pages, and moved `webcompy start --dev` to uvicorn's import-string factory (`_create_dev_asgi_app`).
- Starlette `Mount` (used by `WebComPyServerConfig.mounts`) issues `307 Temporary Redirect` responses on non-slash paths such as `/llms.txt` -> `/llms.txt/`, and `generate_static_site()` deliberately skips exporting `mounts`.

## Goals / Non-Goals

**Goals:**
- Serve `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and all 79 `/documents/<category>/<slug>.md` endpoints dynamically in `webcompy start` (`dev` and `prod`) with `200 OK`, no `307` redirect, and UTF-8 `Content-Type` headers, and export them identically into `dist/` during `webcompy generate` via `ASGITransport`.
- Keep Git diffs compact and clean by authoring only `docs_app/llms_preamble.md` while generating index/bundle/mirrored outputs dynamically from `DOCS_SECTIONS`, frontmatter, and AST-resolved page/demo modules.
- Surface `/llms.txt` across the website (`<head>`, shared footer, `/documents`), `README.md` / `README.ja.md`, Python package docstrings, `pyproject.toml` `[project.urls]`, and CLI `--help`.
- Enforce continuous freshness with automated CI validation (`scripts/check_llms_docs.py` + `scripts/check-doc-spec-refs.py`) and project review/task governance.

**Non-Goals:**
- Publishing `openspec/specs/` internal specs or hosting a remote MCP/RAG service.
- Implementing `Accept: text/markdown` content negotiation on HTML page routes.
- Injecting URLs into every internal symbol docstring across the codebase (confined to top-level package `__init__.py` and primary entry-point classes/functions).
- Committing large generated bundles (`llms-full.txt`) or 79 duplicate `.md` files into Git.

## Decisions

### 1. `StaticRoute` + `WebComPyBuildConfig.static_routes` Over `WebComPyServerConfig.mounts`
- **Decision**: Introduce `StaticRoute(path, handler, media_type=None, cache_control=None)` and `WebComPyBuildConfig.static_routes: Callable[[], Sequence[StaticRoute]] | None = None` in `webcompy_cli.config`, registered as exact Starlette `Route` entries in `create_asgi_app()` before `html_route` and fetched over `httpx.ASGITransport` in `generate_static_site()`.
- **Alternatives rejected**:
  - *Reusing `WebComPyServerConfig.mounts`*: Starlette `Mount("/llms.txt", ...)` returns `307` redirects to trailing-slash paths that break LLM fetchers, and `ssg-via-ssr` explicitly keeps `mounts` unexported.
  - *Standalone build script outside `webcompy-cli`*: Forces a two-step SSG workflow, provides no live SSR dynamic rendering during `webcompy start --dev`, and risks re-triggering resource packaging if output lands in `docs_app/static/`.
- **Integration with recent `main` changes**:
  - *Uvicorn factory dev reload (`#319`)*: `_create_dev_asgi_app()` re-imports `docs_app/webcompy_config.py` cleanly, and invoking `route.handler()` per request in `mode="dev"` guarantees edits to `.md` docs, `llms_preamble.md`, or `_demos/**/app.py` take effect immediately without restarting the server.
  - *Cache busting (`#318`)*: `_compute_asset_hashes()` only hashes `webcompy.ui._styles` and `static_files_dir`, so `<link rel="alternate" type="text/markdown" href="/llms.txt">` remains canonical without a `?v=` query parameter, and `docs_app/static/_headers` marks only `/_webcompy-assets/*` and `/_webcompy-app-package/*` as `immutable`.
  - *Resource isolation*: Virtual static routes bypass `static_files_dir` and never interact with `resource_allow_list`.
- **Collision & Security Guardrails**: `_resolve_static_routes()` normalizes paths, strips leading slashes for relative disk layout, rejects empty paths, `..` traversal, `{`/`}` template braces, `/_webcompy*` reserved prefixes, `index.html`/`404.html`, duplicate paths, directory-prefix overlaps with `app.routes`, sibling `static_routes`, or `static_files_dir`, and collisions with `PWA_OUTPUT_NAMES` or `WebComPyServerConfig.mounts` prefixes, failing fast with `WebComPyException`. In `mode="prod"`, rendered response bytes are cached per route on first evaluation (`asyncio.to_thread` for sync handlers); in `mode="dev"`, handlers continue to run per request.

### 2. Clean Authored Preamble + AST-Resolved Generator (`docs_app/llms_preamble.md` + `docs_app/_llms.py`)
- **Decision**: Separate authored conceptual guidance (`docs_app/llms_preamble.md`) from machine-generated structure (`docs_app/_llms.py`), and resolve page Markdown sources and demo `app.py` paths by AST-parsing the page Python modules derived from `page_component_ref(entry)`.
- **Rationale**:
  - Keeping HTML markers out of `llms_preamble.md` avoids polluting published `/llms.txt` output, while `<!-- author:* -->` / `<!-- generated:* -->` markers inside `docs_app/documents/api_*.md` are stripped cleanly when emitting `.md` endpoints and bundles.
  - AST inspection of `docs_app/pages/document/*.py` resolves both `load_markdown_document(...)` (covering the 3 component-backed UI pages without duplicating a manual map) and `demo_app` / `demo_path` (covering all 19 demo-backed pages across Guides, Examples, and Migration) without executing browser component setup at config import time.
  - Reuses `webcompy.template._frontmatter.split_frontmatter` consistently with `scripts/generate_docs_search_index.py`.
  - `docs_app/webcompy_config.py` sets `resource_exclude=["llms_preamble.md", "static/**", "dist/**"]` so `llms_preamble.md` is excluded from `/_webcompy-resource/` and `ServerResourcePort`.

### 3. Tiered Bundle Architecture (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, 79 `.md`)
- **Decision**: Publish four synchronized views targeting different agent consumption modes:
  - `/llms.txt` (~15–20 KB / ~4K–5K tokens): `# WebComPy`, summary `>`, heading-free preamble (concepts, anti-hallucination guardrails, ~25-line working example, compact public API cheat sheet, bundle pointers), categorized `##` links to `https://webcompy.net/documents/<category>/<slug>.md` with frontmatter descriptions, and `## Optional` (Examples, Migration, `/llms-small.txt`, `/llms-full.txt`).
  - `/llms-small.txt` (~160–200 KB / ~40K–50K tokens): Preamble + normalized full content of `Getting Started` (5), `Basic Usage` (14), and `Server & Tooling` (5), plus `.md` index links for remaining categories so smaller context windows get complete core day-1 coverage.
  - `/llms-full.txt` (~1.0 MB / ~255K tokens): Preamble + all 79 normalized Markdown pages with the 19 demo `app.py` sources inlined as fenced `python` blocks.
  - `/documents/<category>/<slug>.md` (79 routes): Per-page normalized Markdown (plus inlined demo source where applicable), non-conflicting with SSG `dist/documents/<category>/<slug>/index.html` directories.

### 4. Shared Site Footer, Discovery UI, and Python Package References
- **Decision**: Promote `.footer-strip` from `HomeContent` (`docs_app/templates/home.py`) into `DocsRoot` (`docs_app/layout/__init__.py`) after `<main id="main-content">` (moving `.footer-strip` / `.footer-note` CSS to `docs_app/static/styles/components.css`), add a plain `<a href="/llms.txt">llms.txt</a>` link outside the SPA router, add a "For LLMs & AI Coding Agents" card on `/documents` respecting `H1 -> H2` heading hierarchy, add `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` in `docs_app/app.py`, update `README.md` / `README.ja.md`, and add concise `https://webcompy.net/llms.txt` pointers in the 4 package `__init__.py` modules, 7 primary entry-point docstrings, 4 `packages/*/pyproject.toml` `[project.urls]` (`Documentation`, `LLM Docs`), and `python -m webcompy --help` epilog.
- **Alternatives rejected**:
  - *Duplicating footer in both `HomeContent` and `DocsLayout`*: Creates maintenance drift and misses `NotFound` pages; placing one `<footer>` landmark in `DocsRoot` preserves Home's four-band visual layout while giving every route consistent discovery.
  - *Adding `llms.txt` URLs to all ~400 public symbols*: Bloats generated `api_*.md` pages and `llms-full.txt`; limiting to package roots and primary entry points keeps docstrings high-signal and `api-docstrings/spec.md`-compliant.

### 5. Four-Layer Freshness Governance
- **Decision**: Combine mechanical checks (`scripts/check_llms_docs.py` in CI `openspec` job + `scripts/check-doc-spec-refs.py` scanning `docs_app/llms_preamble.md`) with process rules (`.agents/skills/webcompy-review/SKILL.md` Must Fix perspective, `openspec/config.yaml` `rules.tasks`, `AGENTS.md`, `webcompy-docs-development/SKILL.md`, `webcompy-local-ci/SKILL.md`, `CONTRIBUTING.*`, and `.github/PULL_REQUEST_TEMPLATE.md`).
- **Symbol Oracle**: `scripts/check_llms_docs.py` imports `scripts/_api_surface.py` and parses package exports via AST to build a per-module export map, validating that every backticked public identifier in column 3 of the `docs_app/llms_preamble.md` cheat-sheet table is actually exported by at least one module listed in column 2 of the same row (while skipping fenced code blocks when checking headings and dynamically verifying every `_demos/`-referencing page module), failing CI immediately on drift or wrong module attribution.

## Risks / Trade-offs

- [AST extraction misses an unconventionally structured page wrapper] → Enforce in `scripts/check_llms_docs.py` and `tests/test_docs_llms.py` that every `DOCS_SECTIONS` entry resolves a Markdown file and every page referencing `_demos/` resolves an existing `app.py` (failing loudly on unresolved pages or demos).
- [Static route path conflicts with future docs routes or static files] → Fail fast at `create_asgi_app()` / `generate_static_site()` startup with `WebComPyException` listing conflicting paths.
- [`AGENTS.md` size cap (`<= 24,000` bytes) exceeded when adding governance rule] → `AGENTS.md` is currently ~14.2 KB; keep the addition concise (~2–4 lines referencing `openspec/specs/docs-llms-txt/spec.md`) and verify with `scripts/check-doc-spec-refs.py`.
- [`llms-small.txt` or `llms.txt` grows past context-window targets as docs expand] → Enforce explicit byte budgets in `scripts/check_llms_docs.py` (e.g., `llms.txt <= 50 KB`, `llms-small.txt <= 300 KB`) so unintended bloat is caught in CI.
- [Modifying `StaticRoute` / entry-point docstrings triggers `api_server_cli.md` or `api_*.md` drift] → Include `scripts/generate_api_reference.py` and `scripts/generate_docs_search_index.py` regeneration + `--check` gates explicitly in `tasks.md`.
