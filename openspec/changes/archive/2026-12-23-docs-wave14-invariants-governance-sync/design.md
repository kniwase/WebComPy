# Design: Invariants & Governance Synchronization (PR 14-2)

## Scope & Sequencing Notes

- **MODIFIED-in-place**: Because existing `*-invariants/spec.md` requirements carry permanent `[INV-*]` IDs, deltas use `## MODIFIED Requirements` (and `## ADDED Requirements` for `INV-TESTPATH-010..013`). During Stage 3 sync, modified requirements are replaced in place to preserve document order.
- **`REQ-ASYNCR-017` handoff**: `INV-TESTPATH-010` introduces the permanent `pytest-asyncio` strict-mode invariant in `test-execution-paths-invariants` first, so PR 14-3 can cleanly retire `REQ-ASYNCR-017` / `TEST-ASYNCR-017` without losing any invariant coverage.
- **Registry parity between `SPEC_INDEX.md` and `webcompy-review/SKILL.md`**: Both files list the exact same set of invariant headings. `SPEC_INDEX.md` lists primary behavior/invariant specs (`{cap}/spec.md` + `{cap}-invariants/spec.md`), and `SKILL.md` adds matching `{cap}-testing/spec.md` companions where they exist; `Scoped CSS Incremental` (retired) is consolidated under `Scoped CSS`, and `Test Execution Paths & Protected-Test Governance` is added to both.
- **Governance doc edits**: `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `.agents/skills/*` contain no dangling links, so non-index edits can be reviewed in Stage 1/2 alongside the deltas while keeping `SPEC_INDEX.md` and `SKILL.md` references to existing specs valid before and after Stage 3 sync.
