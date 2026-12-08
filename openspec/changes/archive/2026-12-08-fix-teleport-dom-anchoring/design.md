# Design: fix-teleport-dom-anchoring

## Context

See `proposal.md` for motivation and root-cause summary.

In browser runtimes after SSR/SSG (`prerender=True`), `TeleportElement` coordinates two lifecycles against external containers such as `<body>`:
1. Synchronous hydration (`_hydrate_node` → `_early_claim_ssr_block`), which claims SSR block markers before host elements like `#__webcompy_data__` and `#webcompy-loading` are removed from `<body>`.
2. Deferred/interactive rendering (`_render` and reactive refreshes inside `Transition`, `Switch`, `Repeat`, `Fragment`, `Suspense`, `ErrorBoundary`), which mounts, updates, and removes child nodes inside the remote target after host-DOM mutations have already shifted `<body>.childNodes` indices.

The current implementation breaks under real PyScript/Pyodide pages because:
- `_TeleportTargetRegistry` (`_registrations`, `_slots`) keys by `id(target)` and DOM ownership helpers compare nodes via `is` / `is not`, which fails when Pyodide returns distinct `JsProxy` instances for repeated queries of the same DOM node.
- `_BlockSlot` caches a static integer `base` captured before `#webcompy-loading` and `#__webcompy_data__` are removed, and `_claimed_anchor` captures only the single immediately following sibling (which may itself be removed, e.g., `#__webcompy_data__`).
- Dynamic containers and `_mount_node` do not re-synchronize with live target DOM positions before mounting/refreshing, and `_get_existing_node()` probes `target.childNodes[_node_idx]` and lets `_init_node()` delete host nodes such as `<script type="py" config="...">`.

## Goals / Non-Goals

**Goals:**
- Unify target registration and DOM node matching across distinct `JsProxy` wrappers using structural equality (`==`).
- Maintain shared-target ordering and live insertion offsets purely from live DOM references (mounted child nodes and captured stable sibling anchors), with zero persistent synthetic comment markers.
- Guarantee that no element mounting into a remote Teleport target ever inspects, adopts, coalesces, or deletes foreign host-owned DOM nodes.
- Preserve existing inline-fallback semantics unchanged when a Teleport target is missing.

**Non-Goals:**
- See `proposal.md` Non-goals (node-preserving hydration adoption, same-target Teleport nesting, persistent marker injection, multi-app shared-target guarantees, `docs_app` application edits).

## Decisions

### D1: Proxy-safe DOM node equality helper (`_teleport.py`)

Introduce two small internal helpers in `webcompy/elements/types/_teleport.py`:
- `_same_dom_node(a: DOMNode | None, b: DOMNode | None) -> bool`: returns `False` if `not a or not b` (covering `None` and falsy Pyodide `JsNull` wrappers), `True` if `a is b`, and `bool(a == b)` otherwise.
- `_index_of_child(children: list[DOMNode], target_child: DOMNode) -> int | None`: finds the current index of `target_child` using `_same_dom_node`.

Update `_TeleportTargetRegistry` to match target entries via `_same_dom_node(entry.target, target)` instead of keying dicts by `id(target)` (avoiding reliance on Python object identity or `JsProxy` hash stability). Replace every `is` / `is not` comparison against DOM nodes in `_mounted_direct_count` and `TeleportElement._render` with `_same_dom_node`.

*Alternatives*: Hashing `target` or stamping custom expandos onto `<body>` (`__webcompy_target_id__`). Rejected: expando properties on host/document nodes mutate third-party DOM and break with mocked `DOMNode`s lacking arbitrary attribute assignment, while a short per-target entry list with `_same_dom_node` is trivial (typically 1–2 targets per app) and port-agnostic.

### D2: Live DOM-node-anchored shared-target bookkeeping (`_teleport.py`)

