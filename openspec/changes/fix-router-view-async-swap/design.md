# Design

## Context

See `proposal.md` (`Why`) for motivation. Under current `main` (`packages/webcompy/src/webcompy/router/_view.py` and `_scroll.py`):

- `RouterView._on_match_changed()` (`_view.py:174-213`) immediately calls `_get_or_create_component(match)` (`_view.py:105-127`), which destroys `self._mounted_component` via `self._mounted_component._remove_element()` BEFORE awaiting `new_component._render()`.
- When `new_component` performs async setup (such as `await load_markdown_document(...)` issuing `fetch()`), Python yields to the browser event loop while the DOM inside `RouterView` has already been removed. On `docs_app` (`resource_transfer="used"`), this exposes a blank screen for the entire fetch + client-side Markdown render duration (`72 ms`–`2,718 ms` observed in Playwright).
- Meanwhile, `RouterView` is a childrenless `DynamicElement` whose parent element is the layout container itself (e.g. `<div class="docs-main">` or `<article>`). In `ElementBase._init_node()` (`elements/types/_element.py:128-155`), rendering directly against `self._parent._get_node()` checks `parent_node.childNodes[self._node_idx]`: any surviving SSR-prerendered node from the outgoing page carrying `__webcompy_prerendered_node__ == True` with matching tag name would be **falsely adopted** and mutated during candidate rendering, then destroyed when the outgoing route is torn down!
- Additionally, `TestRouterViewInFlightNavigation.test_stale_route_render_callbacks_are_skipped` (`tests/test_router_view.py:324-394`) calls `asyncio.gather(view._on_match_changed(match_slow), view._on_match_changed(match_fast))` directly and asserts both `defer_depth == 0` and only `"fast"` deferred callbacks firing.
- Finally, `HistoryPort.navigate()` (`ports/_history.py:106-108`) and `BrowserHistoryPort._on_popstate()` (`ports/_browser/_history.py:110-112`) immediately notify `BrowserScrollManager.on_push` / `on_pop`, scheduling `window.scrollTo` on the next macrotask while an async `RouterView` is still showing the outgoing route (causing visible pre-swap scroll jumps on push or premature height clamping on Back/Forward).

## Goals / Non-Goals

**Goals:**
- Keep the outgoing route component mounted, interactive, and visually intact in the DOM until the replacement route component finishes its async setup and DOM build off-DOM, then swap atomically in a single event-loop turn.
- Prevent `new_component._render()` from touching or falsely adopting live DOM nodes (especially `__webcompy_prerendered_node__` elements) belonging to the still-mounted outgoing component or sibling elements.
- Cancel superseded in-flight route render tasks promptly on rapid navigation (`A -> slow B -> fast C`) or view teardown, disposing partially built off-DOM trees and keeping `_defer_depth` strictly balanced without leaking unhandled `CancelledError`s to callers such as `asyncio.gather`.
- Synchronize `BrowserScrollManager` so outgoing scroll offsets are saved immediately at departure (while the outgoing DOM still exists) and destination scroll application runs only after pending `RouterView` async swaps commit.

**Non-Goals:**
- Adding loading indicators or progress bars on top of the outgoing page.
- Deferring `Router.current_match` updates (sidebar active state updates synchronously on click/URL change as today, giving immediate click feedback while the old article remains readable until swapped).
- Changing initial SSR hydration (`RouterView._hydrate_node()`), implicit `ErrorBoundaryElement` isolation rules, or `RouterView` identity preservation rules.

## Decisions

