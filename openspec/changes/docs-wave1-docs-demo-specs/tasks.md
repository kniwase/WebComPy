# Tasks: Wave 1 (Batch 1C): Refresh Docs & Demo Lightweight Specs and Consolidate Tiny Docs Specs

- [ ] **T1a. Verify source & tests for docs-site-documents, docs-site-home, and docs-migration-guide** (<= 1.5h): Inspect `docs_app/` and tests so every refreshed Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T1b. Verify source & tests for docs-api-reference, docs-llms-txt, docs-e2e, and demo-iframe-isolation** (<= 1.5h): Inspect `scripts/generate_api_reference.py`, `scripts/check_llms_docs.py`, `e2e/docs/`, and `docs_app/static/_demos/` against existing spec claims (including stale `/sample/*`, `fizzbuzz`, and Bootstrap `.container` references).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T2a. Remove `skip_specs: true` and refresh `docs-site-documents` (absorbing `docs-site-home` & `docs-migration-guide`)** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml` and refresh `docs-site-documents` (`REQ-DOCSSITE-*`, compressing 18 >500-char reqs and stripping 12 leaks, 5 vague words, and 1 legacy ref) per `openspec/config.yaml`.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `docs-api-reference`, `docs-llms-txt`, `docs-e2e`, and `demo-iframe-isolation` and sync deltas** (<= 2h): Refresh the remaining 4 lightweight docs/demo specs (`REQ-DOCSAPI-*`, `REQ-DOCSLLMS-*`, `REQ-DOCSE2E-*`, `REQ-DEMOISO-*`), stripping all legacy PyScript refs, vague terms, and leaks, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only docs-site-documents docs-api-reference docs-llms-txt docs-e2e demo-iframe-isolation --check-legacy`
- [ ] **T3. Retire merged capabilities & update references** (<= 1h): Verify `.openspec.yaml` has `retire_capabilities: true`, remove retired `docs-site-home` and `docs-migration-guide` from `openspec/specs/`, universal docs, skills, and indexes.
  - Verification: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py`
- [ ] **T4. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T5. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave1-docs-demo-specs`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only docs-site-documents docs-api-reference docs-llms-txt docs-e2e demo-iframe-isolation --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
