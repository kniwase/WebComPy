# Tasks: Wave 4 (Batch 4B): Refresh Router, Router Hooks, and Scroll Restoration & Align router-testing

- [x] **T1a. Verify source & tests for `router`** (<= 1.5h): Inspect `webcompy/router/` matching, `SubRouter`, lazy compilation, and existing router tests so every Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T1b. Verify source & tests for `router-hooks` and `scroll-restoration`** (<= 1h): Inspect hook registration, request cloning, `_scroll.py`, and existing tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `router` (`REQ-ROUTER-*`)** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml` and refresh `router` (`REQ-ROUTER-*`, `tier-3`, compressing 17 `>500`-char reqs and stripping 46 leaks, 4 vague words, and 1 legacy ref).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Align & expand `router-testing` (`TEST-ROUTER-*`)** (<= 2h): Migrate the 2 `router-hooks` blocks out of `router-testing`, convert the combined E2E flow to `[TEST-ROUTER-FLOW-001]`, expand `TEST-ROUTER-*` to 1-to-1 parity with `router`, normalize `Tier` labels to `tier-1`/`tier-2`/`tier-3`, and strip 4 vague words and private symbols.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2c. Refresh `router-hooks` + `router-hooks-testing` and `scroll-restoration` + `scroll-restoration-testing` and sync deltas** (<= 2h): Author `router-hooks` (`REQ-RHOOKS-*`) + `router-hooks-testing` (`TEST-RHOOKS-*`, including migrated hook verification cases) and `scroll-restoration` (`REQ-SCROLL-*`) + `scroll-restoration-testing` (`TEST-SCROLL-*`), then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only router router-testing router-hooks router-hooks-testing scroll-restoration scroll-restoration-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs (`router-hooks-testing`, `scroll-restoration-testing`), Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave4-router-navigation`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only router router-testing router-hooks router-hooks-testing scroll-restoration scroll-restoration-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
