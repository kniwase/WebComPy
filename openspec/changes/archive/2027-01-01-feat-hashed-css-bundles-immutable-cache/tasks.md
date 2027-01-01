## 1. OpenSpec & Core UI CSS Bundler

- [x] 1.1 Add `"_webcompy-static"` to `BENIGN_PRIVATE_TOKENS` in `scripts/audit_specs.py` and validate the OpenSpec change (`npx --no-install openspec validate --changes --strict && python3 scripts/audit_specs.py --strict --check-legacy`).
- [x] 1.2 Implement `build_ui_style_bundles()`, `load_ui_styles_manifest()`, `ui_style_file_names()`, `read_ui_style_file()`, `ui_style_asset_url()`, `get_bundled_index_css()`, `get_bundled_prose_css()`, and constants in `packages/webcompy/src/webcompy/ui/_styles/__init__.py`. Verify with `uv run ty check && uv run ruff check packages/webcompy/src/webcompy/ui/_styles`.
- [x] 1.3 Add `use_prose_style: bool = True` (with `bool` validation) to `WebComPyAppConfig`, `STATIC_ASSET_MANIFEST_KEY` to DI keys, `resolve_static_asset_url(path)` to `webcompy.resources` (re-exported via `webcompy.app` and lazy top-level `webcompy`), and browser/server context provisioning. Update `Markdown` docstring. Verify with `uv run ty check && uv run ruff check packages/webcompy`.

## 2. Static CSS Pipeline, HTML Rendering, Server, Prebuild, and PWA

- [x] 2.1 Create `packages/webcompy-cli/src/webcompy_cli/_css_assets.py` implementing topological `@import` resolution (with cycle detection), comment-aware relative `url(...)` rewriting, SHA-256[:8] hashing under `_webcompy-static/`, and static `.html` placeholder substitution. Verify with `uv run ty check && uv run ruff check packages/webcompy-cli/src/webcompy_cli/_css_assets.py`.
- [x] 2.2 Update `packages/webcompy-cli/src/webcompy_cli/_build.py` to remove `_compute_asset_hashes()` / `?v=` rewriting and populate `ui_css_manifest`, `static_css_files`, and `static_css_manifest` in `BuildArtifacts` (both prod and dev modes). Verify with `uv run ty check`.
- [x] 2.3 Update `packages/webcompy-server/src/webcompy_server/_html.py` to emit hashed UI CSS links (including `prose.<hash>.css` when `use_prose_style=True`), inline bundled UI CSS in `single_file=True`, rewrite `<link>` static CSS hrefs to `/_webcompy-static/...`, remove `?v=` query rewriting, provide `STATIC_ASSET_MANIFEST_KEY`, and emit `#wc-manifest.static_assets`. Verify with `uv run ty check`.
- [x] 2.4 Bump `PREBUILD_SCHEMA_VERSION = 3` in `packages/webcompy-server/src/webcompy_server/_prebuild.py`, replace `asset_hashes` with `ui_css_files` and `static_css_files` with O(1) presence checks, and update `packages/webcompy-cli/src/webcompy_cli/_prebuild.py` and `--emit-python`. Verify with `uv run ty check`.
- [x] 2.5 Update `packages/webcompy-cli/src/webcompy_cli/_output.py`, `_generate.py`, `_server.py`, and `packages/webcompy-server/src/webcompy_server/_asgi.py` to exclude unhashed `.css` from copying/serving, substitute static `.html` placeholders, serve only allow-listed hashed UI/static CSS with prod `immutable` / dev `no-cache, must-revalidate` headers, and return 404 on unhashed/unknown paths. Verify with `uv run ty check && uv run ruff check packages/webcompy-server packages/webcompy-cli`.
- [x] 2.6 Update `packages/webcompy-cli/src/webcompy_cli/_pwa.py` to include hashed `_webcompy-ui/*.css` and `_webcompy-static/**/*.css` in `precache="auto"` across SSG and dynamic server modes. Verify with `uv run ty check`.

## 3. Docs App, Headers, Static Templates & Documentation

- [x] 3.1 Update `docs_app/app.py` (drop raw `/_webcompy-ui/prose.css` link), `docs_app/static/_demos/standard.html` (use `__WEBCOMPY_UI_INDEX_CSS__` and `__WEBCOMPY_UI_PROSE_CSS__`), and `docs_app/static/_headers` (1-year immutable for `/_webcompy-ui/*`, `/_webcompy-static/*`, `/_webcompy-runtime/*`; drop 300s override and `stale-while-revalidate`).
- [x] 3.2 Update documentation Markdown pages (`basic_markdown_documents.md`, `styling_deep_dive.md`, `server_serving_modes.md`, `ui_primitives.md`, `basic_styling.md`, `server_asgi_integration.md`) and regenerate API reference (`uv run python scripts/generate_api_reference.py`). Verify with `python3 scripts/check_llms_docs.py && python3 scripts/check-doc-spec-refs.py`.

## 4. Tests & Verification

- [x] 4.1 Update and expand unit tests (`test_asset_cache_busting.py`, `test_framework_ui_html.py`, `test_ui_styles.py`, `test_ui_layout_primitives.py`, `test_scoped_css.py`, `test_plugin_script.py`, `test_plugin_system.py`, `test_single_file_html_private.py`, `test_prebuild_manifest.py`, `test_prebuild_app.py`, `test_prebuild_config_and_server.py`, `test_prebuilt_asgi_app.py`, `test_asgi_embed.py`, `test_pwa_sw_generation.py`, `test_docs_demos.py`, `test_docs_ui_coverage.py`).
- [x] 4.2 Add browser test for `resolve_static_asset_url()` in `tests/browser/` and update `e2e/core/test_prebuild.py`.
- [x] 4.3 Run full local CI checks, `uv run python -m pytest tests/ --tb=short`, `scripts/run-browser-tests.sh`, `scripts/run-e2e-tests.sh --parallel`, and live SSG + SSR Playwright verification (including screenshots, headers, and 404 checks on unhashed CSS).

## 5. Review, Spec Sync & Archive

- [x] 5.1 Run flat `webcompy-review` cycles with fresh research subagents until zero actionable issues remain.
- [x] 5.2 Sync delta specs into `openspec/specs/`, update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` as needed, archive the change, and run `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check-doc-spec-refs.py`.
- [x] 5.3 Run a final post-archive review check and draft the PR body strictly matching `.github/PULL_REQUEST_TEMPLATE.md`.
