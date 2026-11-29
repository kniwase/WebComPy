# Proposal

## Why

WebComPy is a fast-evolving Python frontend framework whose current APIs (`@define_component()`, `Signal`/`use_state`, `WebComPyApp`, typed RPC, ASGI host embedding, and headless/themed UI primitives) are largely absent from LLM pretraining corpora, causing AI coding assistants to hallucinate outdated or non-existent patterns. Exposing `llmstxt.org`-compliant documentation endpoints (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and URL-mirrored `/documents/<category>/<slug>.md`) directly at `https://webcompy.net/`, surfacing them across the docs site, READMEs, and Python packages, and enforcing continuous freshness through CI checks and contributor/review governance ensures both human developers and AI agents can discover accurate, up-to-date guidance.

## What Changes

- **Virtual Static Routes and CLI Discovery (`cli`, `ssg-via-ssr`)**:
  - Add a `StaticRoute` dataclass and `static_routes: Callable[[], Sequence[StaticRoute]] | None = None` field to `WebComPyBuildConfig` (`webcompy_cli.config`) for programmatic text/binary endpoints served alongside the application.
  - Validate virtual route paths fail-fast at startup/build (normalizing leading `/`, rejecting empty paths, `..` segments, `/_webcompy*` reserved prefixes, and collisions with `app.routes`, PWA outputs, or `static_files_dir`).
  - Register each `StaticRoute` as an exact Starlette `Route` (never `Mount`, avoiding 307 trailing-slash redirects) before `html_route`, returning `200 OK` with UTF-8 `Content-Type` and `base_url` prefix support; invoke handlers per request in `dev` mode (compatible with uvicorn factory reload) and serve consistently in `prod` mode.
  - Export registered `static_routes` during `generate_static_site()` by fetching each route through `httpx.ASGITransport` and writing response bytes to `dist/<path>` prior to PWA precache enumeration, while keeping `WebComPyServerConfig.mounts` non-exported.
  - Add an `epilog` to the top-level CLI parser in `webcompy_cli._argparser.get_params()` pointing users and agents to `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`.
- **`docs_app` LLM Documentation Generation (`docs-llms-txt`, `docs-site-documents`)**:
  - Author `docs_app/llms_preamble.md` with `# WebComPy`, a summary blockquote, and a heading-free preamble (no `##` headings, complying with `llmstxt.org`) covering core concepts (dual environment, reactivity by default, Light DOM custom elements, DI ports, FastAPI/Starlette ASGI coexistence), anti-hallucination guardrails, a minimal working counter snippet, an essential API cheat sheet, and pointers to bundles and `.md` endpoints.
  - Implement `docs_app/_llms.py` wired into `docs_app/webcompy_config.py` via `static_routes`, reading `DOCS_SECTIONS` in `docs_app/docs_manifest.py` (8 categories, 79 pages) as the single source of truth, reusing `webcompy.template._frontmatter.split_frontmatter`, AST-resolving all 79 Markdown sources (including the 3 component-backed UI pages) and 19 runnable demo `app.py` attachments, stripping HTML comment markers (`<!-- author:* -->`, `<!-- generated:* -->`), and inlining demo source code blocks.
  - Serve and SSG-export four tiers/views: `/llms.txt` (curated preamble + categorized `##` index linking `https://webcompy.net/documents/<category>/<slug>.md` + `## Optional`), `/llms-small.txt` (compact single-file bundle covering preamble, `Getting Started`, `Basic Usage`, `Server & Tooling`, plus `.md` links for remaining categories), `/llms-full.txt` (full bundle of all 79 normalized documents with inlined demos), and 79 `/documents/<category>/<slug>.md` URL-mirrored Markdown endpoints.
  - Exclude `llms_preamble.md` (alongside `static/**` and `dist/**`) via `resource_exclude` in `docs_app/webcompy_config.py` so it is never copied into `/_webcompy-resource/`.
- **Discovery Surfaces Across Site, READMEs, and Python Packages (`docs-llms-txt`, `docs-site-home`, `docs-site-documents`)**:
  - Promote the site footer (`Source Code`, `Discussions`, and `<a href="/llms.txt">llms.txt</a>`) into `DocsRoot` (`docs_app/layout/__init__.py`) so it renders across Home and all `/documents/*` pages while removing the Home-only duplicate footer in `HomeContent` and preserving Home's four-band layout.
  - Add a "For LLMs & AI Coding Agents" card on `/documents` (`docs_app/pages/document/home.py`) respecting sequential `H1 -> H2` heading hierarchy and linking `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and `<page-url>.md` usage.
  - Add `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` to `<head>` in `docs_app/app.py`.
  - Add `llms.txt`, `llms-small.txt`, and `llms-full.txt` links to `README.md` and `README.ja.md`.
  - Add `https://webcompy.net/llms.txt` discovery references to the top-level `__init__.py` module docstrings of all four packages (`webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`), key entry-point docstrings (`WebComPyApp`, `define_component`, `Router`, `Signal`, `create_asgi_app`, `generate_static_site`, `TestRenderer`), and `[project.urls]` (`Documentation`, `"LLM Docs"`) in all four `packages/*/pyproject.toml` files.
