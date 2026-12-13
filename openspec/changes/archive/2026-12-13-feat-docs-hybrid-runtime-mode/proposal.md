# Proposal: Documentation, Live Showcase, LLM Context Suite, and Production `docs_app` Switch to Hybrid Runtime Mode

## Why

Changes 1 through 6 complete the engineering implementation of WebComPy's opt-in **MicroPython Main-Thread + Pyodide App Worker Hybrid Runtime** (`WebComPyBuildConfig.runtime_mode = "micropython-worker"`): live-client environment separation (`is_live_client()`), multi-channel `WorkerServer` DI and P2P `MessageChannel` worker brokering (`inject_worker_peer`), the UI IR / JSONL v1 protocol (`RemoteDOMPort`, `WorkerAppRenderContext`), the MicroPython `v1.28+` main-thread renderer (`webcompy._mpy_renderer`) with Phase 1 `wc-manifest` instant UI and lossless Event Replay, CLI / SSR / SSG / Prebuild / Dual-Run integration, and full browser peripheral port & UI lifecycle parity (`StoragePort`, `RemoteCookiePort`, `RemoteMediaQueryPort`, `RemoteHostPort`, `RemoteScrollManager`, `RemoteTransitionPort`, `Teleport`, `RemoteCustomElementPort`, `DomNodeRef.get_bounding_client_rect()`, and Track 2 zero-copy `File` / `download` hooks).

