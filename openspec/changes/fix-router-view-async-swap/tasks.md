# Tasks

## 1. Off-DOM Staging & Cancellation in `RouterView`

- [x] 1.1 Implement `_StagingParent` (detached scratch `DOMNode` with `_parent` delegation to `RouterView`, `_get_belonging_components()` pass-through, and no-op `_re_index_children`) in `packages/webcompy/src/webcompy/router/_view.py`; verify `_count_router_view_ancestors()`, `ErrorBoundary` ancestor traversal, and `uv run pyright` pass with zero errors.
- [x] 1.2 Split candidate resolution from commit and track `_inflight_task` in `RouterView` (`packages/webcompy/src/webcompy/router/_view.py`) alongside per-staging deferred callback isolation (`packages/webcompy/src/webcompy/components/_component.py`): stage `new_component._render()` off-DOM while tracking `_inflight_task` (`asyncio.current_task()`), cancel superseded/aborted tasks cleanly, handle `asyncio.CancelledError` without leaking or unbalancing `defer_depth`, dispose discarded candidates via `_remove_element(True, True)`, atomically swap old teardown -> live DOM attach -> `_position_element_nodes` -> `on_after_rendering` scheduling on commit, and preserve immediate teardown on empty matches; verify existing `uv run python -m pytest tests/test_router_view.py tests/test_router_view_hydration.py tests/test_router_view_error_boundary.py --tb=short` pass.

## 2. Commit-Synchronized Scroll Restoration

- [x] 2.1 Add pending-swap reference tracking (`_begin_view_swap`, `_has_pending_view_swaps`, `_on_view_swaps_settled`) on `Router` (`packages/webcompy/src/webcompy/router/_router.py`, initialized cleanly per clone in `_clone_for_request()`), synchronous pending-swap acquisition in `RouterView._on_match_updated` (`packages/webcompy/src/webcompy/router/_view.py`), and connect `BrowserScrollManager` (`packages/webcompy/src/webcompy/router/_scroll.py`, `packages/webcompy/src/webcompy/app/_render_context.py`) so outgoing `_save(from_path)` executes immediately while push/pop target scrolling waits until pending async `RouterView` swaps commit (with latest-wins supersession token and existing 3-attempt bounded retry); verify `uv run python -m pytest tests/test_scroll_restoration.py tests/test_router*.py --tb=short` pass and `scripts/check-docstrings.py` / `uv run pydoclint` pass.

## 3. Unit, Browser & E2E Verification

- [x] 3.1 Add unit tests in `tests/test_router_view.py` and `tests/test_scroll_restoration.py` covering: outgoing DOM retention during slow async route setup (zero blank gap), non-adoption of outgoing SSR `__webcompy_prerendered_node__` elements across staging, nested `RouterView` depth staging, rapid A -> slow B -> fast C cancellation with balanced `_defer_depth == 0`, A -> slow B -> back to A preserving mounted A without remount, immediate departure scroll saving + deferred post-swap push/pop scrolling (including Back-from-short-to-tall-async route); verify all tests pass via `uv run python -m pytest tests/ --tb=short`.
- [x] 3.2 Run browser verification (`scripts/run-browser-tests.sh --probes` and Playwright docs navigation check confirming `sawBlank == False` and zero console/hydration errors across `e2e/docs/test_documents.py` and `e2e/` router specs); confirm ruff lint/format and `pyright` pass cleanly.

## 4. Docs, Governance & Spec Sync

- [x] 4.1 Review `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `docs_app/llms_preamble.md` (plus `scripts/generate_api_reference.py --check`) for any needed wording updates; verify `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` pass with zero violations.
- [ ] 4.2 Sync `openspec/changes/fix-router-view-async-swap/specs/` into `openspec/specs/` and archive `fix-router-view-async-swap`; verify `openspec validate --specs` and `openspec validate --changes` pass cleanly before merge.
