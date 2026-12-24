# Proposal: Harden Mutation Gates, Fix Core/CLI Bugs, and Remove Legacy PyScript Terminology

## Why

PR #380 introduced hardened governance gates and refreshed OpenSpec specs to document verified `v0.0.20` behavior, surfacing two follow-up hardening gaps in the mutation gates plus nine pre-existing implementation, CLI, shim, and terminology defects. Resolving these together keeps static types, runtime contracts, serialized payloads, CLI outputs, docs, and governance gates aligned with the Direct Pyodide architecture.

## What Changes

- **Mutation gate hardening (PR #380 follow-ups)**
  - Change `[tool.mutmut]` and StrykerJS config guard comparisons from enumerated keys to a widening-only allowlist so modifying or introducing un-allowlisted keys (for example `pytest_add_cli_args`, `also_copy`, `coverageAnalysis`, `timeoutMS`, `concurrency`, or unknown keys) requires `approved-protected-test-edit`.
  - Add absolute mutant-count (`detected` and `total`) drop enforcement to nightly mutation floor checks with a default `10%` tolerance (`--count-tolerance`), failing drops exceeding tolerance and emitting warnings for smaller drops.
  - Document in the anti-tamper Python checker docstring that static AST inspection does not evaluate dynamic `importlib.import_module(...)` calls.
- **Core runtime bug fixes**
  - Narrow `repeat()` and `RepeatElement.__init__` static `@overload` signatures from 5 to the 3 forms matching runtime arity (`dict` with `(value, key)`, unkeyed `list` with `(value)`, and keyed `list` with `(value, key)`).
  - Use a dedicated encoding-failure sentinel in hydration payload serialization so valid `None` values in `async_results` and `signals` round-trip instead of being dropped with false warnings.
  - Replace the raw truthiness parent guard in node repositioning with the null-DOM check so falsy live DOM wrappers with `nodeType` still reposition children.
- **CLI, configuration, legacy shim, and E2E guard fixes**
  - Validate `--property` before iterating elements in `webcompy inspect query` and compute `--property count` outside the element loop so zero matches return `{"results": [0]}` and unknown properties always exit `1`.
  - Merge a module-level `lockfile_sync_config` inside `discover_config()` when `config.lockfile_sync_config` is `None` (validating type as `LockfileSyncConfig` and copying via `dataclasses.replace`) so paths written by `webcompy lock --export` take effect on subsequent runs.
  - **BREAKING**: Remove the empty 0-byte legacy compatibility shim packages `webcompy.testing` and `webcompy.cli` (including `webcompy.cli.config`) and update docs referencing `webcompy.testing`.
  - Include `WEBCOMPY_RUN_E2E=1` guidance in the E2E collection guard `UsageError` message.
- **Legacy `PyScript` terminology and dual-run schema cleanup**
  - Replace obsolete `PyScript` wording with `Pyodide` / `Direct Pyodide` across `packages/*/src` docstrings, CLI help text, package READMEs, `docs_app/` templates/docs/demos/search index, and regenerated `docs_app/documents/api_*.md`.
  - **BREAKING**: Rename the dual-run browser failure bucket from `"PyScript-only-fail"` to `"Browser-only-fail"` and the raw map field from `"pyscript_map"` to `"browser_map"`.
  - Remove the now-empty `LEGACY_REQ_ALLOWLIST` entries (`REQ-BDUALRUN-002`, `REQ-DOCSSITE-045`) from `scripts/audit_specs.py` once main specs are synced.

## Behavior Boundaries Affected

- `end-user`: Home page subtitle/card copy and docs pages replace `PyScript` with `Pyodide`; hydration preserves `None` async results and signals without spurious refetches; falsy live parent nodes preserve DOM order on repositioning.
- `api`: `repeat()` static overloads narrow to 3 runtime-matched forms; `inspect query --property count` returns `[0]` on zero matches and validates unknown properties upfront; `discover_config()` honors module-level `lockfile_sync_config`; empty `webcompy.testing` and `webcompy.cli` shim packages are removed; CLI help and API docs reflect Direct Pyodide.
- `contract`: Mutation config guard enforces widening-only allowlists; nightly mutation floor checks enforce count tolerance; `TransferPayload` serialization distinguishes `None` from encode failure; `INV-TESTPATH-003` requires `WEBCOMPY_RUN_E2E=1` in the guard message; `browser-dualrun.json` emits `Browser-only-fail` and `browser_map`.

## Known Issues Addressed

- Closes the two Should-Improve mutation gate hardening items and dynamic-import documentation note from PR #380 review.
- Resolves all nine reported defects across `repeat()` typing, hydration `None` transfer, `_reposition_node` falsy parent handling, `inspect query` count/validation, `lockfile_sync_config` discovery, empty legacy shims, E2E guard hint, and remaining `PyScript` references.

## Non-goals

- `webcompy_testing.render_app_html` is already a synchronous alias of `render_app_html_sync` and is unchanged.
- Intentional historical/compatibility references remain untouched: the legacy v2 lockfile rejection message (`legacy PyScript format`), the `"pyscript"` entry in `_BROWSER_ONLY_MODULES`, and the standalone `<script type="py">` smoke test in `e2e/core/test_runtime_local.py`.
- Does not change the trace baseline burn-down policy, `entries/worker-entry.ts` calibration, `SPEC_INDEX.md` registry heading check, guard any-match family semantics, CI label-event aggregation, or `e2e/core` fixture imports from acceptance tier1/tier2 tests.

## Capabilities

### Modified Capabilities

- `elements` (`REQ-ELEM-006`) and `elements-testing` (`TEST-ELEM-006`)
- `list-reconciliation` (`REQ-LIST-006`) and `list-reconciliation-testing` (`TEST-LIST-006`)
- `hydration-data-transfer` (`REQ-HYDRATE-006`) and `hydration-data-transfer-testing` (`TEST-HYDRATE-006`)
- `signal-value-transfer` (`REQ-SIGXFER-001`) and `signal-value-transfer-testing` (`TEST-SIGXFER-001`)
- `async-rendering` (`REQ-ASYNCR-015`) and `async-rendering-testing` (`TEST-ASYNCR-015`)
- `inspect-cli` (`REQ-INSPECT-005`) and `inspect-cli-testing` (`TEST-INSPECT-005`)
- `lockfile` (`REQ-LOCK-009`) and `lockfile-testing` (`TEST-LOCK-009`)
- `render-context` (`REQ-CTX-006`) and `render-context-testing` (`TEST-CTX-006`)
- `test-execution-paths-invariants` (`INV-TESTPATH-003`, `INV-TESTPATH-012`, `INV-TESTPATH-013`)
- `docs-site-documents` (`REQ-DOCSSITE-045`)
- `browser-dualrun` (`REQ-BDUALRUN-002`)
