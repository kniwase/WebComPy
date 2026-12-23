# Tasks: Review Gate Remediation

- [x] **T1. Author `test-execution-paths-invariants` deltas for `INV-TESTPATH-011`, `INV-TESTPATH-012`, and `INV-TESTPATH-013`** (<= 0.5h)
  - Verification: `npx --no-install openspec validate chore-review-gate-remediation --type change --strict`
- [x] **T2. Extend `scripts/check_protected_tests.py` with module-marker coverage, `INV-*` traceability, baseline ratchet, capability-correlated `--guard`, and stricter acceptance AST rules** (<= 1.5h)
  - Verification: `uv run python -m pytest tests/unit/test_check_protected_tests.py -q && python3 scripts/check_protected_tests.py && python3 scripts/check_protected_tests.py --trace`
- [x] **T3. Re-tag `runtime/tests/loading.test.ts`, add `TEST-TSRT-001/002` public-API acceptance tests, tag `TEST-TSRT-009` E2E test, and refresh trace/dualrun baselines** (<= 1.5h)
  - Verification: `uv run python -m pytest tests/acceptance/ tests/invariants/ tests/unit/test_browser_probes_classifier.py -q && npm -w runtime run lint && npm -w runtime run typecheck && npm -w runtime run test`
- [x] **T4. Add mutation floor gate and `run-mutmut.sh`, update workflows, `pyproject.toml`, `.gitignore`, remove root `src/` symlinks, and clean safe PyScript wording** (<= 1.5h)
  - Verification: `uv run python -m pytest tests/unit/test_mutation_floors.py -q && python3 -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml')); yaml.safe_load(open('.github/workflows/mutation-nightly.yml'))" && ! test -e src && uv run pyright && uv run ruff check . && uv run ruff format --check .`
- [x] **T5. Sync specs in place, archive the change, and run full post-archive gates** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check_protected_tests.py --trace && python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py && python3 scripts/check-docstrings.py && git diff --stat -- packages/ runtime/src/ docs_app/`
