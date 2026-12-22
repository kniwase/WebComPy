# Tasks: Wave 2 (Batch 2C): Refresh Port Abstraction, Provisioning, Resource Port, and Browser API Specs

- [x] **T1a. Verify source & tests for `port-abstraction` and `port-provisioning`** (<= 1.5h): Inspect `webcompy/ports/`, `webcompy_server/ports/`, and existing port tests so every Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T1b. Verify source & tests for `resource-port` and `browser-api`** (<= 1.5h): Inspect `webcompy/resources.py`, `webcompy/ports/_resource.py`, `webcompy/utils/_environment.py`, and existing tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `port-abstraction` + `port-abstraction-testing`** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml`, refresh `port-abstraction` (`REQ-PORT-*`, splitting/compressing 15 `>500`-char reqs and stripping 24 leaks & 17 legacy refs), and author 1-to-1 `port-abstraction-testing` (`TEST-PORT-*`).
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `port-provisioning`, `resource-port`, and `browser-api` + `-testing` specs and sync deltas** (<= 2h): Refresh `port-provisioning` (`REQ-PORTPROV-*`), `resource-port` (`REQ-RESPORT-*`), and `browser-api` (`REQ-BAPI-*`) with 1-to-1 `-testing` specs per `openspec/config.yaml`, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only port-abstraction port-abstraction-testing port-provisioning port-provisioning-testing resource-port resource-port-testing browser-api browser-api-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave2-ports-browser-api`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only port-abstraction port-abstraction-testing port-provisioning port-provisioning-testing resource-port resource-port-testing browser-api browser-api-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
