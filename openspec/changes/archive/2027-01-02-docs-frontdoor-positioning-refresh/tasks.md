# Tasks: `docs-frontdoor-positioning-refresh`

## 1. OpenSpec Change
- [x] 1.1 Validate `docs-frontdoor-positioning-refresh` artifacts strictly — verify: `npx --no-install openspec validate docs-frontdoor-positioning-refresh --strict`

## 2. Front-Door Documentation Refresh
- [x] 2.1 Rewrite `README.md` and `README.ja.md` with 1:1 EN/JA structure, Pyodide positioning, qualitative UI features, live demo links, `generate --single-file` CLI steps, `llms*.txt` links, dual sample code, and a one-line link to Installation's standalone no-CLI PyScript section — verify: manual parity review + `python3 scripts/check-doc-spec-refs.py`
- [x] 2.2 Append `## Standalone HTML with PyScript (no CLI)` to `docs_app/documents/installation.md` and update `e2e/docs/test_installation.py` — verify: `scripts/run-e2e-tests.sh --file e2e/docs/test_installation.py --serving-mode=prod`
- [x] 2.3 Update `packages/webcompy/README.md`, `packages/webcompy-cli/README.md`, audit `packages/webcompy-server/README.md` and `packages/webcompy-testing/README.md`, and update `templates/cloudflare-d1-edge/README.md` line 8 — verify: `python3 scripts/check_llms_docs.py`
- [x] 2.4 Update `docs_app/documents/what_is_webcompy.md`, `docs_app/documents/why_webcompy.md`, `docs_app/templates/home.py`, `docs_app/documents/quickstart.md`, `docs_app/llms_preamble.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `openspec/config.yaml` — verify: `python3 scripts/check_llms_docs.py` and `python3 scripts/generate_docs_search_index.py --check`

## 3. Active Terminology Cleanup
- [x] 3.1 Replace `"Direct Pyodide"` / `"direct Pyodide"` with idiomatic `Pyodide` phrasing across remaining active `openspec/specs/` files (excluding `docs-site-documents/spec.md` until sync), `openspec/SPEC_INDEX.md`, `tests/`, `e2e/`, `pyproject.toml` pytest markers, and the four `packages/` docstrings (never touching `openspec/changes/archive/**` or `CHANGELOG.md`) — verify: `rg -i "direct pyodide" --glob '!openspec/changes/archive/**' --glob '!CHANGELOG.md'`

## 4. Verification & Review
- [x] 4.1 Run static checks, unit/invariant tests, and OpenSpec audits — verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py && python3 scripts/generate_api_reference.py --check && python3 scripts/generate_docs_search_index.py --check && python3 scripts/check_protected_tests.py && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/invariants/test_docs_links.py tests/invariants/test_docs_llms.py tests/invariants/test_docs_manifest.py tests/unit/test_audit_specs.py && npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy`
- [x] 4.2 Run SSG build, affected E2E tests in both `prod` and `static` modes, and live light/dark browser verification on Home, `what-is-webcompy`, `why-webcompy`, and `installation` — verify: `uv run python -m webcompy generate --config docs_app.webcompy_config` + `scripts/run-e2e-tests.sh --file ...`
- [x] 4.3 Run flat local review rounds (including EN/JA naturalness and 1:1 parity) until 0 Must Fix and 0 Should Improve remain — verify: review subagent output

## 5. Sync & Archive
- [x] 5.1 Sync `specs/docs-site-documents/spec.md` into `openspec/specs/docs-site-documents/spec.md`, archive the change, verify 0 active `"Direct Pyodide"` hits, run post-archive checks + final flat review, and write `.tmp/report-docs-frontdoor-positioning-refresh.md` and `.tmp/pr-body-docs-frontdoor-positioning-refresh.md` — verify: `openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy`
