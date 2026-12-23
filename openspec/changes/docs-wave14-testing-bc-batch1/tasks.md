# Tasks: Wave 14-7 — Refresh `-testing` Boundary-Classes (Batch 1: 31 Specs)

- [x] **T1. Author concrete `Boundary-Classes` deltas for App/Config/Context/DI/Plugins/Ports/Async/TS Runtime `-testing` specs (15 specs)** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-testing-bc-batch1 --type change --strict`
- [x] **T2. Author concrete `Boundary-Classes` deltas for Elements/VDOM/Lists/Template/Components/Composables/CE `-testing` specs (7 specs)** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-testing-bc-batch1 --type change --strict`
- [x] **T3. Author concrete `Boundary-Classes` deltas for AsyncRendering/Setup/Suspense/ClientOnly/Teleport/Transition/Head/Styles `-testing` specs (9 specs)** (<= 1.5h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --extended` across all 31 caps (and paired behavior specs) passes at 0 issues
- [ ] **T4. Sync all 31 deltas in place to `openspec/specs/` and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only <31 caps> --check-legacy --extended && python3 scripts/check_protected_tests.py --trace && git diff --stat -- packages/ runtime/src/ docs_app/`