While the framework default (`WebComPyBuildConfig.runtime_mode`) intentionally remains `"pyodide"` for 100% backward compatibility with existing user apps and direct main-thread JS/DOM interop, switching the official WebComPy documentation site (`docs_app`) itself to `runtime_mode="micropython-worker"` makes the docs site both the flagship production showcase and continuous real-world dogfooding ground. Before shipping this capability to users and AI coding agents, `docs_app`, the generated API Reference, `llmstxt.org` bundles (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`), repository READMEs, universal governance indexes (`openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`), and the `docs_app` Playwright E2E suite must be brought into complete parity:

1. **Production `docs_app` Switch & Hybrid-Ready Demo Runner**: Switching `docs_app/webcompy_config.py` to `runtime_mode="micropython-worker"` delivers sub-300 ms Phase 1 MicroPython startup on the official docs site while keeping `WebComPyBuildConfig`'s framework default at `"pyodide"`. Because `docs_app/static/_demos/standard.html` currently assumes the parent document has `script[type="py"][config]`, upgrading `standard.html` to read `wc-manifest` (`app_worker.config`)—and adding a live `/documents/examples/hybrid-runtime` showcase—keeps all 22 embedded demos working seamlessly under the MicroPython-hosted `docs_app` shell (as well as under `--runtime-mode pyodide` overrides).
2. **Missing Conceptual & Architectural Guide**: Developers need a clear guide under `Advanced Usage` (`Rendering & Performance`) explaining when to keep the default `"pyodide"` main-thread mode vs opting into `runtime_mode="micropython-worker"`, how Phase 1 MicroPython (`<script type="mpy">`, `wc-manifest` declarative `data-wc-*` attributes, Event Replay) hands off to Phase 2 Pyodide App Worker hydration, how strict-CSP (`window.__wcp_js_gate`) and `COOP`/`COEP`-free static hosting work, and which coding idioms (`is_live_client()`, `await ref.get_bounding_client_rect()`, `StoragePort`, `inject_worker_peer`) apply.
3. **Existing Guides, Generated API Reference, `llms.txt`, and Governance Indexes Need Synchronization**: `server_cli_reference.md` (enforced by `tests/test_docs_cli_reference.py`), `server_project_configuration.md`, `server_serving_modes.md`, `server_testing.md`, `web_workers.md`, `loading_screen.md`, `basic_elements_events.md`, `basic_storage.md`, `dependency_injection_deep_dive.md`, `api_*.md` (`scripts/generate_api_reference.py`), `docs_app/llms_preamble.md` (`scripts/check_llms_docs.py`), `README.md` / `README.ja.md`, and `openspec/SPEC_INDEX.md` (`scripts/check-doc-spec-refs.py`) must all reflect the new public APIs and CLI flags with zero drift.

## What Changes

- **Switch Official `docs_app` Production Config to `runtime_mode="micropython-worker"`**:
  - Set `runtime_mode="micropython-worker"` in `docs_app/webcompy_config.py` while keeping `WebComPyBuildConfig.runtime_mode`'s framework default at `"pyodide"`.
  - Add `/_webcompy-worker/*` immutable cache headers to `docs_app/static/_headers` so static deployments cache content-hashed `_wc_app_worker-*.py` and generated worker entrypoints alongside `/_webcompy-assets/*` (MicroPython + Pyodide) and `/_webcompy-app-package/*` (`webcompy_mpy-*.zip` + app archive).
- **Add `/documents/advanced/hybrid-runtime` Conceptual & Architectural Guide**:
  - Create `docs_app/documents/hybrid_runtime.md` and `docs_app/pages/document/hybrid_runtime.py`, registered in `docs_app/docs_manifest.py` under `Advanced Usage` (`group: "Rendering & Performance"`) immediately after `/documents/advanced/web-workers`.
  - Document the `"pyodide"` (default) vs `"micropython-worker"` (opt-in) decision matrix, `WebComPyBuildConfig(runtime_mode="micropython-worker")` and `--runtime-mode`, Two-Phase Boot (`wc-manifest` `data-wc-state` / `data-wc-bind-*` / `data-wc-local` / `data-wc-replay`), UI IR / JSONL v1 security gatekeeper & strict-CSP `window.__wcp_js_gate`, `is_live_client()`, `StoragePort`, `await ref.get_bounding_client_rect()`, P2P `inject_worker_peer()`, `COOP`/`COEP`-free static deployment, and testing patterns.
- **Add `/documents/examples/hybrid-runtime` Live Interactive Showcase & Upgrade `standard.html`**:
  - Create `docs_app/documents/example_hybrid_runtime.md`, `docs_app/pages/document/example_hybrid_runtime.py`, and `docs_app/static/_demos/hybrid_runtime/{app.py,worker.py}`, registered in `Examples` immediately after `/documents/examples/worker-matplotlib` (bringing `docs_app` to 84 manifest pages and 22 demo-backed pages).
  - Upgrade `docs_app/static/_demos/standard.html` to: (a) read Pyodide package/interpreter metadata from `parentDoc.getElementById("wc-manifest")` (`app_worker.config`) whenever `script[type="py"][config]` is absent (so all 22 demo iframes work seamlessly under the MicroPython-hosted `docs_app` shell and remain compatible under `--runtime-mode pyodide`); and (b) boot `app=hybrid_runtime` using `<script type="mpy">` + `webcompy._mpy_renderer` on the iframe main thread paired with a real Pyodide App Worker and P2P Compute Worker served from local `/_webcompy-assets/` MicroPython & Pyodide bundles (zero CDN dependency in `standalone=True` builds).
- **Update Existing Documentation Guides & Regenerate API Reference**:
  - Update `server_cli_reference.md` (`--runtime-mode` on `start`, `generate`, `prebuild`, `inspect serve`), `server_project_configuration.md` (`WebComPyBuildConfig.runtime_mode`), `server_serving_modes.md` (hybrid artifact & preload matrix, `PrebuildManifest` fields), `server_testing.md` (`FakeStoragePort`, `InProcessWorkerPort` `parent_scope`/`shared=True`, `InMemoryRemoteTransport`, `--runtime-mode micropython-worker` E2E), `web_workers.md` (`WorkerServer.di_scope`, per-call `DIScope`, `inject_worker_peer`), `loading_screen.md`, `hydration_and_transfer.md`, `basic_elements_events.md`, `basic_storage.md`, `dependency_injection_deep_dive.md`, and `migration_compatibility_notes.md` with reciprocal cross-links.
  - Ensure all new public symbols from Changes 1–6 map cleanly in `scripts/generate_api_reference.py` and regenerate `docs_app/documents/api_*.md`.
- **Synchronize LLM Documentation (`llms_preamble.md`), READMEs, and Universal Governance Docs**:
  - Update `docs_app/llms_preamble.md` (heading-free outside fenced code blocks, verified symbol exports, within `50,000`-byte `llms.txt` and `300,000`-byte `llms-small.txt` caps), `README.md`, and `README.ja.md`.
  - Consolidate final spec mappings and framework invariants across `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `AGENTS.md` (`<= 24,000` UTF-8 bytes) without transcribing spec prose.
- **Run Full `e2e/docs/` Suite in Production `micropython-worker` Mode + Add `docs-pyodide` Rollback Smoke**:
  - Update `tests/test_docs_{manifest,links,llms,cli_reference,demos,api_reference}.py`.
  - Run all existing `e2e/docs/` groups (`docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`) against `docs_app`'s production `runtime_mode="micropython-worker"` config, adding `e2e/docs/test_hybrid_runtime.py` + `e2e/docs/test_docs_app_hybrid_mode.py` (`docs-documents`) and `e2e/docs/test_examples_hybrid_runtime.py` (`docs-fetch`).
  - Add a lightweight `docs-pyodide` CI matrix group (`WEBCOMPY_DOCS_RUNTIME_MODE=pyodide` on `static`) verifying that overriding `docs_app` back to `--runtime-mode pyodide` continues to work cleanly with zero regressions.

## Capabilities

### New Capabilities

_(None — extends existing documentation, E2E, API reference, LLM bundle, and spec-governance capabilities.)_

### Modified Capabilities

- `docs-site-documents`: Switch `docs_app/webcompy_config.py` to `runtime_mode="micropython-worker"`, register `/documents/advanced/hybrid-runtime` and `/documents/examples/hybrid-runtime` (84 manifest pages, 22 demos), update `Web Workers` and `Server & Tooling` guides, and add `/_webcompy-worker/*` static cache headers in `docs_app/static/_headers`.
- `docs-llms-txt`: Update `docs_app/llms_preamble.md` and mirrored `.md` / bundle endpoints for hybrid runtime concepts and new public APIs within size budgets.
- `docs-api-reference`: Map and regenerate API Reference skeletons across all public symbols added in Changes 1–6 (`is_live_client`, `inject_worker_peer`, `PeerChannelRequest`, `StoragePort`, `STORAGE_PORT_KEY`, `ServerStoragePort`, `BoundingClientRect`, `DomNodeRef.get_bounding_client_rect`, `WebComPyBuildConfig.runtime_mode`, `PrebuildManifest`, `FakeStoragePort`).
- `docs-e2e`: Run all primary `docs-*` Playwright E2E groups against `docs_app` in production `micropython-worker` mode (covering `/documents/advanced/hybrid-runtime`, `/documents/examples/hybrid-runtime`, and full-site hybrid assertions), plus a `docs-pyodide` smoke group validating `--runtime-mode pyodide` override parity.
- `doc-spec-references`: Update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `AGENTS.md` (`<= 24,000` bytes) with all Track 1 specs and review guardrails.

## Known Issues Addressed

- **Demo iframe incompatibility when parent site uses `micropython-worker` mode**: Updating `docs_app/static/_demos/standard.html` to read `wc-manifest` `app_worker.config` removes the assumption that the parent document always carries `script[type="py"][config]`, enabling `docs_app` to run in `micropython-worker` mode in production while serving all 22 demo iframes cleanly.
- **LLM hallucination risk around Worker vs Main-Thread environment guards and synchronous DOM access**: Explicitly documenting `is_live_client()`, `await ref.get_bounding_client_rect()`, `StoragePort`, and `inject_worker_peer()` in `docs_app/llms_preamble.md` prevents AI coding agents from writing `ENVIRONMENT == "pyscript"` guards or direct `js.document` imports in hybrid-compatible apps.

## Non-goals

- Changing the framework default `WebComPyBuildConfig.runtime_mode` away from `"pyodide"` (the framework default remains `"pyodide"` for backward compatibility; only `docs_app/webcompy_config.py` opts into `"micropython-worker"`).
- Documenting Track 2 (`FilePort`, `DownloadPort`, `IndexedDB`) or Track 3 (`webcompy-data`) public APIs before their dedicated OpenSpec tracks are implemented.

## Impact

- **Dependency**: Requires Changes 1–6 (specifically Change 6's peripheral ports: `StoragePort`, `RemoteCookiePort`, `RemoteMediaQueryPort`, `RemoteHostPort` clipboard, and `RemoteScrollManager`, which `docs_app` uses in production).
- **`docs_app/`**:
  - `webcompy_config.py` (`runtime_mode="micropython-worker"` + standalone showcase static routes), `docs_manifest.py`, `llms_preamble.md`, `static/_headers`, `static/_demos/standard.html`
  - New pages & demo: `documents/hybrid_runtime.md`, `pages/document/hybrid_runtime.py`, `documents/example_hybrid_runtime.md`, `pages/document/example_hybrid_runtime.py`, `static/_demos/hybrid_runtime/{app.py,worker.py}`
  - Updated guides & regenerated `documents/api_*.md`
- **`scripts/`, `tests/`, `e2e/docs/`, `.github/workflows/ci.yml`**:
  - `scripts/generate_api_reference.py`, `scripts/run-e2e-tests.sh`, `.github/workflows/ci.yml` (primary `docs-*` groups on `micropython-worker` + `docs-pyodide` rollback smoke group)
  - `tests/test_docs_*.py`, `e2e/docs/conftest.py`, `e2e/docs/test_hybrid_runtime.py`, `e2e/docs/test_examples_hybrid_runtime.py`, `e2e/docs/test_docs_app_hybrid_mode.py`
- **Repository Root & Governance**:
  - `README.md`, `README.ja.md`, `AGENTS.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`