### 1. Off-DOM Staging Parent (`_StagingParent`) for Candidate Route Rendering
- **Decision**: Introduce an internal `ElementWithChildren` subclass `_StagingParent` in `webcompy/router/_view.py` whose `_get_node()` returns a detached scratch `DOMNode` (`inject(DOM_PORT_KEY).create_element("div")`), while preserving tree-walk ancestry (`_parent = router_view`):
  - `_StagingParent._get_belonging_components()` delegates to `self._parent._get_belonging_components()` (resolving scoped CSS component ids from enclosing layout components cleanly).
  - `_StagingParent._re_index_children()` is a no-op during staging.
  - Because `new_component._parent` during staging is `_StagingParent`, whose `_parent` is `RouterView`:
    - Nested `RouterView` descendants calling `_count_router_view_ancestors()` still walk `_parent` -> `_StagingParent` -> enclosing `RouterView` -> ... and compute the exact chain depth!
    - `_find_engaging_boundary()` error propagation still walks through `new_component` -> `_StagingParent` -> enclosing `RouterView` -> ancestor `ErrorBoundaryElement` cleanly.
    - All DOM creation inside `await new_component._render()` targets the detached scratch container (`node_idx = 0`), where zero existing DOM nodes (neither `__webcompy_node__` nor `__webcompy_prerendered_node__`) exist to be falsely adopted or overwritten, and the live DOM remains untouched until commit.
  - Note on `TeleportElement` children inside an async destination page: because `TeleportElement` resolves remote DOM targets (e.g., `"body"`) only during `_render()`, check/guard that `TeleportElement._mount_node()` and remote target appends either occur at commit or only once staging succeeds (if a candidate cancels mid-setup before rendering a `TeleportElement`, nothing mounts; if a `TeleportElement` renders inside a candidate that is later superseded before finishing an async sibling/child, `new_component._remove_element(True, True)` already removes any mounted teleported nodes cleanly).
- **Alternatives rejected**:
  - *Removing `old_component` eagerly and showing a fallback spinner*: Explicitly causes visual flash on fast navigations (`100 ms`) and violates the goal of keeping content visible until ready.
  - *Detaching `old_component`'s DOM nodes before `new_component._render()`*: Leaves the screen blank again during the async wait.
  - *Rendering `new_component` inline into `RouterView._parent._get_node()` at a shifted offset*: Still risks `childNodes` index collisions and SSR `__webcompy_prerendered_node__` false adoption unless all existing indices are shifted/guarded.

### 2. Candidate Resolution Split vs Committed State Invariants
- **Decision**: Split `RouterView._get_or_create_component()` into read/decision vs commit so that `self._mounted_component`, `self._mounted_identity`, `self._mounted_depth`, and `self._children` are NOT overwritten until commit time:
  - When `match is None` or `depth >= len(match.chain)`:
    - If `match is None and depth == 0`: compute default component candidate (`__default__`) and identity. If identical to `self._mounted_identity`, reuse without swap; otherwise stage & swap atomically via the same off-DOM pipeline (since `default` NotFound components can also be async/heavy).
    - Otherwise (empty slot at this depth): cancel any `_inflight_task`, tear down `self._mounted_component._remove_element()`, clear `_mounted_*` and `self._children = []`, and re-index parent immediately.
  - When `match` maps to `depth < len(match.chain)`:
    - Compute `identity = self._build_identity(match, depth)`.
    - If `self._mounted_component is not None and identity == self._mounted_identity`: cancel any unrelated `_inflight_task` (e.g., navigation went A -> slow B -> back to A!) and return without remounting! **Bonus bug fix**: previously, navigating `A -> slow B -> A` had already destroyed A and replaced `_mounted_component` with B, forcing A to remount from scratch; keeping `_mounted_*` untouched until commit naturally preserves A!
    - Otherwise, stage `new_component = self._create_level_boundary(lambda: self._create_level_component(match, depth))` under `_StagingParent(self)` with `_node_idx = 0`.
  - Keep `_ancestor_will_remount(match)` accurate: since ancestor `RouterView._mounted_identity` stays equal to the committed ancestor until swap, child views still correctly detect whether an ancestor is remounting vs preserving.

