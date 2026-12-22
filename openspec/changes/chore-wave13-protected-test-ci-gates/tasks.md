# Tasks: Wave 13: Enable Protected-Test Anti-Tampering & 1-to-1 Traceability CI Gates

- [ ] 1. Add a protected-test lint script (`scripts/check_protected_tests.py`) forbidding `skip`, `xfail`, `# type: ignore`, private imports, and `.assert_called*` under `tests/acceptance/` and `tests/invariants/`.
- [ ] 2. Add 1-to-1 `TEST-<DOMAIN>-<NNN>` traceability verification between `openspec/specs/*-testing/spec.md` and `tests/acceptance/` + `runtime/tests/`.
- [ ] 3. Wire both checks and PR diff detection for unapproved protected-test edits into `.github/workflows/ci.yml`.
- [ ] 4. Verify full CI green across `openspec`, `runtime-check`, `test`, `check_protected_tests.py`, and `audit_specs.py --strict --check-legacy`.
