# Design: Guard Hydration Node Adoption and Adopt Async Teleport Anchors

## Context

See `proposal.md` — **Why** and **Known Issues Addressed**.

Under Direct Pyodide hydration:
- `RootComponent._mark_as_prerendered()` marks every initial SSR/SSG DOM node with `__webcompy_prerendered_node__ = True`. On `FakeDOMNode`, setting `__webcompy_prerendered_node__ = True` also initializes `_webcompy_node = False`, and every adoption path sets `node.__webcompy_node__ = True`.
- All six adoption checks currently inspect `getattr(node, "__webcompy_prerendered_node__", False)` without checking `not bool(getattr(node, "__webcompy_node__", False))`:
  1. `packages/webcompy/src/webcompy/elements/types/_abstract.py` (`ElementAbstract._hydrate_node`)
  2. `packages/webcompy/src/webcompy/elements/types/_element.py` (`ElementBase._init_node`)
  3. `packages/webcompy/src/webcompy/elements/types/_text.py` (`NewLine._init_node`)
  4. `packages/webcompy/src/webcompy/elements/types/_text.py` (`TextElement._init_node`)
  5. `packages/webcompy/src/webcompy/elements/types/_text.py` (`RawHTMLElement._init_node`)
  6. `packages/webcompy/src/webcompy/elements/types/_teleport.py` (`TeleportElement._hydrate_node`)
- In `DocsLayout`, `prev_view` (`None` on `/documents/getting-started/what-is-webcompy`) and `next_view` (adopting `<div class="docs-pager-next">` at child index `0`) sit as adjacent `SwitchElement` siblings. On navigation to `why-webcompy`, `prev_view` transitions `None -> <div>` at index `0`, hits `ElementBase._init_node()`, sees `__webcompy_prerendered_node__ == True` on `.docs-pager-next`, and re-adopts it instead of inserting a fresh `.docs-pager-prev`.
- In `OverlayPage` (an `async def` component), child `TeleportElement` instances (`Modal`, `Drawer`, `Dropdown`, `ToastHost`) are not created until `await self._pending_async_template` resolves — after the root's synchronous `_hydrate_node()` pass completes. When they run `_render()`, `_hydrate_node()` was never called, so `_init_node()` unconditionally creates a fresh `<!--webcompy-teleport-anchor-->` comment and never calls `_early_claim_ssr_block()`. That yields 4 `node-count` hydration mismatch warnings (one per overlay host container) and leaves `<!--wc-teleport-block:...-->` comments unconsumed in `document.body`.

## Goals / Non-Goals

**Goals:**
- Prevent any adoption check from re-adopting or removing a prerendered node already marked `__webcompy_node__ = True`.
- Allow non-inline `TeleportElement` instances resolving inside `async def` components during live client rendering to adopt unclaimed prerendered anchor comments and claim their SSR-emitted blocks before rendering children.
- Preserve `__webcompy_prerendered_node__` as the SSR-origin marker so existing `DOMNode` contracts and unit test assertions remain untouched.

**Non-Goals:**
- Clearing `__webcompy_prerendered_node__` during `_adopt_node()`.
- Changing synchronous `Teleport` SSR block emission ordering, `_patch_children` node handoff, or public APIs.

## Decisions

### 1. Shared `_is_unclaimed_prerendered(node)` Helper (Option A)

Add a module-level helper in `packages/webcompy/src/webcompy/elements/types/_abstract.py`:

```python
def _is_unclaimed_prerendered(node: DOMNode) -> bool:
    return bool(getattr(node, "__webcompy_prerendered_node__", False)) and not bool(
        getattr(node, "__webcompy_node__", False)
    )
```

Use `_is_unclaimed_prerendered(node)` at all six adoption checks (`_abstract.py`, `_element.py`, `_text.py` × 3, and `_teleport.py`).

