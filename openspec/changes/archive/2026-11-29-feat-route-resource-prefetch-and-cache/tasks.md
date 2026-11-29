# Tasks

## 1. Prerequisite Synchronization

- [x] 1.1 After `fix-router-view-async-swap` merges to `main`, rebase `feat/route-resource-prefetch-and-cache` onto `main` so `packages/webcompy/src/webcompy/router/_router.py` and `openspec/specs/router/spec.md` reflect the latest baseline; verify clean rebase with zero conflicts.

## 2. In-Flight Resource Deduplication & Versioned Fetch URLs

- [x] 2.1 Add `_inflight` leader/follower `asyncio.Event` singleflight deduplication (protecting active fetches from follower cancellation, retrying if a leader is cancelled, and cleaning `_inflight` in `finally` without bare `create_task`) and optional `resource_version: str | None = None` (`?v=<version>` query parameter) to `BrowserResourcePort` in `packages/webcompy/src/webcompy/ports/_browser/_resource.py`, updating `BrowserResourcePort` docstring; verify unit tests in `tests/test_browser_resource_port.py` (concurrent `preload` + `load_text` single fetch, non-fatal `preload` error cleanup, cancellation safety, `?v=` URL formatting, `pydoclint` + `scripts/check-docstrings.py`) pass.

## 3. Declarative Route Resources & `RouterLink` Hover/Focus Preloading

- [x] 3.1 Add `resources: Sequence[str]` to `RouterPage` (`packages/webcompy/src/webcompy/router/_pages.py`), implement `Router.preload_route(path)` (matching parent+child chain nodes, resolving lazy components, deduplicating `resources`, and scheduling `ResourcePort.preload()` via `AsyncSchedulerPort` in browser contexts) in `packages/webcompy/src/webcompy/router/_router.py` (including Google-style docstring), and bind both `mouseenter` and `focus` on `TypedRouterLink` (`packages/webcompy/src/webcompy/router/_link.py`, including resolved dynamic `path_params` targets); verify `tests/test_router_link.py`, `tests/test_router_nested.py`, `tests/test_router.py`, and `pyright` pass.

## 4. Aggregate Resource Version Digest, Immutable Headers & `docs_app` Wiring

- [x] 4.1 Implement deterministic 8-char SHA-256 `_compute_resource_version()` in `packages/webcompy-cli/src/webcompy_cli/_build.py` (stored on `BuildArtifacts.resource_version` when `not dev_mode`), emit `<meta name="webcompy-resource-version" content="...">` in `packages/webcompy-server/src/webcompy_server/_html.py` (including `prerender=False`, omitted in `dev_mode=True`), read `meta[name="webcompy-resource-version"]` in `BrowserRenderContext._register_ports()` (`packages/webcompy/src/webcompy/app/_render_context.py`), and update `send_resource` in `packages/webcompy-cli/src/webcompy_cli/_server.py` (`public, max-age=31536000, immutable` when `?v=` is present in `mode="prod"`, keeping `public, max-age=3600` without `?v=` and `no-cache, must-revalidate` in `dev`); verify unit tests in `tests/test_build_artifacts.py` and `tests/test_cli_static_routes.py` pass.
- [x] 4.2 Add `resources` declarations to `docs_app/docs_manifest.py` (all `source`-backed entries plus `ui-primitives`, `overlay`, `disclosure`) and add `/_webcompy-resource/*` `Cache-Control: public, max-age=31536000, immutable` to `docs_app/static/_headers`; verify `tests/test_docs_page.py`, `webcompy generate --config docs_app.webcompy_config` (`docs_app/dist/_headers` & generated HTML meta tags), and `e2e/docs/test_resource_transfer.py` (testing hover/focus `.md` prefetch + single HTTP GET on click + `?v=<hash>`) pass in both `prod` and `static` modes.

## 5. Docs, API Reference & Spec Sync

- [x] 5.1 Regenerate API Reference docs (`uv run python scripts/generate_api_reference.py`) and docs search index if public signatures/docstrings (`RouterPage`, `Router`, `BrowserResourcePort`, `generate_html`) changed; review `docs_app/documents/hydration_and_transfer.md`, `docs_app/llms_preamble.md`, `openspec/SPEC_INDEX.md`, and `.agents/skills/webcompy-review/SKILL.md`; verify `python3 scripts/check-docstrings.py`, `uv run pydoclint ...`, `python3 scripts/generate_api_reference.py --check`, `python3 scripts/generate_docs_search_index.py --check`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `ruff`, `pyright`, and `scripts/run-browser-tests.sh --probes` all pass.
- [x] 5.2 Sync `openspec/changes/feat-route-resource-prefetch-and-cache/specs/` into `openspec/specs/` and archive the change via OpenSpec; verify `openspec validate --specs` and `openspec validate --changes` pass cleanly before merge.
