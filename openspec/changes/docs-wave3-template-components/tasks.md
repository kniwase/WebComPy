# Tasks: Wave 3 (Batch 3B): Refresh Template Engine, Components, Composables, and Custom Elements

- [x] **T1a. Verify source & tests for `template-engine`** (<= 2h): Inspect `webcompy/template/` and template tests so every Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T1b. Verify source & tests for `components`, `composables`, and `custom-element-components`** (<= 2h): Inspect `webcompy/components/`, `webcompy/storage/`, and custom-element tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `template-engine` + `template-engine-testing`** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml`, compress 22 `>500`-char reqs and strip 31 leaks in `template-engine` (`REQ-TMPL-*`, `tier-3`), and author 1-to-1 `template-engine-testing` (`TEST-TMPL-*`).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `components` + `components-testing`** (<= 2h): Refresh `components` (`REQ-COMP-*`, compressing 9 `>500`-char reqs and stripping 19 leaks) and author 1-to-1 `components-testing` (`TEST-COMP-*`).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2c. Refresh `composables` and `custom-element-components` + `-testing` specs and sync deltas** (<= 2h): Refresh `composables` (`REQ-COMPOSABLE-*`) + `composables-testing` and `custom-element-components` (`REQ-CE-*`) + `custom-element-components-testing`, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only template-engine template-engine-testing components components-testing composables composables-testing custom-element-components custom-element-components-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave3-template-components`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only template-engine template-engine-testing components components-testing composables composables-testing custom-element-components custom-element-components-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
