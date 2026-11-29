# Tasks

## 1. CLI Virtual Static Routes & Help Epilog

- [x] 1.1 Add the `StaticRoute` dataclass (with Google-style docstrings) and `static_routes: Callable[[], Sequence[StaticRoute]] | None = None` field to `WebComPyBuildConfig` in `packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`, re-export `StaticRoute` from `packages/webcompy-cli/src/webcompy_cli/config/__init__.py`, and verify `uv run python scripts/check-docstrings.py` and `uv run pydoclint packages/webcompy-cli/src/webcompy_cli` pass.
- [x] 1.2 Implement fail-fast virtual route normalization/collision validation, exact Starlette `Route` registration (with `base_url` support, UTF-8 `Content-Type`, and per-request handler invocation in `dev` mode) in `packages/webcompy-cli/src/webcompy_cli/_server.py`, and `ASGITransport` export to `dist/` before PWA precache enumeration in `packages/webcompy-cli/src/webcompy_cli/_generate.py`; verify with unit tests in `tests/test_cli_static_routes.py` covering `200 OK` without `307` redirect, `Content-Type`, `dev` reload, `base_url` prefixing, collision errors, SSG `dist/` export, and non-export of `mounts` (updating `tests/.dualrun/ineligible.json` if needed).
- [x] 1.3 Add the documentation and `llms.txt` epilog (`https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`) to the top-level parser in `packages/webcompy-cli/src/webcompy_cli/_argparser.py`; verify `uv run python -m webcompy --help` output and `tests/test_docs_cli_reference.py` pass.
- [x] 1.4 Document `StaticRoute` and `WebComPyBuildConfig.static_routes` in `docs_app/documents/server_project_configuration.md` and regenerate `docs_app/documents/api_server_cli.md` via `uv run python scripts/generate_api_reference.py`; verify `scripts/generate_api_reference.py --check` and `tests/test_docs_links.py` pass.

## 2. LLM Documentation Generator & Preamble in `docs_app`

- [x] 2.1 Author `docs_app/llms_preamble.md` containing `# WebComPy`, a summary blockquote, and a heading-free preamble (no `##` headings) with core concepts, anti-hallucination guardrails, a runnable minimal counter snippet, an essential public API cheat sheet, and bundle pointers; verify `llmstxt.org` preamble compliance and zero retired API names.
- [x] 2.2 Implement `docs_app/_llms.py` to read `DOCS_SECTIONS` (`docs_app/docs_manifest.py`), parse frontmatter via `split_frontmatter`, AST-resolve all 79 Markdown sources (including `ui-primitives`, `overlay`, `disclosure`) and all 19 demo `app.py` attachments from page modules, strip `<!-- author:* -->` / `<!-- generated:* -->` markers, inline demo sources, and build `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and 79 `/documents/<category>/<slug>.md` routes; wire `static_routes` and `resource_exclude=["llms_preamble.md", "static/**", "dist/**"]` in `docs_app/webcompy_config.py` and verify via `tests/test_docs_llms.py`.
- [x] 2.3 Implement `scripts/check_llms_docs.py` verifying `llmstxt.org` structure, UTF-8 without BOM, absolute `https://webcompy.net/` URLs, 79-page coverage, 19 demo resolutions, public symbol existence against `scripts/_api_surface.py`, and byte budgets for `llms.txt` and `llms-small.txt`; verify `uv run python scripts/check_llms_docs.py` and unit tests in `tests/test_docs_llms.py` pass.

## 3. Site Footer, Docs Discovery UI & READMEs

- [x] 3.1 Promote the shared site `<footer>` (`Source Code`, `Discussions`, and `<a href="/llms.txt">llms.txt</a>`) into `DocsRoot` (`docs_app/layout/__init__.py`), move `.footer-strip` / `.footer-note` CSS to `docs_app/static/styles/components.css`, and remove the duplicate footer from `HomeContent` (`docs_app/templates/home.py`); verify `tests/test_docs_page.py` passes and Home retains a single `<footer>` landmark.
- [x] 3.2 Add the `For LLMs & AI Coding Agents` discovery card (preserving sequential `H1 -> H2` heading hierarchy) on `docs_app/pages/document/home.py` and `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` in `docs_app/app.py`; verify rendered SSR HTML keeps `/llms.txt` unhashed without `?v=` query parameters.
- [x] 3.3 Add `https://webcompy.net/llms.txt`, `https://webcompy.net/llms-small.txt`, and `https://webcompy.net/llms-full.txt` links to `README.md` and `README.ja.md`; verify `scripts/check-doc-spec-refs.py` passes with zero errors.

## 4. Python Library Docstrings & Package Metadata

