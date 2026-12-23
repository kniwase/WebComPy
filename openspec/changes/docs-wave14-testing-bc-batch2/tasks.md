# Tasks: Wave 14-8 — Refresh `-testing` Boundary-Classes (Batch 2: 37 Specs) and `router-testing` Purpose

- [x] **T1. Refresh `router-testing/spec.md` `## Purpose` directly and author concrete `Boundary-Classes` deltas for Server/Hydration/RPC/Realtime `-testing` specs (12 specs)** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-testing-bc-batch2 --type change --strict`
- [x] **T2. Author concrete `Boundary-Classes` deltas for State/Router/I18n/Forms/Tokens/Markdown `-testing` specs (12 specs)** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-testing-bc-batch2 --type change --strict`
- [x] **T3. Author concrete `Boundary-Classes` deltas for UI/Markdown/CLI/Packaging/Testing `-testing` specs (13 specs)** (<= 1.5h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --extended` across all 37 caps + `router-testing` passes at 0 issues (global `--extended` across all 202 specs reaches 0 total)
- [ ] **T4. Sync all 37 deltas in place to `openspec/specs/` and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only <37 caps + router-testing> --check-legacy --extended && python3 scripts/check_protected_tests.py --trace && git diff --stat -- packages/ runtime/src/ docs_app/ tests/`
