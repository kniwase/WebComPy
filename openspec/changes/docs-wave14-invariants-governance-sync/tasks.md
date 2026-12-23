# Tasks: Wave 14-2 — Remediate Invariants Specs and Synchronize Governance Docs

- [x] **T1. Verify code facts for all 6 invariants specs and universal governance docs** (<= 0.5h)
  - Verification: Confirm `_argparser.py`, `_utils.py`, `_inspect.py`, `packages/*/pyproject.toml`, `aio/_aio.py`, `worker/_pool.py`, `docs_app/app.py`, and `_html.py` match planned assertions.
- [x] **T2. Author delta specs for the 6 invariants capabilities** (<= 1.5h): `architecture-invariants`, `package-topology-invariants`, `async-scheduler-invariants`, `release-process-invariants`, `css-architecture-invariants`, `test-execution-paths-invariants` (`INV-TESTPATH-010..013`).
  - Verification: `npx --no-install openspec validate docs-wave14-invariants-governance-sync --type change --strict` and virtual-merge `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-invariants-governance-sync/specs --strict --only architecture-invariants package-topology-invariants async-scheduler-invariants release-process-invariants css-architecture-invariants test-execution-paths-invariants --check-legacy --extended`
- [x] **T3. Synchronize `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `.agents/skills/*` (non-index fixes), and prepare `SPEC_INDEX.md` / `webcompy-review/SKILL.md` parity** (<= 1h)
  - Verification: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check_llms_docs.py`
- [ ] **T4. Sync deltas to `openspec/specs/`, finish `SPEC_INDEX.md` / `SKILL.md` parity, and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only architecture-invariants package-topology-invariants async-scheduler-invariants release-process-invariants css-architecture-invariants test-execution-paths-invariants --check-legacy --extended && python3 scripts/check-doc-spec-refs.py && git diff --stat -- packages/ runtime/src/ docs_app/`