- [x] 4.1 Add `https://webcompy.net/llms.txt` discovery references to the top-level `__init__.py` module docstrings of `webcompy`, `webcompy_server`, `webcompy_cli`, and `webcompy_testing` and one-line references to `WebComPyApp`, `define_component`, `Router`, `Signal`, `create_asgi_app`, `generate_static_site`, and `TestRenderer` docstrings; verify `uv run python scripts/check-docstrings.py` and `uv run pydoclint` pass across all four packages.
- [x] 4.2 Add `Documentation = "https://webcompy.net/documents/"` and `"LLM Docs" = "https://webcompy.net/llms.txt"` to `[project.urls]` in all four `packages/*/pyproject.toml` files, then regenerate `docs_app/documents/api_*.md` and `docs_app/docs_search_index.py`; verify `generate_api_reference.py --check` and `generate_docs_search_index.py --check` pass.

## 5. Four-Layer Freshness Governance & Rules

- [x] 5.1 Wire `python3 scripts/check_llms_docs.py` into `.github/workflows/ci.yml` (`openspec` job) and `.agents/skills/webcompy-local-ci/SKILL.md`, and extend `scripts/check-doc-spec-refs.py` to scan `docs_app/llms_preamble.md`; verify `python3 scripts/check-doc-spec-refs.py` passes.
- [x] 5.2 Update `openspec/SPEC_INDEX.md` (File -> Spec Mapping, Framework Invariants, Current Specs) and `.agents/skills/webcompy-review/SKILL.md` (Critical Framework Invariants and a mandatory Must Fix perspective enforcing `llms_preamble.md` / `llms.txt` freshness on public API, core concept, or docs changes); verify `python3 scripts/check-doc-spec-refs.py` passes.
- [x] 5.3 Update `openspec/config.yaml` (`rules.tasks`), `AGENTS.md` (staying <= 24,000 bytes), `.agents/skills/webcompy-docs-development/SKILL.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `.github/PULL_REQUEST_TEMPLATE.md` with the `llms.txt` maintenance obligations; verify `python3 scripts/check-doc-spec-refs.py` passes (including `AGENTS.md` byte cap and symlink parity).

## 6. Integration, SSG & Playwright E2E Verification

- [x] 6.1 Add Playwright E2E tests in `e2e/docs/test_llms_txt.py` (testing `prod` and `static` modes for `200 OK` without redirect, UTF-8 `Content-Type`, `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, representative mirrored `.md` pages including demo-inlined, UI component-backed, and API reference pages, `<head>` alternate link, shared footer `llms.txt` anchor, and `/documents` LLM card) and update `e2e/docs/test_home.py`, `scripts/run-e2e-tests.sh`, and `.github/workflows/ci.yml` (`docs-e2e` matrix); verify `e2e/docs/test_llms_txt.py`, `e2e/docs/test_home.py`, and `e2e/docs/test_documents.py` pass in both `prod` and `static` modes.
- [x] 6.2 Run the full local verification suite (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pydoclint ...`, `python3 scripts/check-docstrings.py`, `python3 scripts/generate_api_reference.py --check`, `uv run python scripts/generate_docs_search_index.py --check`, `uv run python scripts/check_llms_docs.py`, `python3 scripts/check-doc-spec-refs.py`, `uv run python -m pytest tests/`, and `uv run python -m webcompy generate --config docs_app.webcompy_config` inspecting `docs_app/dist/`) and confirm all checks pass.

## 7. Review Fixes

- [x] 7.1 Fix `CodeBlock` module attribution (`webcompy.ui.code_block`) and dynamic wording in `docs_app/llms_preamble.md` / `docs_app/_llms.py`, upgrade `scripts/check_llms_docs.py` to validate per-module public exports (with fenced-block-aware heading scan and dynamic demo resolution) and unit tests in `tests/test_docs_llms.py`, and fix the inaccurate `docs_app/pages/examples/*` path in `.agents/skills/webcompy-docs-development/SKILL.md`.
- [x] 7.2 Harden `_resolve_static_routes()` (reject `index.html`/`404.html`, `{`/`}` template braces, directory-prefix collisions, and `WebComPyServerConfig.mounts` overlaps), cache `StaticRoute` response bytes in `prod` mode while running sync handlers via `asyncio.to_thread` in `packages/webcompy-cli/src/webcompy_cli/_server.py`, update `StaticRoute` docstring and `docs_app/documents/server_project_configuration.md`, regenerate API reference (`api_server_cli.md`) / search index, and expand `tests/test_cli_static_routes.py`.
- [x] 7.3 Run all CI lint, type, docstring, spec/llms validation, pytest, SSG dist, and `e2e/docs/test_llms_txt.py` checks to confirm zero regressions.

## Workflow follow-up

- Sync the delta specs from `openspec/changes/feat-docs-llms-txt/specs/` into `openspec/specs/` and archive `feat-docs-llms-txt` via OpenSpec once implementation tasks and review requirements are satisfied.
- Run `npx @fission-ai/openspec@latest validate --specs` and `npx @fission-ai/openspec@latest validate --changes` after archiving to verify the final spec state.
