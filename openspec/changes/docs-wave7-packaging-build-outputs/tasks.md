# Tasks: Wave 7 (Batch 7B): Refresh Dependency Resolver, PackageKind, Local Cache, Wheel Builder, PWA, and Single-File HTML

- [ ] **T1. Verify current behavior in source & tests** (<= 2h): Inspect source modules and existing tests for `dependency-resolver`, `package-kind`, `project-local-cache`, `wheel-builder`, `pwa`, `single-file-html-output` so every refreshed Requirement and edge case reflects verified `v0.0.20` behavior (file an Issue for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T2. Author refreshed specs & 1-to-1 `-testing` / `-invariants` specs** (<= 2h): Apply `openspec/config.yaml` rules (unique `[REQ|TEST|INV-<DOMAIN>-<NNN>]` IDs, `- **Boundary**:`, `[EndUser|API|Contract]` prefixes, <=500-char prose bodies via 5 compression rules, 0 private symbols/paths, 0 vague words, 0 legacy PyScript terms, deterministic `Pass-Criteria`).
  - Verification: `python3 scripts/audit_specs.py --only dependency-resolver package-kind project-local-cache wheel-builder pwa single-file-html-output --check-legacy`
- [ ] **T4. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 1h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/audit_specs.py --strict --checks 1`
- [ ] **T5. Archive Change & confirm zero Delta leaks** (<= 0.5h): Run `npx --no-install openspec archive docs-wave7-packaging-build-outputs` and confirm zero production code diffs and zero audit issues on touched specs.
  - Verification: `npx --no-install openspec validate --specs && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