- **Why Option A over Option B (clearing `__webcompy_prerendered_node__ = False` on adoption)**:
  - `DOMNode` (`packages/webcompy/src/webcompy/ports/_dom.py`) documents `__webcompy_prerendered_node__` as the marker identifying nodes adopted from SSR/SSG markup, and existing tests in `tests/unit/test_teleport.py` explicitly assert it remains `True` after adoption.
  - Checking `not __webcompy_node__` reuses the existing ownership flag already set by every `_adopt_node()` and `_init_new_node()` implementation and matches the `elif not getattr(existing_node, "__webcompy_node__", False):` guard directly beneath each check.
- **Unclaimed node verification**:
  - `RootComponent._mark_as_prerendered()` sets `__webcompy_prerendered_node__ = True` on SSR nodes without setting `__webcompy_node__ = True` (only `#webcompy-app` root itself is marked `__webcompy_node__ = True`).
  - `_materialize_empty_run()` and `_normalize_text_run()` in `_base.py` create/split unclaimed prerendered text nodes leaving `__webcompy_node__` falsy — except in `VirtualDOMNode`, where `VirtualDOMNode.__init__` defaults `_webcompy_node = True` (`FakeDOMNode.__setattr__` resets `_webcompy_node = False` when `__webcompy_prerendered_node__ = True` is assigned). Real browser DOM nodes have `__webcompy_node__` undefined (falsy) until claimed.

### 2. `TeleportElement._try_adopt_prerendered_anchor()` for Async Component Resolution

Add `_try_adopt_prerendered_anchor(self) -> DOMNode | None` on `TeleportElement` (`packages/webcompy/src/webcompy/elements/types/_teleport.py`):
- Guard behind `is_live_client()`.
- Inspect `existing = self._get_existing_node()`; if `existing is not None and _is_unclaimed_prerendered(existing) and self._node_matches_existing(existing)`:
  - Call `self._adopt_node(existing)`.
  - Return `existing`.
- Otherwise return `None`.

Call sites:
- In `TeleportElement._render()` (when `is_live_client()` is true and `self._node_cache is None`):
  - Before `self._resolve_target()`, attempt `adopted = self._try_adopt_prerendered_anchor()`.
  - If an unclaimed prerendered anchor is adopted, call `self._early_claim_ssr_block()` (which resolves `target`, registers in `_TeleportTargetRegistry`, reserves the ordinal, claims and removes the SSR block markers/content, and captures live anchors) before rendering children.
- In `TeleportElement._init_node()`:
  - Check `self._try_adopt_prerendered_anchor()` first (returning the adopted anchor when present) before falling back to `self._create_node()`, without eagerly creating a comment anchor on fresh or inline mounts.

- **Alternative rejected**: Calling `_hydrate_node()` unconditionally inside `Component._render()` when an async template resolves. That would risk re-hydrating already-mounted sibling branches or double-scheduling render tasks on post-hydration client-side navigation where no SSR markup exists. Scoping anchor adoption + block claiming directly to `TeleportElement` keeps the change minimal and self-contained.

## Risks / Trade-offs

- **Risk: SSR block ordinal drift when an async-component Teleport resolves alongside synchronous Teleports** → Mitigation: In `OverlayPage`, synchronous `DocsNavbar` `Dropdown` (`ordinal 0`) completes `_hydrate_node()` and calls `_early_claim_ssr_block()` before async `OverlayPage` resolves (`ordinals 1..4`). Calling `_early_claim_ssr_block()` immediately upon anchor adoption claims blocks in the same resolution order; acceptance tests in `TEST-TELEPORT-012` will exercise both empty and non-empty blocks alongside an already-claimed earlier ordinal, and live SSR/SSG browser verification on `/documents/basic/overlay` will confirm zero leftover `<!--wc-teleport-block:...-->` comments and zero `node-count` warnings.
- **Risk: Real browser DOM vs `FakeDOMNode` flag defaults** → Mitigation: Verify both unit/acceptance tests (via `FakeDOMNode`) and real Direct Pyodide browser probes + `docs-documents` E2E + live SSR/SSG Playwright checks.
