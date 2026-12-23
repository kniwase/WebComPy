# Tasks: Protect Trace Baseline and Mutation Floors

- [x] **T1. Author the `test-execution-paths-invariants` delta for `INV-TESTPATH-013`** (<= 0.5h)
  - Verification: `npx --no-install openspec validate chore-protect-gate-baselines --type change --strict`
- [x] **T2. Extend `--guard` with base-revision trace-baseline and mutation-floor regression checks plus unit tests** (<= 1.5h)
  - Verification: `uv run python -m pytest tests/unit/test_check_protected_tests.py -q && python3 scripts/check_protected_tests.py && python3 scripts/check_protected_tests.py --trace`
- [x] **T3. Trigger the guard for guarded config changes in CI and run full local verification** (<= 1h)
  - Verification: `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))" && uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run python -m pytest tests/ -q`
- [ ] **T4. Sync specs in place, archive the change, and run post-archive gates** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check_protected_tests.py --trace && python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py && python3 scripts/check-docstrings.py`
