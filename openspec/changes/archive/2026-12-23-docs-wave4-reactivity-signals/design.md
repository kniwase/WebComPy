# Design Notes: Wave 4 (Batch 4A): Refresh Reactivity, Signals, Effects, and Signal Transfer Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Strip the 45 private-symbol leaks in `reactive` (`_dispatch`, `_producer`, `_last_mutation`) and 11 in `signal-value-transfer` by expressing signal propagation, topological glitch freedom, and hydration member restoration as observable Boundary B/C contracts (extracting `reactive-invariants` only if any permanent graph invariant cannot be observed externally).
- Tag deterministic pure-Python graph/codec capabilities (`reactive`, `effect`) as `tier-3` for Hypothesis property testing and `mutmut` calibration in Waves 11–12.
