# Design

## Context

See `proposal.md` for motivation and scope. All changes operate on the existing Direct Pyodide + minimal TypeScript host architecture on top of `0bc2d6d`.

## Goals / Non-Goals

**Goals:**
- Close mutation-gate configuration and nightly count-shrinkage blind spots with minimal, fail-closed logic.
- Eliminate static-vs-runtime divergences, silent `None` payload drops, falsy DOM parent skips, and CLI/config inconsistencies without breaking valid user apps.
- Remove obsolete empty shim packages and unify remaining user-facing and dual-run terminology on Direct Pyodide / Browser.

**Non-Goals:**
- Expanding `repeat()` runtime arity detection via `inspect.signature` or adding new keyword flags.
- Adding PEP 562 lazy forwarding shims for `webcompy.testing` or `webcompy.cli.config`.
- Rewriting `e2e/core/test_runtime_local.py`'s standalone `<script type="py">` smoke test or altering unrelated CI workflows.

## Decisions

### 1. Allowlist-based mutation config diffing
- **Choice**: Compare every key present in base or head `[tool.mutmut]` / StrykerJS configs and allow unlabelled edits only for explicit widening transformations (`source_paths` additions, `only_mutate` additions/removal, `do_not_mutate` removals, `mutate_only_covered_lines` `true -> false`/removal; Stryker `mutate` positive additions/negative removals, `ignorePatterns` removals, `mutator.excludedMutations` removals, `ignoreStatic` `true -> false`/removal, `reporters` additions keeping `"json"`). Require `approved-protected-test-edit` for every other key addition, removal, or value change (including `pytest_add_cli_args`, `also_copy`, `coverageAnalysis`, `timeoutMS`, `concurrency`, `vitest`, `thresholds`, `mutator` sibling keys, and unknown keys).
- **Alternative considered**: Enumerate additional risky keys (`pytest_add_cli_args`, `timeoutMS`). Rejected because future tool options would silently slip past the guard again.

### 2. Nightly mutation count floor tolerance (`0.10`)
- **Choice**: Enforce `detected` and `total` against recorded baseline counts with `--count-tolerance` defaulting to `0.10` (`10%`). Drops beyond tolerance fail the check; drops within tolerance pass with explicit warnings in the Markdown table note, summary warning section, and stderr.
- **Alternative considered**: Strict 0% tolerance (breaks on routine dead-code removal) or warning-only (fails to block silent test coverage erosion).

### 3. Narrow `repeat()` overloads to 3 runtime-matched forms
- **Choice**: Remove the 1-arg dict overload and unkeyed 2-arg list overload from both `repeat()` and `RepeatElement.__init__`.
- **Alternative considered**: Runtime arity sniffing via `inspect.signature` or adding `with_index=True`. Rejected because `inspect.signature` is unreliable for builtins/partials/lambdas and a new flag widens API scope unnecessarily.

### 4. Encoding-failure sentinel in hydration payload serialization
- **Choice**: Return a private `_ENCODE_FAILED = object()` sentinel from `_try_serialize_value` only when `_FailureFlag.failed` is set, and check `is _ENCODE_FAILED` in all three loops (`fetches`, `async_results`, `signals`).
- **Alternative considered**: Adding `and raw_value is not None` in each loop. The sentinel approach prevents conflating `None` with failure permanently across all current and future payload sections.

### 5. Module-level `lockfile_sync_config` merge in `discover_config()`
- **Choice**: When `config.lockfile_sync_config is None`, read `getattr(config_module, "lockfile_sync_config", None)`, validate it is a `LockfileSyncConfig` (raising `WebComPyCliException` otherwise), and return `dataclasses.replace(config, lockfile_sync_config=...)` while passing `None` for any serving field whose `_explicit_*` sentinel is still unset so `--standalone` / `--no-standalone` CLI overrides remain effective.
- **Alternative considered**: AST-rewriting `webcompy_config.py` inside `record_requirements_path`. Merging on load fixes both newly written and already-appended config files with minimal code and no risk of mangling user formatting.

### 6. Delete empty legacy shims instead of adding lazy forwarders
- **Choice**: Delete `packages/webcompy/src/webcompy/testing/` and `packages/webcompy/src/webcompy/cli/` completely.
- **Alternative considered**: PEP 562 `__getattr__` forwarding. Rejected because `webcompy` core has no mandatory dependency on `webcompy-cli` / `webcompy-testing`, and `REQ-CONFIG-035` already mandates `ImportError` on `from webcompy.cli.config import WebComPyBuildConfig`.

### 7. Dual-run bucket rename and allowlist cleanup ordering
- **Choice**: Rename `"PyScript-only-fail"` to `"Browser-only-fail"` and `"pyscript_map"` to `"browser_map"`. Keep `LEGACY_REQ_ALLOWLIST` in `scripts/audit_specs.py` intact until main specs are synced at archive time, then clear it in the sync/archive commit so `audit_specs.py --strict --check-legacy` passes throughout intermediate verification.

## Risks / Trade-offs

- **Breaking change: `browser-dualrun.json` schema** -> Document migration (`PyScript-only-fail` -> `Browser-only-fail`, `pyscript_map` -> `browser_map`) in the PR description and update all in-repo consumers (`_version_sweep.py`, `tests/browser/conftest.py`, unit tests) atomically.
- **Breaking change: empty shim package removal** -> Existing imports of attributes from `webcompy.testing` or `webcompy.cli.config` already raised `ImportError`; document migration to `webcompy_testing` and `webcompy_cli.config`.
- **Strict Stryker config guard blocks `concurrency` edits without label** -> Intentional per allowlist policy; maintainers apply `approved-protected-test-edit` for runner tuning changes.
- **Large docs diff for `PyScript` -> `Pyodide`** -> Keep diff mechanical, preserve intentional historical/compatibility references, regenerate `api_*.md` via `scripts/generate_api_reference.py`, and verify with `check_llms_docs.py` and SSR/SSG browser checks.
