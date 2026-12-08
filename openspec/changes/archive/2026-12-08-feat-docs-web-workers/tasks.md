# Tasks

## 1. Conceptual Guide (`/documents/advanced/web-workers`)

- [x] 1.1 Author `docs_app/documents/web_workers.md` with flat `title`/`description` frontmatter and H2 sections following the shared Advanced guide pattern (`When to use`, `Setup`, `Recipes`, `Behavior notes`, `Pitfalls`, `Next steps`), covering `WebWorker` (`entrypoint="<module>:<attr>"` and explicit `script=`), `app.workers.register(...)`, `use_worker()`, typed RPC contracts (`Procedure`, `StreamingProcedure`, `batch`, `notify`), zero-copy transferable `bytes`/`bytearray` sidecar framing (plus `memoryview` buffer encoding), `IS_WORKER` / `ENVIRONMENT` / logging rules, SSR/SSG/Prebuild/PWA behavior (`/_webcompy-worker/`, `<meta name="webcompy-workers">`, `ServerWorkerPort`), `TestRenderer` + `InProcessWorkerPort` testing, and reciprocal cross-links.
- [x] 1.2 Add thin async page wrapper `docs_app/pages/document/web_workers.py` (`WebWorkersPage`) calling `load_markdown_document("documents/web_workers.md", copyable_code_blocks=True, heading_anchors=True)` and `docs_page_template(...)`.
- [x] 1.3 Register `/documents/advanced/web-workers` in `docs_app/docs_manifest.py` under `Advanced Usage` with `group: "Rendering & Performance"` immediately after `/documents/advanced/pwa`, keeping `docs_app/app.py` completely free of worker registrations.

## 2. Interactive Showcase Demo & Example Page (`/documents/examples/web-workers`)

- [x] 2.1 Whitelist `"web_workers": []` in `APP_PACKAGES` inside `docs_app/static/_demos/standard.html`.
- [x] 2.2 Create `docs_app/static/_demos/web_workers/worker.py` with `"."` `sys.path` guard, deterministic Unary CPU computation (`compute.primes`), `StreamingProcedure` progress generator (`compute.stream_steps`), zero-copy binary transferable handler (`compute.xor_mask`), and `if IS_WORKER: run_worker(compute_worker)` guard for dual CPython/Pyodide compatibility.
- [x] 2.3 Create `docs_app/static/_demos/web_workers/app.py` declaring `WebWorker("compute", script="/_demos/web_workers/worker.py")` and `WebWorkersDemo` exercising Unary offload, Streaming + live cancellation, zero-copy `bytes` transferable transfer, and a concurrent main-thread counter button using light/dark WCAG AA theme tokens.
- [x] 2.4 Author `docs_app/documents/example_web_workers.md` (narrative, walkthrough, full `worker.py` code listing, `"Production CLI entrypoint wiring"` section showing `WebWorker("compute", entrypoint=...)`, and Next Steps) plus `docs_app/pages/document/example_web_workers.py` (`ExampleWebWorkersPage`), and append `/documents/examples/web-workers` to `Examples` in `docs_app/docs_manifest.py`.

## 3. Existing Guide Updates, Search Index & LLM Docs Sync

- [x] 3.1 Update `docs_app/documents/server_testing.md` (`TestRendererResult.worker_port` and `InProcessWorkerPort` / `WORKER_PORT_KEY` reference + worker test recipe), `docs_app/documents/server_cli_reference.md` (concise `/_webcompy-worker/` output notes without adding non-parser `--flag` strings), `docs_app/documents/server_serving_modes.md` (`/_webcompy-worker/` delivery and `PrebuildManifest.worker_scripts`), and add reciprocal links in `docs_app/documents/rpc_contracts.md` and `docs_app/documents/pwa.md`.
- [x] 3.2 Regenerate and format `docs_app/docs_search_index.py` (`uv run python scripts/generate_docs_search_index.py && uv run ruff format docs_app/docs_search_index.py`), review/update `docs_app/llms_preamble.md` if needed, and verify `uv run python scripts/generate_docs_search_index.py --check`, `python3 scripts/generate_api_reference.py --check`, and `uv run python scripts/check_llms_docs.py` pass (`81` pages, `20` demos).

## 4. Unit Tests, Docs E2E Tests & CI Matrix Registration

- [x] 4.1 Update `tests/test_docs_manifest.py` (`Rendering & Performance` ending at `web-workers`, `Examples` ending at `web-workers`, and `prev_next` boundary checks), `tests/test_docs_links.py` (reciprocal pairs covering `web_workers.md` and `example_web_workers.md`), and `tests/test_docs_llms.py` (`81` pages, `20` demos, `3 + 81` routes).
- [x] 4.2 Add unit tests in `tests/test_docs_demos.py` exercising `WebWorkersDemo` with `TestRenderer` + `InProcessWorkerPort` (Unary, Streaming + cancellation, binary payload) and verifying `docs_app` registers zero workers.
- [x] 4.3 Add `e2e/docs/test_web_workers.py` (registered in `docs-documents` for `prod` and `static` in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`) and `e2e/docs/test_examples_web_workers.py` (registered in `docs-fetch` for `static` in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`).

## 5. Verification, OpenSpec Sync & Review Readiness

- [x] 5.1 Run full static, lint, docstring, unit, browser, and docs E2E verification suites (`ruff`, `pyright`, `pydoclint`, `check-browser-imports`, `check-docstrings`, `pytest tests/`, `run-browser-tests.sh`, `run-e2e-tests.sh` for `docs-documents` and `docs-fetch`), and verify live SSR (`inspect serve`) and SSG (`generate`) rendering + light/dark contrast in Playwright Chromium.
- [x] 5.2 Sync delta specs into `openspec/specs/{docs-site-documents,demo-iframe-isolation,docs-e2e}/spec.md`, update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` so file→spec mappings, Current Specs descriptions, and Critical Framework Invariants remain current, and confirm `python3 scripts/check-doc-spec-refs.py` and `openspec validate --all` pass.
