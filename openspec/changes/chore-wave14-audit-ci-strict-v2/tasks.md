# Tasks: Wave 14-9 — Promote Checks 10–13 to Default Strict Audit Gate

- [x] **T1. Make Checks 10–13 default-on in `scripts/audit_specs.py` and update CLI help/docstring** (<= 0.5h)
  - Verification: `uv run ruff check scripts/audit_specs.py && uv run pyright scripts/audit_specs.py`
- [x] **T2. Update `tests/unit/test_audit_specs.py` with default-on regression tests (without passing `extended=True`)** (<= 0.5h)
  - Verification: `uv run python -m pytest tests/unit/test_audit_specs.py -q`
- [x] **T3. Update `openspec/config.yaml` audit instruction and `AGENTS.md` local validation command; append remaining discovered-bug candidates to `.tmp/discovered-bugs.md`** (<= 0.5h)
  - Verification: `python3 scripts/check-doc-spec-refs.py && python3 scripts/audit_specs.py --strict --check-legacy`
- [ ] **T4. Run full M4 final verification across specs, tests, runtime, lint, pyright, and product-diff guards, then archive** (<= 1h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check_protected_tests.py --trace && uv run python -m pytest tests/ --tb=short && npm -w runtime run test && git diff --stat -- packages/ runtime/src/ docs_app/`
