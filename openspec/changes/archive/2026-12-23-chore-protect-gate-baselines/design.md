# Design: Guarded Baseline and Floor Regression Checks

## Base-Revision Comparison

- `--guard` keeps reading changed paths from stdin and `PROTECTION_LABELS`, and additionally reads the pull request base commit from `BASE_SHA`.
- `tests/.trace-baseline.json` is parsed for its `uncovered` ID set; current IDs absent from the base revision are additions that require `approved-protected-test-edit`.
- `scripts/mutation_floors.json` floor values are normalized to percentages: mutmut target `detected / total`, Stryker overall total/covered percentages derived from counts, and Stryker per-file `total_percent` / `covered_percent`.
- Missing base entries or decreased percentages require the approval label; added entries or increased percentages pass.
- Capability-family correlation applies only to protected test files, so co-modifying a matching capability spec never waives baseline or floor weakening.
- When `BASE_SHA` is unset locally, the regression comparison is skipped with an informational line; CI always provides `BASE_SHA` on pull requests.
- `detect-scope` treats both guarded files as protected-test changes so the guard job runs for config-only pull requests.
