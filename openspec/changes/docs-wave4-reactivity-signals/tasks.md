# Tasks: Wave 4 (Batch 4A): Refresh Reactivity, Signals, Effects, and Signal Transfer Specs

- [x] **T1a. Verify source & tests for `reactive`, `readonly-signal`, and `effect`** (<= 1.5h): Inspect `webcompy/signal/` and existing tests so every refreshed Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T1b. Verify source & tests for `signal-stream` and `signal-value-transfer`** (<= 1h): Inspect `webcompy/realtime/` stream conversions, `webcompy/hydration/`, and existing tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `reactive`, `readonly-signal`, and `effect` + `-testing` specs** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml`; refresh `reactive` (`REQ-REACT-*`, stripping 45 leaks), `readonly-signal` (`REQ-ROSIG-*`), and `effect` (`REQ-EFFECT-*`) alongside their 1-to-1 `-testing` specs per `openspec/config.yaml`.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `signal-stream` and `signal-value-transfer` + `-testing` specs and sync deltas** (<= 1.5h): Refresh `signal-stream` (`REQ-SIGSTR-*`) and `signal-value-transfer` (`REQ-SIGXFER-*`) alongside their `-testing` specs, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only reactive reactive-testing readonly-signal readonly-signal-testing effect effect-testing signal-stream signal-stream-testing signal-value-transfer signal-value-transfer-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave4-reactivity-signals`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only reactive reactive-testing readonly-signal readonly-signal-testing effect effect-testing signal-stream signal-stream-testing signal-value-transfer signal-value-transfer-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
