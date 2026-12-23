# Proposal: Wave 14: Promote Checks 10–13 to Default Strict Audit Gate (Final M4)

- **Change ID**: `chore-wave14-audit-ci-strict-v2`
- **Wave / PR**: `wave-14` (PR 14-9)
- **Affected Behavior Boundaries**: `contract (CI & OpenSpec governance)`

## Why

Wave 14 PRs 14-2 through 14-8 remediated every finding detected by Checks 10–13 (`purpose_hygiene`, `testing_structure`, `scenario_normative`, `behavior_meta_and_dir_leaks`) across all 202 specs. Checks 10–13 are currently gated behind `--extended`, so CI's `python3 scripts/audit_specs.py --strict --check-legacy` does not yet block future regressions in `## Purpose` hygiene, testing metadata (`Traces`/`Tier`/non-bare `Boundary-Classes`/`Pass-Criteria`), Scenario RFC 2119 normative keywords, or behavior meta/directory leaks.

## What Changes

- Make Checks 10–13 default-enabled in `scripts/audit_specs.py` (`audit_all(..., extended: bool = True)` and `main()` default-on while keeping `--extended` as a backward-compatible flag), so `python3 scripts/audit_specs.py --strict --check-legacy` enforces all Checks 1–13 automatically in CI.
- Add unit test(s) in `tests/unit/test_audit_specs.py` proving default invocation (`extended` omitted) catches Check 10–13 violations.
- Update `openspec/config.yaml` audit-specs lifecycle instruction and `AGENTS.md` local validation command to reflect the full Checks 1–13 suite.
- Append remaining product bug-candidate entries to `.tmp/discovered-bugs.md` (gitignored) and finalize M4 verification.

## Known Issues Addressed

- Documents verified `v0.0.20` discrepancies discovered during Wave 14 review without editing product code (`.tmp/discovered-bugs.md`).

## Non-goals

- No production code, `runtime/src/`, or `docs_app/` changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty vs `37574197` and vs Wave 0 base `c61f99e8`).
- No OpenSpec `schema fork`.

## Verification Strategy

- `python3 scripts/audit_specs.py --strict --check-legacy` (no `--extended` flag) exits 0 with all 13 checks reported and 0 issues across 202 specs.
- `uv run python -m pytest tests/unit/test_audit_specs.py -q` passes including default-on regression tests.
- Full local CI: `npx --no-install openspec validate --all --strict`, `openspec list --json` (0 active), `python3 scripts/audit_specs.py --strict --check-legacy`, `scripts/check_protected_tests.py` + `--trace`, `scripts/check-doc-spec-refs.py`, `scripts/check_llms_docs.py`, `scripts/check-docstrings.py`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run python -m pytest tests/ --tb=short`, `npm -w runtime run lint && typecheck && test`, and zero diffs under `packages/`, `runtime/src/`, `docs_app/`.
