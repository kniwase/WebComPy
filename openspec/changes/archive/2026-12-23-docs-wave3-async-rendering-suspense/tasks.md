# Tasks: Wave 3 (Batch 3C): Refresh Async Rendering, Async Component Setup, Suspense, and ClientOnly

- [x] **T1a. Verify source & tests for `async-rendering` and `async-component-setup`** (<= 1.5h): Inspect `webcompy/components/`, `webcompy/elements/`, `webcompy_server/_html.py`, and existing async rendering tests (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T1b. Verify source & tests for `suspense` and `client-only`** (<= 1h): Inspect `_suspense.py`, `_client_only.py`, and existing SSR/CSR tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [x] **T2a. Remove `skip_specs: true` and refresh `async-rendering` + `async-rendering-testing`** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml`, rewrite `async-rendering` (`REQ-ASYNCR-*`, stripping 268 leaks, 15 `>500`-char reqs, and 20 legacy refs), and author 1-to-1 `async-rendering-testing` (`TEST-ASYNCR-*`).
  - Verification: `npx --no-install openspec validate --changes`
- [x] **T2b. Refresh `async-component-setup`, `suspense`, and `client-only` + `-testing` specs and sync deltas** (<= 2h): Refresh `async-component-setup` (`REQ-ASETUP-*`), `suspense` (`REQ-SUSPENSE-*`), and `client-only` (`REQ-CLIENTONLY-*`) alongside their 1-to-1 `-testing` specs, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only async-rendering async-rendering-testing async-component-setup async-component-setup-testing suspense suspense-testing client-only client-only-testing --check-legacy`
- [x] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [x] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave3-async-rendering-suspense`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only async-rendering async-rendering-testing async-component-setup async-component-setup-testing suspense suspense-testing client-only client-only-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