### 3. In-Flight Render Task Cancellation & Defer-Scope Safety
- **Decision**: Add `self._inflight_task: asyncio.Task[Any] | None = None`, `self._superseded_tasks: set[asyncio.Task[Any]] = set()`, and `self._view_destroyed: bool = False` on `RouterView`:
  - Keeping async scheduling routed through `AsyncSchedulerPort` / `aio_run` (per `async-scheduler/spec.md`, no bare `asyncio.create_task` / `asyncio.ensure_future`), `_on_match_changed` captures `_get_current_task()` (`asyncio.current_task()` when a loop is running) into `self._inflight_task` right before `await new_component._render()`.
  - At the beginning of `_on_match_changed` and `_remove_element`, `_cancel_inflight_render()` checks if `self._inflight_task` is a different active task, records it in `self._superseded_tasks`, and cancels it (`task.cancel()`).
  - `_StagingParent` holds an instance-scoped `_staging_deferred_callbacks: list[Callable[..., Any]]` bucket (no module-level globals). `Component._render()` detects an enclosing `_StagingParent` along `_parent` and appends `on_after_rendering` callbacks directly to that staging bucket, completely isolating concurrent or cancelled staged renders from `app._deferred_callbacks`.
  - `_on_match_changed` still wraps `await new_component._render()` inside `start_defer_after_rendering()` / `finally: fallback_deferred = end_defer_after_rendering()` so `app._defer_depth` always returns cleanly to `0`:
    - On `asyncio.CancelledError`: dispose the staged candidate (`new_component._remove_element(True, True)`, clearing staging children and `_node_cache`), and `Component._cleanup_pending_async()` clears `self._head_props.titles` and `self._head_props.head_metas` for the cancelled async component so pre-await `set_title`/`set_meta` calls never leak across cancelled navigations. If `current_task in self._superseded_tasks`, discard it, call `current_task.uncancel()`, and **return cleanly** (do NOT re-raise `CancelledError` out of `_on_match_changed`, because callers like signal dispatchers and `asyncio.gather(view._on_match_changed(slow), view._on_match_changed(fast))` expect superseded handlers to exit cleanly). External non-superseded cancellations still propagate after cleanup.
    - Also guard against uncancelled overlap where an *outer* navigation supersedes via `generation != self._navigation_generation` (or `self._view_destroyed`): dispose the staged subtree and return without touching `self._mounted_component`, live DOM, or scheduling deferred callbacks.
  - Note: cancelling a coroutine task aborts slow async setups (like `load_markdown_document`) at their `await fetch()` suspension point before spending CPU parsing Markdown or mutating `document.title` (`context.set_title`).

### 4. Atomic Commit Sequence
- **Decision**: Once `await new_component._render()` completes and `not self._view_destroyed and generation == self._navigation_generation`:
  1. Destroy `old_component`: if `old_component is not None`: `old_component._remove_element()`.
  2. Commit identity & ownership:
     - Clear `staging._children = []` and `staging._node_cache = None`.
     - Attach `new_component._parent = self`, `new_component._node_idx = self._node_idx`, `self._mounted_component = new_component`, `self._mounted_identity = identity`, `self._mounted_depth = depth`, `self._children = [new_component]`.
     - Re-index children recursively (`new_component._re_index_children(True)`) so child elements align cleanly with `self._node_idx` (e.g., when `RouterView` follows sibling nodes inside a container).
  3. Move staged DOM nodes atomically into `parent_node` at `self._node_idx` via `_position_element_nodes(self, parent_node, self._node_idx)` and re-index sibling children on `self._parent._re_index_children(False)`.
  4. Schedule deferred `on_after_rendering` callbacks (`[*staging._staging_deferred_callbacks, *fallback_deferred]`) via `inject(HOST_PORT_KEY).schedule_macro_task(...)` AFTER live DOM positioning (so `HostPort` implementations that execute synchronously in tests observe the swapped DOM).
  5. Release the swap-pending token on `Router` so deferred scroll restoration executes immediately after the new DOM nodes exist at their real dimensions.