Replace static numeric `_BlockSlot.base` assumptions with live DOM resolution:
1. **Multi-anchor SSR claim capture**: When `_early_claim_ssr_block` removes a claimed SSR block (`slot..end`), record:
   - `following_anchors: list[DOMNode]` — all remaining non-marker sibling nodes following the unclaimed block regions at claim time (skipping enclosed `wc-teleport-block*` spans), so removal of `#__webcompy_data__` automatically falls back to the next attached host sibling (`#text`, `<script type="py">`, etc.).
   - `preceding_anchor: DOMNode | None` — the immediate non-marker sibling node preceding `slot` (walking backward past any marker comments), providing a stable lower-bound anchor (e.g., `#webcompy-app`) even if all following host nodes are later replaced or removed.
2. **Live slot calculation in `_re_index_shared_target()`**:
   Guard against re-entrant re-indexing for the same target using a per-target active list (`_reindexing_targets` matched via `_same_dom_node` inside `try ... finally`) so nested/inline fallback paths cannot recurse into an active target re-index.
   Snapshot `child_nodes = [target.childNodes[i] for i in range(target.childNodes.length)]` once per re-index pass to minimize JS-bridge crossings. For each registered Teleport in order:
   - Collect its direct mounted DOM nodes currently present in `target` (using `_same_dom_node(node.parentNode, target)`) and find their first/last indices in `child_nodes`.
   - When mounted nodes exist, anchor the Teleport at `[first_idx, max_idx + 1]` and update its children's `_node_idx` sequentially from `first_idx`. Using the Teleport's own live first node guarantees preceding external additions/removals (`#webcompy-loading`) shift the tracked slot automatically, and trailing/between-block external nodes are never absorbed.
   - When a registered Teleport currently has no mounted nodes (e.g., a closed `Modal`, empty `Repeat`, or pending async subtree), compute:
     - `preceding_end`: end index (`max_idx + 1`) of the nearest preceding mounted Teleport in registry order, if any;
     - `following_start`: start index (`first_idx`) of the nearest following mounted Teleport in registry order, if any;
     - `anchor_idx`: index of the first still-attached node in `following_anchors`, or `index(preceding_anchor) + 1` if `preceding_anchor` is still attached in `child_nodes`, or `None`.
     Then resolve its insertion slot `base` as:
     1. If `anchor_idx is not None`, start with `base = anchor_idx`, clamp forward past `preceding_end` (`max(base, preceding_end)` if present), and clamp backward before `following_start` (`min(base, following_start)` if present) — preserving the SSR slot relative to interleaved external host nodes while keeping sibling Teleports ordered;
     2. Otherwise, `preceding_end` if present;
     3. Otherwise, `following_start` if present;
     4. Otherwise, `len(child_nodes)`.
   - On first client-only mount (without captured anchors), `anchor_idx` is `None`, so resolution uses `preceding_end` when a preceding Teleport is mounted, `following_start` when a following Teleport is mounted, or `len(child_nodes)` otherwise (preserving append-by-default under pre-populated `<body>` targets).

*Alternatives*: Appending permanent invisible `#comment` boundary anchors inside `<body>`. Rejected: violates clean-DOM expectations in existing unit and E2E tests (`test_ssr_emitted_block_consumed_without_duplication_after_boot`, `test_shared_target_hydration_preserves_mount_order_before_payload`) and is unnecessary when live child nodes plus captured SSR sibling anchors already provide exact bounds.

### D3: Foreign target-node protection & pre-mount synchronization (`_abstract.py`, `_dynamic.py`, `_teleport.py`, `_switch.py`, `_repeat.py`, `_transition.py`, `_suspense.py`, `_error_boundary.py`)

1. **Remote-target ownership property**:
   - Add `_is_remote_teleport_target -> bool` (`False` by default) on `ElementAbstract`.
   - Override on `TeleportElement` to return `not self._inline and self._target_node is not None`.
   - Override on `DynamicElement` to delegate to `self._parent._is_remote_teleport_target` (guarded when `_parent` is unbound). Node-owning `ElementBase` / `Component` keep `False`, scoping protection precisely to nodes whose immediate DOM container is the external Teleport target even through nested `Transition`, `Switch`, `Repeat`, `Fragment`, `Suspense`, `ClientOnly`, or `ErrorBoundary` wrappers.
