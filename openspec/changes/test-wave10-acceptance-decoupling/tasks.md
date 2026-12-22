# Tasks: Wave 10: Decouple Acceptance Tests from Private Internals and Wire 1-to-1 TEST-* Traceability

- [ ] 1. Rewrite `tests/acceptance/api/` and `tests/acceptance/contracts/` to use only public APIs and `webcompy-testing` FakePorts (0 private imports, 0 `.assert_called*`).
- [ ] 2. Replace wall-clock `sleep` calls in `tests/acceptance/` with `FakeAsyncSchedulerPort` or deterministic event synchronization.
- [ ] 3. Tag every acceptance test with its corresponding `TEST-<DOMAIN>-<NNN>` ID so 100% of core `{cap}-testing` specs map 1-to-1 to protected tests.
- [ ] 4. Verify `uv run pyright`, `uv run ruff check .`, and `uv run python -m pytest tests/acceptance/ tests/invariants/` pass with 0 skips.
