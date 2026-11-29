# Proposal

## Why

When navigating to a route whose setup awaits asynchronous work (such as fetching a Markdown resource under `resource_transfer="used"`), `RouterView` currently destroys the outgoing route component before awaiting the new route component's `_render()`. Because yielding at `await` returns control to the browser paint loop with the view already cleared, users experience an extended blank content screen for the entire fetch-plus-render duration (observed up to 2.7 seconds on heavy documentation pages) and premature scroll jumps before the new route commits to the DOM.

## What Changes

- **Off-DOM Staging & Atomic Route Swap (`router`)**:
  - Update `RouterView` (`packages/webcompy/src/webcompy/router/_view.py`) so that during route changes yielding a new component at the same depth, the previous mounted component and its DOM nodes stay attached and visible while the candidate component renders off-DOM inside a detached staging parent.
  - Perform the swap (`old_component._remove_element()`, re-parenting `new_component`, DOM positioning, re-indexing, and scheduling deferred `on_after_rendering` hooks) atomically in a single turn once `await new_component._render()` completes for the latest navigation generation.
  - Track the in-flight render task on `RouterView` and cancel it on superseding navigation or view removal, disposing unmounted staging subtrees cleanly without breaking `defer_depth` balance.
  - When a navigation resolves to no component at the view's depth (`match is None` without default or `depth >= len(match.chain)`), tear down the outgoing component immediately as before.
- **Post-Commit Scroll Synchronization (`scroll-restoration`)**:
  - Continue capturing the outgoing route's `(scrollX, scrollY)` position at navigation start while the outgoing DOM is still mounted at its true height, while deferring target scroll application (`scrollTo(0, 0)` on push or saved `(x, y)` on pop) until pending `RouterView` swaps commit to the DOM.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `router`: Preserve outgoing route DOM while an async destination renders off-DOM, isolate staging from SSR-prerendered node adoption, and cancel/dispose superseded in-flight route render tasks safely.
- `scroll-restoration`: Defer target window scroll scheduling until pending asynchronous `RouterView` swaps commit, while still saving outgoing scroll offsets immediately on navigation start.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change (`BrowserHistoryPort.__del__` listener/proxy disposal remains out of scope).

## Non-goals

- Implementing route transition loading spinners, top progress bars, or skeleton fallbacks (no new visual chrome is added while the previous page remains interactive/visible).
- Adding link hover/focus resource prefetching or `/_webcompy-resource/*` cache-busting headers (covered in `feat-route-resource-prefetch-and-cache`).
- Optimizing Markdown parsing, template binding, `CodeBlock` lexing, or `Element._append_child` complexity (covered in `perf-markdown-and-element-rendering`).
- Altering `RouterView` level-reuse identity rules (`id(node)`, accumulated `path_params`, `query`) or implicit `ErrorBoundary` semantics.

## Impact

- **Router, Components & App (`packages/webcompy`)**: `webcompy/router/_view.py`, `webcompy/router/_router.py`, `webcompy/router/_scroll.py`, `webcompy/components/_component.py`, `webcompy/app/_render_context.py`.
- **Tests**: Unit tests in `tests/test_router_view.py` and `tests/test_scroll_restoration.py`; browser probe / docs E2E verification (`e2e/docs/test_documents.py` confirming `sawBlank == False` on `docs_app` sibling navigations).
