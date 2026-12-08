# Proposal

## Why

Opening an overlay that teleports to `document.body` (such as `DocsSearch` `Modal` in `docs_app`) deletes `<script type="py" config="...">` from `document.body` in production, SSR, and static builds. Subsequent SPA navigations to demo pages then fail with `Wheel URL not found.` in `docs_app/static/_demos/standard.html`, and any WebComPy application using `webcompy.worker` after opening a `Modal` loses the same config tag used by `BrowserWorkerPort`.

Four defects introduced around SSR Teleport block emission cause this failure:
1. `_TeleportTargetRegistry`, `_mounted_direct_count`, and `TeleportElement._render` compare `DOMNode` instances using `id(target)` dictionary keys and `is` / `is not`, which fails in Pyodide/PyScript because each DOM access returns a distinct `JsProxy` wrapper.
2. Shared-target slot bookkeeping stores a stale integer `_BlockSlot.base` captured during hydration (while `#webcompy-loading` and `#__webcompy_data__` are still in `<body>`), shifting `<script type="py" config="...">` into the stale slot index when `#webcompy-loading` is later removed.
3. Dynamic containers and elements mounting inside a remote Teleport target (`Transition`, `Switch`, `Repeat`, `ElementAbstract._mount_node`) mount using that stale `_node_idx` without re-synchronizing against live target positions.
4. Elements mounting under a remote Teleport target probe `target.childNodes[_node_idx]` via `ElementAbstract._get_existing_node()` and delete non-WebComPy host nodes via `existing_node.remove()` in `ElementBase._init_node()`, `TextElement._init_node()`, and `NewLine._init_node()` (only a single following sibling node was shielded by `__webcompy_teleport_slot_boundary__`).

## What Changes

- **Proxy-safe DOM node identity matching (`_teleport.py`)**: Replace `id(target)` dictionary keys and `is` / `is not` `DOMNode` comparisons in `_TeleportTargetRegistry`, `_mounted_direct_count`, and `TeleportElement._render` with structural value equivalence (`_same_dom_node`) so distinct `JsProxy` wrappers referring to the same underlying DOM node are unified and accurately located.
- **Live DOM-node-anchored shared-target bookkeeping (`_teleport.py`)**: Replace stale integer slot offsets with live DOM positioning computed on demand from registered teleports' mounted direct nodes and captured stable sibling anchors (remaining non-marker following siblings and immediate preceding non-marker sibling), removing the single-node `__webcompy_teleport_slot_boundary__` flag without inserting persistent comment markers into targets.
- **Foreign target-node preservation & pre-mount re-synchronization (`_abstract.py`, `_dynamic.py`, `_teleport.py`, `_switch.py`, `_repeat.py`, `_transition.py`, `_suspense.py`, `_error_boundary.py`)**: Expose remote-target ownership through `DynamicElement` wrappers so `ElementAbstract._get_existing_node()` returns `None` for any element mounting directly under a remote Teleport target (preventing mismatch removal of host-owned nodes), skip target text-run normalization inside `DynamicElement._hydrate_node()` for remote targets, and re-synchronize live target slot indices before mounting and dynamic container refreshes.
- **Regression test coverage (`tests/`, `tests/browser/`, `e2e/`)**: Add unit tests (SSR claim + `#webcompy-loading` removal + empty `Modal`/`Transition` open, distinct proxy wrappers, foreign host-node preservation across element subclasses, and preceding/trailing external target mutations), a PyScript browser unit test, and core + docs E2E regression tests covering search-modal-to-demo navigation in both `prod` and `static` modes.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `teleport`: Require live DOM-node-anchored shared-target bookkeeping invariant across external additions/removals (preceding, between-block, and trailing nodes), proxy-safe DOM node equality for target registry and child matching, pre-mount index synchronization, and preservation of host-owned DOM nodes under remote Teleport targets.

## Known Issues Addressed

- **Tracked issues**: None of the open items listed under `openspec/config.yaml` Known Issues (`ReactiveList`/`ReactiveDict` element-level reactivity, MD5 component IDs, general VDOM diffing, `BrowserHistoryPort.__del__`, per-API Web probing, and module-level app fallbacks) are addressed by this change.
- **Pre-existing regression resolved**: Eliminates the production/SSR/SSG bug from SSR Teleport block emission (`9c9a799`) where opening an initially empty `Teleport(to="body")` (`Modal`) after `#webcompy-loading` removal deletes `<script type="py" config="...">`.

## Non-goals

- Adopting server-emitted Teleport child nodes during hydration instead of claim-remove-regenerate.
- Supporting nested `Teleport` elements targeting the same container as an ancestor `Teleport`.
- Appending persistent tracking comment nodes inside `<body>` or other shared targets after hydration claim.
- Multi-app shared-target slot coordination (`asgi-embed` secondary apps remain outside shared-target ordering guarantees).
- Modifying `docs_app` application source code (`DocsSearch`, `DocsNavbar`, or `standard.html`); changes in `docs_app/` are out of scope aside from E2E verification under `e2e/docs/`.

## Impact

- **Core framework (`packages/webcompy/src/webcompy/elements/types/`)**: `_teleport.py`, `_abstract.py`, `_dynamic.py`, `_switch.py`, `_repeat.py`, `_transition.py`, `_suspense.py`, `_error_boundary.py`.
- **Tests**: Unit tests in `tests/test_teleport.py`, browser runtime tests in `tests/browser/test_teleport_browser.py`, core E2E tests in `e2e/core/test_teleport.py` and `e2e/core/test_overlay.py`, and docs E2E tests in `e2e/docs/test_documents.py` and `e2e/docs/test_demo_navigation.py`.
- **Documentation & Governance**: Review `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and run `check-doc-spec-refs.py`, `check-docstrings.py`, and `check_llms_docs.py`.
