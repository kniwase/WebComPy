# Design Notes: Wave 7 (Batch 7A): Refresh CLI, Inspect, Prebuild, Lockfile, and Loading Screen Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `inspect-pyexec` into `inspect-cli` (`REQ-INSPECT-*`) and retire `inspect-pyexec`.
- Preserve the `PyExec Harness Confinement` invariant (`openspec/SPEC_INDEX.md:54`, `.agents/skills/webcompy-review/SKILL.md:139`) and the `AGENTS.md:93` pointer by repointing them from `inspect-pyexec/spec.md` to `inspect-cli/spec.md` rather than removing the invariant when retiring `inspect-pyexec`.
- Refresh `loading-screen` as an active Direct Pyodide + `#wc-pre-paint` spec (Sunset bucket abolished in `v0.0.20`).
