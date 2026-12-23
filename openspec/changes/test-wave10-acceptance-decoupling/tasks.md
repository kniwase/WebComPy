# Tasks: Wave 10: Decouple Acceptance Tests from Private Internals and Wire 1-to-1 TEST-* Traceability

- [x] **T1a. Decouple `tests/acceptance/api/` from private internals and mock assertions** (<= 2h): Rewrite `tests/acceptance/api/` tests to use only public APIs and `webcompy-testing` FakePorts (`0` private imports, `0` private attribute accesses, `0` `.assert_called*` calls).
  - Verification: `uv run python -m pytest tests/acceptance/api/ --tb=short && uv run pyright tests/acceptance/api/`
- [x] **T1b. Decouple `tests/acceptance/contracts/` from private internals and mock assertions** (<= 2h): Rewrite `tests/acceptance/contracts/` tests to exercise only documented Boundary C port/bridge contracts using `webcompy-testing` FakePorts (`0` private imports/attrs, `0` `.assert_called*`).
  - Verification: `uv run python -m pytest tests/acceptance/contracts/ --tb=short && uv run pyright tests/acceptance/contracts/`
- [x] **T2. Replace wall-clock `sleep` calls in `tests/acceptance/` with deterministic scheduling** (<= 1.5h): Replace all `sleep(` calls in `tests/acceptance/` with `FakeAsyncSchedulerPort` or deterministic event/barrier synchronization.
  - Verification: `uv run python -m pytest tests/acceptance/ --tb=short`
- [x] **T3a. Tag Python `tests/acceptance/` tests with 1-to-1 `TEST-<DOMAIN>-<NNN>` IDs** (<= 2h): Tag every Python acceptance test using `@pytest.mark.spec("TEST-<DOMAIN>-<NNN>")` (or standardized marker) so 100% of Python `{cap}-testing` `TEST-*` IDs map 1-to-1 to protected tests.
  - Verification: `uv run python -m pytest tests/acceptance/ --tb=short`
- [x] **T3b. Tag `runtime/tests/*.test.ts` (8 Vitest files) with `TEST-TSRT-*` IDs** (<= 1h): Tag every test in `runtime/tests/*.test.ts` with its matching `TEST-TSRT-<NNN>` ID from `openspec/specs/ts-runtime-testing/spec.md` so TS runtime tests achieve 100% 1-to-1 traceability ahead of Wave 13.
  - Verification: `npm -w runtime run lint && npm -w runtime run typecheck && npm -w runtime run test`
- [ ] **T4. Verify zero skips, clean lint/typecheck, and archive** (<= 0.5h): Verify `tests/acceptance/` runs with `0 skipped` (via explicit pytest report check), `uv run pyright` and `uv run ruff check .` pass, and archive `test-wave10-acceptance-decoupling`.
  - Verification: `uv run pyright && uv run ruff check . && uv run python -c "import subprocess, sys; r = subprocess.run(['uv','run','python','-m','pytest','tests/acceptance/','--tb=short'], text=True, capture_output=True); print(r.stdout); sys.exit(1 if r.returncode or ' skipped' in r.stdout else 0)" && npx --no-install openspec validate --all --strict`
