# Proposal: Wave 14: Extend Spec Auditor with Checks 10–13 and Clean Config Rules

- **Change ID**: `chore-wave14-audit-rules-extension`
- **Wave / PR**: `wave-14` (PR 14-1)
- **Affected Behavior Boundaries**: `contract (CI & OpenSpec governance)`

## Why

A holistic review of all 204 main specifications uncovered systematic blind spots in `scripts/audit_specs.py`:
1. `## Purpose` sections are skipped by Checks 5, 6, and 9, leaving stale `PyScript` terminology, retired capability links, private symbols, source file paths, and vague words undetected.
2. `-testing` specs are not validated for required `Traces` / `Tier` / `Boundary-Classes` / `Pass-Criteria` structure, allowing 899 of 1,079 requirements across 73 specs to put single boundary labels (`api`, `contract`, `end-user`) into `Boundary-Classes` instead of concrete equivalence/boundary classes.
3. Scenarios missing `**WHEN**`, `**THEN**`, or RFC 2119 normative keywords (`SHALL`/`MUST`/`MAY`) in `THEN` blocks pass unflagged.
4. Behavior specs can leak non-`Boundary` metadata bullets (e.g., `- **Scope**:`), private `_dir/` names, or repo test paths (e.g., `tests/`) without triggering Check 5.
5. Additionally, `openspec/config.yaml` and `scripts/audit_specs.py` still reference the already-retired `overview` capability, while `REQ-BDUALRUN-002` and `REQ-DOCSSITE-045` need a narrow requirement-level allowlist so specs can truthfully document unedited `v0.0.20` code strings containing `PyScript` without weakening capability-wide Check 9.

## What Changes

- Extend `scripts/audit_specs.py` with Checks 10–13 (`purpose_hygiene`, `testing_structure`, `scenario_normative`, `behavior_meta_and_dir_leaks`), gated behind `--extended` (or explicit `--checks 10..13`) during Wave 14 remediation before default promotion at Wave 14 completion.
- Add `LEGACY_REQ_ALLOWLIST = {"REQ-BDUALRUN-002", "REQ-DOCSSITE-045"}` for Check 9 and allow cross-package VFS staging tokens (`_wc_app`, `_wc_fw`, `_wc_worker_deps`, `_wc_executor`) in `BENIGN_PRIVATE_TOKENS`; remove the retired `overview` exemption.
- Clean `openspec/config.yaml` (remove retired `overview` exemption and document the Checks 10–13 invariants).
- Add unit tests in `tests/unit/test_audit_specs.py` covering Checks 1–13 (and update `tests/.dualrun/` baseline if needed).

## Known Issues Addressed

- Spec-to-code divergence in `docs_app/templates/home.py` and `webcompy_cli/_browser_probes.py` (`PyScript` strings remain in `v0.0.20` code; handled via narrow `LEGACY_REQ_ALLOWLIST` without modifying product or docs code).

## Non-goals

- No production code changes under `packages/`, `runtime/src/`, or `docs_app/`.
- Do not enable Checks 10–13 by default yet in CI (existing specs must be remediated first in PR 14-2 through 14-8; default promotion is PR 14-9).
- No OpenSpec `schema fork`.

## Verification Strategy

- `uv run python -m pytest tests/unit/test_audit_specs.py` passes all synthetic positive/negative cases for Checks 1–13.
- `python3 scripts/audit_specs.py --strict --check-legacy` (default Checks 1–9) stays at 0 issues on the current tree.
- `python3 scripts/audit_specs.py --check-legacy --extended` runs cleanly (non-strict) and accurately reports the Wave 14 baseline findings across the 204 specs.
- `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `tests/unit/test_browser_probes_classifier.py`, and `npx --no-install openspec validate --all --strict` all pass.
