# Design: Checks 10–13 Rollout Strategy in `scripts/audit_specs.py`

## Context & Staging Decision

CI currently executes `python3 scripts/audit_specs.py --strict --check-legacy` on every PR (`.github/workflows/ci.yml`). Promoting Checks 10–13 immediately to default-on would break every intermediate Wave 14 PR before all 204 specs are remediated. Instead:

1. **PR 14-1** adds Checks 10–13 behind `--extended` (and selectable explicitly via `--checks 10 11 12 13`), while keeping default `audit_specs.py` on Checks 1–8 (or 1–9 with `--check-legacy`).
2. **PR 14-2 through 14-8** run `--strict --only <touched-caps> --check-legacy --extended` on virtual-merged preview trees and post-archive outputs.
3. **PR 14-9** flips Checks 10–13 to default-on once the entire spec tree passes with 0 issues.

## Rule Design

- **Check 10 (`purpose_hygiene`)**: Extracts the `## Purpose` section (fenced code stripped). Flags missing/placeholder purpose (`< 25` chars or `TBD`/`TODO`/`placeholder`), vague words (`VAGUE_EN_RE`/`VAGUE_JA_RE`), `LEGACY_TERM_RE` (when legacy check enabled, excluding `ts-runtime*`), retired capability references (exact backticked/path matches so substrings like `css-architecture-invariants` do not false-positive on `css-architecture`), and (for non-`-invariants` specs) private `_symbol` tokens in inline code and source `FILE_PATH_RE` paths.
- **Check 11 (`testing_structure`)**: Scans `kind == "testing"` (`*-testing` excluding `e2e-testing`). Requires `- **Traces**:` matching the single `REQ-<DOMAIN>-<NNN>` for non-`FLOW` requirements (no multi-ID traces on 1-to-1 tests), `- **Tier**:` in `{tier-1, tier-2, tier-3}`, `- **Boundary-Classes**:` not equal to a bare boundary label (`api`, `contract`, `end-user`, `enduser`), `- **Pass-Criteria**:` >= 20 chars, and zero non-benign private `_symbol` or source `FILE_PATH_RE` leaks in `## Requirements`.
- **Check 12 (`scenario_normative`)**: Scans every Scenario block in all specs. Flags missing `**WHEN**`, missing `**THEN**`, or `THEN` section lacking any RFC 2119 keyword (`SHALL`, `MUST`, `MAY`).
- **Check 13 (`behavior_meta_and_dir_leaks`)**: Scans `kind == "behavior"` (excluding lightweight `docs-*`, `demo-*`, `e2e-testing`, `browser-*`) in `## Requirements`. Flags metadata bullets other than `- **Boundary**:` (e.g. `- **Scope**:`), repo-tree directory references (`packages/`, `runtime/`, `e2e/`, `tests/`), and private underscore directories (`_<ident>/` excluding benign prefixes `_webcompy*`, `_demos/`). Distribution wheel entry prefixes like `webcompy/app/` or `webcompy_cli/` remain allowed for `wheel-builder`.
- **Narrow Check 9 Allowlist (`LEGACY_REQ_ALLOWLIST`)**: Instead of exempting entire capabilities (`browser-dualrun`, `docs-site-documents`), exempts only `REQ-BDUALRUN-002` and `REQ-DOCSSITE-045` where unedited `v0.0.20` code literally emits/renders `"PyScript"`.

## Trade-offs

- Keeping Checks 10–13 explicit in `--extended` until PR 14-9 avoids temporarily disabling CI's `--strict` flag while still gating every Wave 14 PR on the new rules.
