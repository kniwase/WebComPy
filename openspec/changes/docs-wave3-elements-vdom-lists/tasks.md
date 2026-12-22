# Tasks: Wave 3 (Batch 3A): Refresh Elements, Virtual DOM, and List Reconciliation & Consolidate Fragmented DOM Specs

- [ ] **T1a. Verify source & tests for `elements`, `element-preserve-children`, and `nested-dynamic-element`** (<= 2h): Inspect `webcompy/elements/` and existing tests so every refreshed Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T1b. Verify source & tests for `virtual-dom`, `list-reconciliation`, and `dict-repeat-overload`** (<= 1.5h): Inspect `webcompy_server/ports/`, `webcompy/elements/types/_repeat.py`, and existing tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T2a. Remove `skip_specs: true` and refresh `elements` Requirements 1–25 (incl. absorbed `element-preserve-children` & `nested-dynamic-element`)** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml` and rewrite the first half of `elements` (`REQ-ELEM-*`, eliminating private `_render`/`_refresh`/`_hydrate_node` references and >500-char bodies).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Complete `elements` Requirements 26+ and author `elements-testing`** (<= 2h): Complete `elements` (`REQ-ELEM-*`) and author 1-to-1 `elements-testing` (`TEST-ELEM-*`) with deterministic `Pass-Criteria`.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2c. Refresh `virtual-dom` and `list-reconciliation` (absorbing `dict-repeat-overload`) + `-testing` specs and sync deltas** (<= 2h): Refresh `virtual-dom` (`REQ-VDOM-*`) + `virtual-dom-testing`, and `list-reconciliation` (`REQ-LIST-*`, `tier-3`) + `list-reconciliation-testing`, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only elements elements-testing virtual-dom virtual-dom-testing list-reconciliation list-reconciliation-testing --check-legacy`
- [ ] **T3. Retire merged capabilities & update references** (<= 0.5h): Verify `.openspec.yaml` has `retire_capabilities: true`, remove `openspec/specs/element-preserve-children/`, `openspec/specs/nested-dynamic-element/`, and `openspec/specs/dict-repeat-overload/`, and update references in `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `.agents/skills/webcompy-browser-development/SKILL.md:35`.
  - Verification: `python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and verify domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T5. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave3-elements-vdom-lists`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only elements elements-testing virtual-dom virtual-dom-testing list-reconciliation list-reconciliation-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
