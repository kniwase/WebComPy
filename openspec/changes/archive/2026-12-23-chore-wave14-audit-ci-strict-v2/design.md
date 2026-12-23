# Design: Default-On Checks 10–13 Rollout (PR 14-9)

## Compatibility Decision

- `audit_all(..., extended: bool = True)` and `main()` set `enable_extended = True` unconditionally; `--extended` remains accepted as an explicit no-op compatibility flag (and `--checks 1..13` continues to filter explicit subsets).
- Check 9 (`--check-legacy`) remains opt-in via `--check-legacy` to match CI's existing `--strict --check-legacy` invocation, which after this PR enforces Checks 1–8 + 9 + 10–13 in a single command.
- All 202 current specs already pass Checks 10–13 with 0 issues, so default-on causes no suppression or exemption regressions; `LEGACY_REQ_ALLOWLIST` remains narrowly scoped to `REQ-BDUALRUN-002` and `REQ-DOCSSITE-045`.
