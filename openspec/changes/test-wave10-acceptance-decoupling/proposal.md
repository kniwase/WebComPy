# Proposal: Wave 10: Decouple Acceptance Tests from Private Internals and Wire 1-to-1 TEST-* Traceability

- **Change ID**: `test-wave10-acceptance-decoupling`
- **Wave / PR**: `wave-10` (PR 10-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Existing tests under `tests/**/*.py` contain 2,843 private-module/symbol AST imports, 5,760 private attribute accesses, 963 mock/patch/monkeypatch references (including 29 `.assert_called*` calls), 447 `sleep(` calls, and 12 skip/xfail markers, causing brittle refactors and 0% traceability to `{cap}-testing` `TEST-*` IDs (including `TEST-TSRT-*` on `runtime/tests/*.test.ts`).

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test refactoring only).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `uv run python -m pytest tests/acceptance/ --tb=short` and confirm zero skipped tests, zero private imports/attributes, zero `.assert_called*`, and zero wall-clock `sleep` calls in `tests/acceptance/`.
- Run `npm -w runtime run test` and verify every `TEST-TSRT-*` requirement in `openspec/specs/ts-runtime-testing/spec.md` is tagged in `runtime/tests/*.test.ts`.
- Run `uv run pyright`, `uv run ruff check .`, `uv run ruff format --check .`, and `npx --no-install openspec validate --changes`.
