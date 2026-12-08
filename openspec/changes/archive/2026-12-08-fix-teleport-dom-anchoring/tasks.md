# Tasks

## 1. Proxy-Safe Node Equality and Live DOM Slot Bookkeeping

- [x] 1.1 Implement `_same_dom_node` and `_index_of_child` in `packages/webcompy/src/webcompy/elements/types/_teleport.py` and replace `id(target)` registry keys and `is`/`is not` DOM node comparisons across `_TeleportTargetRegistry`, `_mounted_direct_count`, `_re_index_shared_target`, and `TeleportElement._render`; verify via `uv run python -m pytest tests/test_teleport.py`.
- [x] 1.2 Replace stale numeric `_BlockSlot.base` and single-node `_claimed_anchor` with multi-anchor SSR capture (`following_anchors` and `preceding_anchor`) plus re-entrancy-guarded single-pass live slot resolution in `_re_index_shared_target` and `TeleportElement._render` (removing `__webcompy_teleport_slot_boundary__`); verify existing SSR hydration round-trip tests pass without leftover markers.
- [x] 1.3 Add unit tests in `tests/test_teleport.py` covering distinct proxy wrappers (supporting `==` without `is`/`id()` identity), `#webcompy-loading` and `#__webcompy_data__` removal before opening an empty SSR-claimed `Modal`/`Transition`, preceding external DOM insertions, and external trailing/interleaved appends; verify via `uv run python -m pytest tests/test_teleport.py --tb=short`.

## 2. Foreign Target-Node Preservation and Pre-Mount Synchronization

- [x] 2.1 Add `_is_remote_teleport_target` and `_sync_remote_teleport_target()` to `ElementAbstract` (`_abstract.py`), override on `TeleportElement` (`_teleport.py`), and propagate through `DynamicElement` (`_dynamic.py`); verify `ElementAbstract._get_existing_node()` returns `None` on remote Teleport targets while preserving inline-fallback behavior.
- [x] 2.2 Guard `DynamicElement._hydrate_node()` (`_dynamic.py`) so `_normalize_hydration_text_runs` is skipped on remote Teleport targets, call `self._sync_remote_teleport_target()` before DOM index reads in `ElementAbstract._mount_node()`, `DynamicElement._render()`, `TransitionElement._refresh_pass()`, `SwitchElement._render()` / `_refresh()`, `RepeatElement._refresh()`, `SuspenseElement._browser_resolve()` / `_handle_error()`, and `ErrorBoundaryElement._swap_children()`, and replace `ref_node is not node` with `ref_node != node` in `RepeatElement._reconcile_children()`.
- [x] 2.3 Add unit tests in `tests/test_teleport.py` asserting that `ElementBase`, `TextElement`, and `NewLine` (directly and inside `Transition`/`Switch`/`Repeat`/`Fragment`) never remove or overwrite foreign nodes in a remote Teleport target, including `<script type="py" config="...">`, and verify with `uv run python -m pytest tests/test_teleport.py --tb=short`.

## 3. Browser Runtime and E2E Regression Coverage

- [x] 3.1 Add `tests/browser/test_teleport_browser.py` exercising real PyScript/Pyodide `JsProxy` multi-Teleport registration, preceding node removal (`#webcompy-loading` equivalent), and `<script type="py" config="...">` preservation; verify via `scripts/run-browser-tests.sh`.
- [x] 3.2 Add core E2E checks in `e2e/core/test_teleport.py` and `e2e/core/test_overlay.py` verifying modal toggle after loading-screen removal preserves `<script type="py" config="...">` and shared-target ordering, and docs E2E checks in `e2e/docs/test_documents.py` and `e2e/docs/test_demo_navigation.py` verifying Home → Search Modal (`/`) → demo page navigation preserves `<script type="py" config="...">` and boots the demo iframe cleanly (no `Wheel URL not found.`); verify in `prod` and `static` modes via `scripts/run-e2e-tests.sh --file ...`.

## 4. Verification, Spec Governance, and Full Checks

- [x] 4.1 Review and update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` so Teleport / Elements invariants accurately reflect live DOM-node anchoring, proxy-safe identity matching, and remote-target foreign-node preservation; verify `python3 scripts/check-doc-spec-refs.py` passes.
- [x] 4.2 Run full quality gates and confirm zero errors: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `python3 scripts/check-docstrings.py`, `python3 scripts/check_llms_docs.py`, `uv run python -m pytest tests/ --tb=short`, `uv run python -m webcompy generate` (on `docs_app`), `scripts/run-browser-tests.sh`, and `scripts/run-e2e-tests.sh --parallel`.

## Workflow follow-up

- Run spec-driven review (`webcompy-review`) and resolve any findings across review cycles until approved.
- Sync delta specs (`openspec/changes/fix-teleport-dom-anchoring/specs/`) to main specs and archive the completed change before opening a PR.
- Draft PR title and body strictly following `.github/PULL_REQUEST_TEMPLATE.md` for user review prior to pushing or creating the PR.
