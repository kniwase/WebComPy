# Proposal: Wave 14: Remediate Invariants Specs and Synchronize Governance Docs

- **Change ID**: `docs-wave14-invariants-governance-sync`
- **Wave / PR**: `wave-14` (PR 14-2)
- **Affected Behavior Boundaries**: `contract` (all 6 touched `*-invariants` specs and cross-repo governance docs)

## Why

A holistic audit of all 11 `*-invariants/spec.md` specs and universal governance docs against the `v0.0.20` codebase revealed:
1. `INV-ARCH-006` fabricates a non-existent `--app` CLI flag and separate server config file discovery (`_argparser.py` and `_utils.py` only support `--config` / `webcompy_config.py` with `WebComPyBuildConfig.server`).
2. `test-execution-paths-invariants` contains an internal contradiction (`INV-TESTPATH-001` says bare `pytest` discovers "only unit test files" while `INV-TESTPATH-008` says all non-browser layers are collected), and completely omits the permanent Waves 10–13 test-governance invariants (`pytest-asyncio` strict mode migrated from `REQ-ASYNCR-017`, public-only acceptance + `@pytest.mark.spec`, Hypothesis/mutation config, and `scripts/check_protected_tests.py` + CI guard gates).
3. `INV-PKGTOP-004` incorrectly claims missing Playwright errors direct users to an `inspect` extra (`_inspect.py` suggests `uv sync --group dev` / `pip install playwright`), `INV-PKGTOP-006` omits `webcompy-data` and `webcompy-data-server` boundaries, and `INV-PKGTOP-001` omits `requires-python = ">=3.12"`.
4. `INV-ASCHED-002` omits `_aio_run_browser` and `_aio_run_server` in `aio/_aio.py`, and `INV-ASCHED-003` omits `_warm_one` in `worker/_pool.py`.
5. `INV-RELEASE-006` Scope omits `docs_app/app.py` and `docs_app/layout/__init__.py`, and `INV-CSSARCH-007` omits `single_file=True` inline `<style data-webcompy-index-css>` placement.
6. `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` have drifted apart (66 vs. 88 invariant headings, missing `-invariants` refs, stale `Current Specs` descriptions), and `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `.agents/skills/*` still contain obsolete `PyScript`, missing-stdlib, `_browser/`, two-file config, and `--app` references.

## What Changes

- Refresh delta specs for `architecture-invariants`, `package-topology-invariants`, `async-scheduler-invariants`, `release-process-invariants`, `css-architecture-invariants`, and `test-execution-paths-invariants` (including new `INV-TESTPATH-010..013`).
- Synchronize `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to identical Framework Invariant headings and authoritative spec links, and update stale `Current Specs` descriptions (`demo-iframe-isolation`, `router-testing`, `project-config`, `port-abstraction`).
- Remove stale `PyScript` / `_browser/` / two-file / `--app` errors in `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `.agents/skills/{webcompy-browser-development,webcompy-server-development,webcompy-docs-development,webcompy-local-ci}/SKILL.md`.

## Known Issues Addressed

None (spec and governance documentation alignment with `v0.0.20` code only).

## Non-goals

- No production code or `docs_app/` changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty).
- Removal of `REQ-ASYNCR-017` from `async-rendering/spec.md` is deferred to PR 14-3 after `INV-TESTPATH-010` lands here.
- No OpenSpec `schema fork`.

## Verification Strategy

- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-invariants-governance-sync/specs --strict --only architecture-invariants package-topology-invariants async-scheduler-invariants release-process-invariants css-architecture-invariants test-execution-paths-invariants --check-legacy --extended` with 0 issues.
- `npx --no-install openspec validate docs-wave14-invariants-governance-sync --type change --strict` passes.
- `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `python3 scripts/check_protected_tests.py`, `uv run ruff check .`, and `uv run pyright` pass.