- **Four-Layer Freshness Governance (`docs-llms-txt`, `doc-spec-references`)**:
  - Layer 1: Codify `openspec/specs/docs-llms-txt/spec.md` and update `openspec/SPEC_INDEX.md`.
  - Layer 2: Add `scripts/check_llms_docs.py` (validating `llmstxt.org` structure, UTF-8 without BOM, absolute `https://webcompy.net/` URLs, 79-page coverage, 19 demo source resolutions, public symbol existence in `llms_preamble.md` via `scripts/_api_surface.py`, and size budgets for `llms.txt` and `llms-small.txt`) in CI (`.github/workflows/ci.yml` `openspec` job) and `.agents/skills/webcompy-local-ci/SKILL.md`; extend `scripts/check-doc-spec-refs.py` to scan `docs_app/llms_preamble.md`.
  - Layer 3: Add a mandatory semantic-freshness review perspective (Must Fix when core APIs, recommended idioms, or docs structure change without updating `llms_preamble.md`) in `.agents/skills/webcompy-review/SKILL.md`.
  - Layer 4: Update `openspec/config.yaml` (`rules.tasks`), `AGENTS.md`, `.agents/skills/webcompy-docs-development/SKILL.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `.github/PULL_REQUEST_TEMPLATE.md`.

## Capabilities

### New Capabilities
- `docs-llms-txt`: Generation, SSR/SSG delivery, multi-tier bundling (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and mirrored `/documents/<category>/<slug>.md`), cross-surface discovery, and four-layer freshness governance for LLM-facing WebComPy documentation.

### Modified Capabilities
- `cli`: Add `StaticRoute` and `WebComPyBuildConfig.static_routes` for virtual static endpoints served as exact Starlette `Route` entries in dev/prod SSR, plus a documentation/`llms.txt` CLI `--help` epilog.
- `ssg-via-ssr`: Export registered `WebComPyBuildConfig.static_routes` over `ASGITransport` into `dist/` during `generate_static_site()` prior to PWA precache calculation, preserving non-export of `WebComPyServerConfig.mounts`.
- `docs-site-home`: Render the Home landing page's footer band through the shared `DocsRoot` footer (including the `llms.txt` link) without duplicating footers.
- `docs-site-documents`: Display the shared site footer with `llms.txt` link across docs pages, add the `/documents` LLM discovery card, emit the `<link rel="alternate" type="text/markdown" href="/llms.txt">` head link, and exclude `llms_preamble.md` from package resources.
- `doc-spec-references`: Include `docs_app/llms_preamble.md` in the file set scanned by `scripts/check-doc-spec-refs.py` for retired API names and dangling spec references.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change. The PyPI publication constraint (GitHub `#subdirectory=` install URLs and PyScript package resolution) remains unchanged, and `docs_app/llms_preamble.md` aligns its installation guidance with the current GitHub install workflow until PyPI releases are published.

## Non-goals

- Publishing internal OpenSpec specification documents (`openspec/specs/`) under `webcompy.net` (published LLM docs cover user-facing `docs_app/documents/` pages only).
- Hosting an MCP server or remote RAG vector search service.
- Implementing header-based `Accept: text/markdown` content negotiation on HTML routes (static hosting portability relies on URL-mirrored `.md` endpoints).
- Adding `llms.txt` links to every internal or leaf symbol docstring across all four packages (limited to package `__init__.py` modules and primary entry points to avoid API Reference bloat).
- Committing generated `llms-full.txt` or duplicate `.md` files to Git (generated dynamically during SSR and written to `dist/` during SSG).

## Impact

- **CLI & Config (`packages/webcompy-cli`)**: `webcompy_cli/config/_build_config.py`, `webcompy_cli/config/__init__.py`, `webcompy_cli/_server.py`, `webcompy_cli/_generate.py`, `webcompy_cli/_argparser.py`.
- **Docs App (`docs_app`)**: `llms_preamble.md` (new), `_llms.py` (new), `webcompy_config.py`, `app.py`, `layout/__init__.py`, `templates/home.py`, `pages/document/home.py`, `static/styles/components.css`, `documents/server_project_configuration.md`, `documents/api_server_cli.md` (regenerated), `docs_search_index.py` (regenerated).
- **Packages & Metadata (`packages/*`)**: Top-level `__init__.py` and `pyproject.toml` across `webcompy`, `webcompy-server`, `webcompy-cli`, and `webcompy-testing`; key entry-point docstrings (`_app.py`, `_generator.py`, `_router.py`, `_base.py`, `_server.py`, `_generate.py`, `_renderer.py`) and regenerated API Reference pages.
- **Scripts, CI & Governance**: `scripts/check_llms_docs.py` (new), `scripts/check-doc-spec-refs.py`, `.github/workflows/ci.yml`, `README.md`, `README.ja.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `AGENTS.md`, `openspec/SPEC_INDEX.md`, `openspec/config.yaml`, `.github/PULL_REQUEST_TEMPLATE.md`, `.agents/skills/{webcompy-docs-development,webcompy-local-ci,webcompy-review}/SKILL.md`.
- **Tests**: Unit tests for CLI `static_routes` & SSG export, unit tests for `docs_app/_llms.py` and `scripts/check_llms_docs.py`, Playwright E2E tests in `e2e/docs/test_llms_txt.py` (`prod` and `static`), and `e2e/docs/test_home.py` / `test_documents.py` footer assertions.
