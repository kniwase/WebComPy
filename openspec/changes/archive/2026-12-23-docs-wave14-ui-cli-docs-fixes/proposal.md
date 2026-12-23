# Proposal: Wave 14: Remediate UI, CLI, Docs, Demo, and Harness Specs and Retire `reactive-dropdown` (P0 + P1)

- **Change ID**: `docs-wave14-ui-cli-docs-fixes`
- **Wave / PR**: `wave-14` (PR 14-5)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Holistic verification of the UI, Markdown, CLI, Build, Docs, Demo, and Harness specifications against `v0.0.20` code found:
1. **Direct factual contradictions (P0)**:
   - `reactive-dropdown` (`REQ-RDROP-001..005`) and `reactive-dropdown-testing` (`TEST-RDROP-001..005`) describe an obsolete docs-navbar pattern (`aria-haspopup="true"`) with zero implementation or tests in the repo; `docs_app/components/navigation.py` uses first-party `webcompy.ui.Dropdown`, and `REQ-DOCSSITE-008` falsely claims `DocsNavbar` uses `use_readonly_signal`, `use_document_event`, and `use_window_event`.
   - `REQ-CLI-003` says `init` creates root `app.py` instead of `app/app.py`; `REQ-CLI-019/020` omit `prebuild`; `REQ-CLI-024` states the wrong SSG copy order for `_webcompy-resource/`; `REQ-CLI-049` claims `--standalone --single-file` succeeds even though `_build_config.py:242` raises `WebComPyException`.
   - `REQ-PREBUILD-003` omits `server_plugins: Sequence[ServerPlugin] = ()` from `create_prebuilt_asgi_app`.
   - `REQ-INSPECT-005` claims `query --property count` always yields one integer total, whereas `_inspect.py:415-434` returns `{"results": []}` on zero matches (`bug candidate`); `REQ-INSPECT-012` omits implemented `--repl-timeout` (exit codes `124`/`130`) and `--wait-for` from absorbed `inspect-pyexec`.
   - `REQ-PWA-008` implies dev mode suppresses PWA unconditionally, whereas `v0.0.20` relies on default `PWAConfig(enabled=False)` without a separate dev-mode gate.
   - `REQ-UIDISC-009` falsely claims headless components are re-exported at `webcompy.ui` top level (`ui/__init__.py` exports themed components + the `headless` submodule only).
   - `REQ-DEMOISO-012` asserts obsolete `<meta name="webcompy-workers">` (`_html.py` uses `#wc-manifest.workers.entries`), `REQ-DEMOISO-013` retains `PyWorker`, `REQ-DEMOISO-006` omits `standard.html:392`'s `worker_matplotlib` CDN exception, and `REQ-DEMOISO-003` omits `local_sqlite_analytics/__init__.py`.
   - `REQ-DOCSSITE-045` (Home "Direct Pyodide subtitle") and `REQ-BDUALRUN-002` (`browser-only-fail`) anticipate code cleanups not yet made in `v0.0.20` (`docs_app/templates/home.py` still says `"PyScript"` and `_browser_probes.py` emits `"PyScript-only-fail"`).
2. **Stale `## Purpose` headers (10 specs)** (`cli`, `demo-iframe-isolation`, `design-tokens`, `docs-api-reference`, `docs-e2e`, `loading-screen`, `markdown-conformance`, `package-kind`, `project-local-cache`, `wheel-builder`) and **missing `SHALL` in 3 scenarios** (`docs-e2e` lines 64/68, `docs-site-documents` line 15).

## What Changes

- Refresh `## Purpose` directly in `cli`, `demo-iframe-isolation`, `design-tokens`, `docs-api-reference`, `docs-e2e`, `loading-screen`, `markdown-conformance`, `package-kind`, `project-local-cache`, and `wheel-builder`.
- Retire `reactive-dropdown` and `reactive-dropdown-testing` (`retire_capabilities: true`, removing all requirements in both deltas and removing `RDROP` from `SPEC_INDEX.md` at Stage 3 sync).
- Author delta specs for `cli`, `prebuild`, `inspect-cli`, `pwa`, `ui-disclosure`, `docs-site-documents`, `docs-e2e`, `demo-iframe-isolation`, `browser-dualrun` (plus paired `-testing` deltas).

## Known Issues Addressed

- Documents verified `v0.0.20` behavior for `_inspect.py` `count` zero-match empty list, unedited `"PyScript"` strings in `docs_app/templates/home.py` and `webcompy_cli/_browser_probes.py` (under `LEGACY_REQ_ALLOWLIST`), and `PWAConfig` default-disabled dev behavior (no code edits).

## Non-goals

- No production or `docs_app/` code changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty).
- Bulk refresh of bare `Boundary-Classes` in existing `-testing` specs is handled in PR 14-7 and PR 14-8.
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-ui-cli-docs-fixes --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-ui-cli-docs-fixes/specs --strict --only <touched-surviving-caps> --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` with 0 issues.
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, and `uv run pyright` pass.
