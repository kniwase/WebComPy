# Tasks: Wave 14-3 — Remediate Core, DOM, State, and Router Specs (P0 + P1)

- [x] **T1. Update the 10 stale `## Purpose` blocks directly in `openspec/specs/`** (<= 0.5h): `app-config`, `async`, `async-component-setup`, `port-provisioning`, `project-config`, `reactive`, `render-context`, `suspense`, `template-engine`, `virtual-dom`.
  - Verification: `python3 scripts/audit_specs.py --strict --checks 10 --check-legacy --only app-config async async-component-setup port-provisioning project-config reactive render-context suspense template-engine virtual-dom`
- [x] **T2. Author delta specs for App/Config/Lifecycle/Context/Ports/Async/Composables capabilities and paired `-testing` specs** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-core-dom-router-fixes --type change --strict`
- [x] **T3. Author delta specs for Reactivity/Elements/Template/AsyncRendering/Router capabilities and paired `-testing` specs** (<= 1.5h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` passes at 0 issues and `python3 scripts/check_protected_tests.py --trace` passes
- [ ] **T4. Sync deltas in place to `openspec/specs/`, verify `SPEC_INDEX.md`, and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check-doc-spec-refs.py && git diff --stat -- packages/ runtime/src/ docs_app/`