### 5. Scroll Restoration Synchronization (`BrowserScrollManager` / `Router` / `RouterView`)
- **Decision**:
  - Keep `from_path` scroll position capture (`BrowserScrollManager._save(from_path)`) synchronous inside `on_push(from_path, to_path)` and `on_pop(from_path, to_path)` before any view swap occurs, so the outgoing page's `(scrollX, scrollY)` is recorded while the outgoing page is still mounted.
  - On `Router`, add lightweight pending-swap reference tracking:
    - `_pending_view_swaps: int = 0` and `_post_swap_callbacks: list[Callable[[], None]] = []`.
    - `_begin_view_swap()` increments `_pending_view_swaps` and returns an idempotent one-shot completion closure that decrements `_pending_view_swaps` (clamped `>= 0`) and, when `_pending_view_swaps` reaches `0`, snapshots/clears `_post_swap_callbacks` and invokes each registered callback.
    - Expose `_has_pending_view_swaps()` and `_on_view_swaps_settled(callback)` internally on `Router`.
  - In `RouterView._on_set_parent()`, register synchronous signal callback `_on_match_updated` which evaluates `_will_stage_candidate(match)`, synchronously acquires a per-invocation `swap_finish` closure via `self._router._begin_view_swap()` when staging is needed (critical for PyScript where async `_on_match_changed` execution starts on a subsequent event-loop turn after `HistoryPort._do_navigate()` returns), and releases `swap_finish()` inside `try ... finally:` after `_on_match_changed()` finishes committing or aborts. `_on_match_changed()` also acquires an inner `local_swap_finish` around its async staging/commit block so direct unit-test calls synchronize identically.
  - Inside `BrowserScrollManager`:
    - Accept optional keyword `router: Router | None = None` (passed from `BrowserRenderContext._register_ports()`), preserving existing two-argument constructor compatibility.
    - On `on_push` / `on_pop`: save `_save(from_path)` immediately, increment `self._scroll_token`, and check `self._router._has_pending_view_swaps()`:
      - If `False` (synchronous no-op/preserved-route or no attached router): schedule `_schedule(x, y, token=token)` via `HostPort.schedule_macro_task` immediately (preserving existing `test_scroll_restoration.py` timing).
      - If `True` (one or more async `RouterView` swaps are pending): register `_router._on_view_swaps_settled(lambda: self._schedule(x, y, token=token))` so `_schedule` starts only after `_pending_view_swaps` returns to `0`, and abort stale `_schedule` callbacks inside `apply()` whenever `token != self._scroll_token`.
  - `Router._clone_for_request()` constructs a fresh `Router(...)`, initializing `_pending_view_swaps = 0` and `_post_swap_callbacks = []` cleanly for per-request SSR isolation.

## Risks / Trade-offs

- **[Nested `RouterView` inside a layout while outer `RouterView` is staging off-DOM]** → `_StagingParent._parent = outer_router_view` ensures `_count_router_view_ancestors()` returns the real depth (`1` for layout child, etc.). When the outer layout renders synchronously and its inner `RouterView._render()` renders an async leaf inside `_StagingParent`, both complete together before outer swap commits atomically. Add an explicit unit test covering nested `RouterView` staging.
- **[`TeleportElement` rendered inside a staged async component whose navigation is later cancelled]** → If a `Component` awaits `load_text()` first and builds elements only after `await`, cancelling during `load_text()` never creates `TeleportElement`. If a `Component` builds a `TeleportElement` in sync setup or a child boundary and awaits afterward, `new_component._remove_element(True, True)` on cancellation invokes `TeleportElement._remove_element()`, cleaning up any remote nodes. Add a unit test verifying cancelled off-DOM candidate cleanup.
- **[Caller interaction while old page stays visible during slow navigation]** → Links remain clickable; clicking another link immediately triggers a new navigation which increments `_navigation_generation`, cancels the previous `_inflight_task`, and stages the newly requested route without leaving stale callbacks. `router.current_match` and active link classes update right away so UI reflects user intent immediately.
- **[Multiple `RouterView` instances at the same depth]** → Since `_pending_view_swaps` is a reference counter on `Router`, `BrowserScrollManager` waits until all active views at all depths have finished committing before scheduling `scrollTo`.
