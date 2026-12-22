# Tasks: Wave 4 (Batch 4C): Refresh i18n, Forms, Theme System, and Design Tokens Specs

- [x] **T1. Verify current behavior in source & tests** (<= 1.5h): Inspect `webcompy/i18n/`, `webcompy/forms/`, `webcompy/ui/theme/`, `webcompy/ui/_styles/`, and existing tests so every refreshed Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `i18n` and `forms` + `-testing` specs** (<= 1.5h): Remove temporary `skip_specs: true` from `.openspec.yaml`; refresh `i18n` (`REQ-I18N-*`) + `i18n-testing` and `forms` (`REQ-FORMS-*`) + `forms-testing` per `openspec/config.yaml`.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `theme-system` and `design-tokens` + `-testing` specs and sync deltas** (<= 1.5h): Refresh `theme-system` (`REQ-THEME-*`, stripping 3 leaks and 5 legacy refs) + `theme-system-testing` and `design-tokens` (`REQ-TOKENS-*`) + `design-tokens-testing`, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only i18n i18n-testing forms forms-testing theme-system theme-system-testing design-tokens design-tokens-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave4-i18n-forms-theming`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only i18n i18n-testing forms forms-testing theme-system theme-system-testing design-tokens design-tokens-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
