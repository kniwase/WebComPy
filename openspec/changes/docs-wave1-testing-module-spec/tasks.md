# Tasks: Wave 1 (Batch 1B): Refresh Public webcompy-testing Spec and Add 1-to-1 testing-module-testing

- [x] **T1. Verify current behavior in source & tests** (<= 2h): Inspect `packages/webcompy-testing/` modules and existing tests for `testing-module` so every refreshed Requirement and edge case reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2. Remove `skip_specs: true` and refresh `testing-module` spec** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml` and refresh `testing-module/spec.md` (`REQ-TESTMOD-*`, `api`/`contract`, <=500-char prose bodies, 0 private symbols/paths, 0 vague words, folding non-normative `## Notes` into `## Purpose` or `design.md`).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T3. Author 1-to-1 `testing-module-testing` spec and sync deltas** (<= 1.5h): Create `testing-module-testing/spec.md` (`TEST-TESTMOD-*`) with strict 1-to-1 traceability, `Tier`, `Boundary-Classes`, and deterministic `Pass-Criteria`, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only testing-module testing-module-testing --check-legacy`
- [ ] **T4. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs (`testing-module-testing`), and Framework Invariants.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T5. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave1-testing-module-spec`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only testing-module testing-module-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
