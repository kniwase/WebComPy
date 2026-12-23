# Tasks: Wave 8: Enable Full 9-Check OpenSpec Audit CI Gate

- [x] **T1. Audit full post-Wave-7 spec suite against Checks 1–9 and strict OpenSpec validation** (<= 1.5h): Run `python3 scripts/audit_specs.py --strict --check-legacy` and `npx --no-install openspec validate --all --strict` across all specs and active changes; verify Wave 1B harness exemptions (`e2e-testing`, `browser-*`) and resolve any remaining violations (Target: 0 issues across Checks 1–9 and 0 strict validation warnings).
  - Verification: `python3 scripts/audit_specs.py --strict --check-legacy && npx --no-install openspec validate --all --strict`
- [x] **T2. Enable full audit & strict validation gates in `.github/workflows/ci.yml`** (<= 1h): Update `.github/workflows/ci.yml` `openspec` job to run `npx --no-install openspec validate --specs --strict`, `npx --no-install openspec validate --changes --strict`, and `python3 scripts/audit_specs.py --strict --check-legacy` (replacing `--checks 1`).
  - Verification: `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"`
- [x] **T3. Verify `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` parity** (<= 0.5h): Confirm File → Spec Mapping, Current Specs, Framework Invariants, and Domain ID Prefix Registry match the complete post-Wave-7 capability set.
  - Verification: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py`
- [x] **T4. Archive Change & confirm zero production diffs** (<= 0.5h): Archive `chore-wave8-spec-audit-ci-gate` via `openspec-archive-change` (or `npx --no-install openspec archive chore-wave8-spec-audit-ci-gate`) and confirm all CI-equivalent checks pass with zero diffs under `packages/` and `runtime/src/`.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && git diff --stat -- packages/ runtime/src/`
