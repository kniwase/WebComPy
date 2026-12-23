# Design: Review Gate Remediation Decisions

## Traceability Baseline-Ratchet

- `scripts/check_protected_tests.py --trace` collects registered `TEST-*` IDs (`*-testing/spec.md`) and `INV-*` IDs (`*-invariants/spec.md`), scans `tests/acceptance/`, `tests/invariants/`, `tests/browser/`, `e2e/`, and `runtime/tests/`, and records the uncovered ID set in `tests/.trace-baseline.json`.
- Any uncovered ID absent from the committed baseline fails `--trace`; covering more IDs never fails and stale baseline entries are reported for tightening. `--update-trace-baseline` is the only writer.
- Module-level `pytestmark` markers are counted in the covered marker set so governance files under `tests/invariants/` register their `INV-*` coverage.

## Capability-Correlated Guard

- Co-modified specs are collected from `openspec/specs/<cap>/spec.md` and `openspec/changes/<id>/specs/<cap>/spec.md`.
- Each changed protected file resolves its AST/TypeScript marker IDs to owning `*-testing` / `*-invariants` capabilities and compares capability families (suffix `-testing` / `-invariants` stripped) with the changed spec families.
- A protected file passes only when it exists, has at least one marker, and its family set intersects the changed spec families, unless the `approved-protected-test-edit` label is applied. Deleted or untagged files require the label.

## Mutation Floor Enforcement

- `scripts/check_mutation_floors.py` parses `mutmut results --all=true` lines and Stryker `mutation.json`, computes module/file/overall scores, appends markdown tables to the workflow step summary, and exits non-zero when any recorded Wave 12 baseline floor regresses.
- `scripts/run-mutmut.sh` creates the local `src/` symlinks mutmut 3.10 needs and removes them through an `EXIT` trap so the workspace stays clean.
