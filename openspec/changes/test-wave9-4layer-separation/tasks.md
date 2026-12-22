# Tasks: Wave 9: Physically Separate Tests into 4 Layers (acceptance / invariants / unit / e2e)

- [ ] 1. Create `tests/acceptance/api/`, `tests/acceptance/contracts/`, `tests/invariants/`, and `tests/unit/` with shared `conftest.py` fixtures.
- [ ] 2. Triage all 304 flat `tests/test_*.py` files: remove low-value config/import-only tests, move internal algorithm tests to `tests/unit/`, and move public/port tests to `tests/acceptance/` or `tests/invariants/`.
- [ ] 3. Remove obsolete PyScript references across the 30 flagged test files and align `runtime/tests/*.test.ts` as Boundary C contract tests.
- [ ] 4. Update `openspec/specs/test-execution-paths-invariants/spec.md` and `pyproject.toml` pytest paths; verify `uv run python -m pytest` and `npm -w runtime run test` pass with 0 flat `tests/test_*.py` remaining.
