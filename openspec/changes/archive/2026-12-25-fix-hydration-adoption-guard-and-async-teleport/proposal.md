# Proposal: Guard Hydration Node Adoption and Adopt Async Teleport Anchors

## Why

Two hydration bugs surface on the production documentation site and any SSR/SSG application using sibling dynamic containers or `async def` components with `Teleport`:

1. **Already-adopted prerendered sibling nodes can be re-adopted**: All six hydration adoption checks verify `__webcompy_prerendered_node__` and tag/node matching, but never verify that `__webcompy_node__` is still falsy. When an earlier sibling `SwitchElement` transitions from empty (`None`) to an element after hydration, its new node inspects the DOM index currently occupied by an already-adopted prerendered sibling and steals that DOM node instead of inserting a fresh one.
2. **Teleports inside `async def` components skip anchor adoption and SSR block claiming**: Because async component subtrees resolve after the initial synchronous hydration walk, their `TeleportElement` instances execute `_render()` directly without `_hydrate_node()` ever running. As a result, they create fresh comment anchors (triggering excess `node-count` hydration mismatch warnings) and leave SSR `<!--wc-teleport-block:...-->` blocks unconsumed in `document.body`.

Fixing both together makes SSR/SSG hydration reliable and warning-free across the docs pager and overlay pages without changing any public APIs or clearing SSR-origin node markers.

## What Changes

- **Guard all six hydration adoption checks against already-adopted nodes (`REQ-ELEM-047`, `TEST-ELEM-047`)**
  - Add a shared `_is_unclaimed_prerendered(node)` helper in `packages/webcompy/src/webcompy/elements/types/_abstract.py` that returns `bool(getattr(node, "__webcompy_prerendered_node__", False)) and not bool(getattr(node, "__webcompy_node__", False))`.
  - Apply it at all six adoption checks across `_abstract.py` (`ElementAbstract._hydrate_node`), `_element.py` (`ElementBase._init_node`), `_text.py` (`NewLine._init_node`, `TextElement._init_node`, `RawHTMLElement._init_node`), and `_teleport.py` (`TeleportElement._hydrate_node`), preserving `__webcompy_prerendered_node__` as the SSR-origin marker.
- **Adopt prerendered anchors and claim SSR blocks for Teleports inside async components (`REQ-TELEPORT-012`, `TEST-TELEPORT-012`)**
  - Add `_try_adopt_prerendered_anchor()` on `TeleportElement` (`packages/webcompy/src/webcompy/elements/types/_teleport.py`) and invoke it during `_init_node()` and `_render()` before target resolution when `is_live_client()` is true.
  - When an unclaimed prerendered `<!--webcompy-teleport-anchor-->` comment is found at the logical index, adopt it and run `_early_claim_ssr_block()` so SSR-emitted blocks are claimed and removed cleanly without duplicate target content or `node-count` warnings.
- **Acceptance and browser E2E regression coverage**
  - Add `@pytest.mark.spec("TEST-ELEM-047")` and `@pytest.mark.spec("TEST-TELEPORT-012")` acceptance tests plus E2E assertions covering the first-page docs pager transition and warning-free overlay hydration.

## Behavior Boundaries Affected

- `contract`: Hydration adoption skips nodes already marked as framework-owned (`__webcompy_node__`), and Teleports resolving inside async components adopt unclaimed prerendered anchors and claim SSR blocks during live client rendering.
- `end-user`: Navigating from a hydrated first docs page (`/documents/getting-started/what-is-webcompy`) to `/documents/getting-started/why-webcompy` preserves both `.docs-pager-prev` and `.docs-pager-next`, and `/documents/basic/overlay` hydrates with zero `Hydration mismatches detected` warnings and zero leftover `<!--wc-teleport-block:...-->` comments.

## Known Issues Addressed

- **First-page docs pager `.docs-pager-next` disappearance**: Directly loading `/documents/getting-started/what-is-webcompy` (where `prev_view` is `None` and `next_view` adopts `<div class="docs-pager-next">`) and clicking Next to `why-webcompy` caused `prev_view` to re-adopt `.docs-pager-next` at index `0`, removing the Next link.
- **Overlay page hydration mismatch warnings (4 `node-count` warnings)**: On `/documents/basic/overlay`, async `OverlayPage` renders 4 Teleport-backed overlays (`Modal`, `Drawer`, `Dropdown`, `ToastHost`) whose Teleports missed `_hydrate_node()`, creating fresh anchors beside prerendered anchors and leaving SSR `<!--wc-teleport-block:...-->` blocks unconsumed.

## Non-goals

- Clearing `__webcompy_prerendered_node__` on adoption (Option A retains it as the SSR-origin marker, preserving existing `DOMNode` documentation and `tests/unit/test_teleport.py` assertions).
- Altering synchronous Teleport SSR emission ordering or `_patch_children` direct node handoff semantics.
- Introducing any public API, CLI, configuration, or runtime TypeScript changes.

## Capabilities

### Modified Capabilities

- `elements` (`REQ-ELEM-047`)
- `elements-testing` (`TEST-ELEM-047`)
- `teleport` (`REQ-TELEPORT-012`)
- `teleport-testing` (`TEST-TELEPORT-012`)