2. **Guard `_get_existing_node()` and `_hydrate_node()`**:
   - In `ElementAbstract._get_existing_node()`, return `None` immediately when `getattr(self._parent, "_is_remote_teleport_target", False)` is `True`. Every concrete leaf/element class (`ElementBase._init_node`, `TextElement._init_node`, `NewLine._init_node`, `RawHTMLElement._init_node`, `Component`) already calls `_get_existing_node()`, so this prevents any element mounting directly under a remote Teleport target from adopting or mismatch-removing foreign nodes in `target` (e.g., `<script type="py" config="...">`).
   - Remove the obsolete single-node `__webcompy_teleport_slot_boundary__` expando from `_teleport.py` and `_abstract.py` (keep `_is_teleport_block_marker` in `_element.py` untouched as harmless defense-in-depth).
   - In `DynamicElement._hydrate_node()`, skip `_normalize_hydration_text_runs(...)` when `self._is_remote_teleport_target` is `True` so host `#text` siblings in `target` are never coalesced, split, or flagged as mismatches.
3. **Pre-mount & pre-refresh live synchronization**:
   - Add `_sync_remote_teleport_target() -> None` on `ElementAbstract` (no-op), forwarded through `DynamicElement` when `_is_remote_teleport_target` is `True`, and calling `self._re_index_shared_target()` on a remote `TeleportElement`.
   - Invoke `_sync_remote_teleport_target()` before DOM index reads in `ElementAbstract._mount_node()`, and before resolving branch/list/async insertion indices in `DynamicElement._render()`, `TransitionElement._refresh_pass()`, `SwitchElement._refresh()`, `RepeatElement._refresh()`, `SuspenseElement._browser_resolve()`, `SuspenseElement._handle_error()`, and `ErrorBoundaryElement._swap_children()`.
   - Update `RepeatElement._reconcile_children()` (`ref_node != node` instead of `is not node`) so `JsProxy` wrapper non-identity does not trigger redundant `insertBefore` calls on already-aligned nodes.

### D4: Edge-case matrix

| Case | Outcome |
|---|---|
| SSR `Dropdown` + empty SSR `Modal` + `#webcompy-loading` removed → `/` opens `Modal` | `_sync_remote_teleport_target` updates `Modal` index to live end of `Dropdown`; `_get_existing_node` returns `None`; `Modal` inserts before `<script type="py">` |
| Distinct `JsProxy` wrappers on `query_selector` / `parentNode` / `childNodes` | `_same_dom_node` matches wrappers cleanly; shared target ledger and `_mounted_direct_count` stay accurate |
| Empty Teleport `A` ahead of mounted Teleport `B`, then `A` resolves/opens | `A` resolves slot from `first_idx(B)` and inserts ahead of `B` |
| External DOM insertion before `A`, removal between `A` & `B`, or append after `B` | `A` and `B` re-anchor against live DOM positions without absorbing external nodes |
| Missing target (`_inline=True`) | `_is_remote_teleport_target` is `False`; normal in-tree probing, re-indexing, and normalization apply unchanged |
| Dynamic container (`Transition`/`Switch`/`Repeat`) with multi-child `Teleport` | Synchronizes before mount and after updates so sequential child indices remain monotonic |

## Risks / Trade-offs

- **DOM node equality semantics on custom test doubles**: `FakeDOMNode` relies on Python identity (`object.__eq__`), matching `a is b`, while Pyodide `JsProxy` implements `==` for underlying JS reference equality. → Keep `a is b or bool(a == b)` cleanly guarded and cover both wrapper non-identity unit tests and real PyScript browser tests in `tests/browser/test_teleport_browser.py`.
- **Single-pass `childNodes` scan overhead**: Scanning `target.childNodes` during `_re_index_shared_target()` scales linearly with direct children of `target` (typically small on `<body>`). → Perform a single snapshot loop per sync and only run when `Teleport` mounts or updates.
- **Migration Plan**: Standard framework fix release; no breaking API changes and clean revertability.
