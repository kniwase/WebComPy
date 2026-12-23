# Tasks: Wave 14-1 — Extend Spec Auditor with Checks 10–13

- [x] **T1. Implement Checks 10–13, `LEGACY_REQ_ALLOWLIST`, and token cleanups in `scripts/audit_specs.py`** (<= 1.5h)
  - Verification: `uv run ruff check scripts/audit_specs.py && uv run pyright scripts/audit_specs.py`
- [x] **T2. Clean retired `overview` exemption and document Checks 10–13 rules in `openspec/config.yaml`** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --changes --strict && python3 scripts/check-doc-spec-refs.py`
- [x] **T3. Add unit tests in `tests/unit/test_audit_specs.py` covering Checks 1–13 and refresh dualrun baseline if affected** (<= 1h)
  - Verification: `uv run python -m pytest tests/unit/test_audit_specs.py tests/unit/test_browser_probes_classifier.py -q`
- [x] **T4. Verify default Checks 1–9 stay at 0, inspect `--extended` baseline counts, and check repo hygiene** (<= 0.5h)
  - Verification: `python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/audit_specs.py --check-legacy --extended && uv run ruff format --check . && uv run pyright`
- [ ] **T5. Archive `chore-wave14-audit-rules-extension` after review approval** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && git diff --stat -- packages/ runtime/src/ docs_app/`
