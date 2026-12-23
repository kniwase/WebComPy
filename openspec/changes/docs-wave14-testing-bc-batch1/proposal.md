# Proposal: Wave 14: Refresh `-testing` Boundary-Classes (Batch 1 — Core, Ports, Rendering, DOM)

- **Change ID**: `docs-wave14-testing-bc-batch1`
- **Wave / PR**: `wave-14` (PR 14-7)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract` (31 `-testing` specifications)

## Why

Check 11 (`testing_structure`) of `scripts/audit_specs.py --extended` flagged 485 requirements across 31 Core, Ports, Async, TS Runtime, Elements, Template Engine, Components, and Rendering `-testing` specifications whose `- **Boundary-Classes**:` field contains only a bare boundary label (`api`, `contract`, or `end-user`) instead of concrete equivalence and boundary classes derived from their traced `REQ-*` scenarios.

## What Changes

- Author `## MODIFIED Requirements` deltas for all 31 Batch 1 `-testing` specs (`app-testing`, `app-config-testing`, `app-lifecycle-testing`, `project-config-testing`, `render-context-testing`, `di-injection-testing`, `plugin-system-testing`, `plugin-script-testing`, `port-abstraction-testing`, `port-provisioning-testing`, `resource-port-testing`, `browser-api-testing`, `async-testing`, `async-scheduler-testing`, `ts-runtime-testing`, `elements-testing`, `virtual-dom-testing`, `list-reconciliation-testing`, `template-engine-testing`, `components-testing`, `composables-testing`, `custom-element-components-testing`, `async-rendering-testing`, `async-component-setup-testing`, `suspense-testing`, `client-only-testing`, `teleport-testing`, `transition-testing`, `head-vdom-testing`, `app-styles-testing`, `reactive-scoped-style-testing`) replacing every bare `Boundary-Classes` entry with concrete equivalence/boundary classes.

## Known Issues Addressed

None (verification metadata completion only).

## Non-goals

- No production code, `docs_app/`, or test file changes (`git diff --stat -- packages/ runtime/src/ docs_app/ tests/` stays empty).
- Batch 2 (`37` remaining `-testing` specs) is handled in PR 14-8.
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-testing-bc-batch1 --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-testing-bc-batch1/specs --strict --only <all 31 caps> --check-legacy --extended` with 0 issues across all 13 checks (including Check 11).
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check-doc-spec-refs.py`, `uv run ruff check .`, and `uv run pyright` pass.
