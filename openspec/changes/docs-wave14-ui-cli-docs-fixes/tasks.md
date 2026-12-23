# Tasks: Wave 14-5 — Remediate UI, CLI, Docs, Demo, and Harness Specs

- [x] **T1. Update the 10 stale `## Purpose` blocks directly in `openspec/specs/`** (<= 0.5h): `cli`, `demo-iframe-isolation`, `design-tokens`, `docs-api-reference`, `docs-e2e`, `loading-screen`, `markdown-conformance`, `package-kind`, `project-local-cache`, `wheel-builder`.
  - Verification: `python3 scripts/audit_specs.py --strict --checks 10 --check-legacy --only cli demo-iframe-isolation design-tokens docs-api-reference docs-e2e loading-screen markdown-conformance package-kind project-local-cache wheel-builder`
- [x] **T2. Author removal deltas for `reactive-dropdown` + `reactive-dropdown-testing` and delta specs for `cli`, `prebuild`, `inspect-cli`, `pwa`, `ui-disclosure`, and paired `-testing` specs** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-ui-cli-docs-fixes --type change --strict`
- [x] **T3. Author delta specs for `docs-site-documents`, `docs-e2e`, `demo-iframe-isolation`, and `browser-dualrun`** (<= 1h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` passes at 0 issues and `python3 scripts/check_protected_tests.py` passes
- [ ] **T4. Confirm `reactive-dropdown*` retirement deletion scope, sync deltas in place to `openspec/specs/`, update `SPEC_INDEX.md` (remove `reactive-dropdown*` and `RDROP`), and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check-doc-spec-refs.py && git diff --stat -- packages/ runtime/src/ docs_app/`
