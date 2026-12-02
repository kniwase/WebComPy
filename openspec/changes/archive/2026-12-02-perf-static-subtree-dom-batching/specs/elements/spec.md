# Spec Delta

## MODIFIED Requirements

### Requirement: Rendering shall use a single unified code path in both environments

All element types SHALL use the same `render()` → `_get_node()` → `_init_node()` → `_create_node()` call chain regardless of environment. On the browser, `_create_node()` SHALL delegate to `BrowserDOMPort.create_element()` which returns a `BrowserDOMNode`. On the server, `_create_node()` SHALL delegate to `ServerDOMPort.create_element()` which returns a `VirtualDOMNode`. Subsequent operations (attribute setting, child appending, event listener registration) SHALL work through the `DOMNode` Protocol on both implementations; for an `Element` holding an unmaterialized static subtree, `_init_node()` MAY delegate node and descendant creation to the active `DOMPort._create_static_element()` hook and fall back to standard per-child creation whenever that hook returns `None` or after Python `_children` have been materialized.

#### Scenario: Rendering a div in the browser
- **WHEN** `element.render()` is called in the browser
- **THEN** `_create_node()` SHALL call `BrowserDOMPort.create_element("div")`
- **AND** return a `BrowserDOMNode` wrapping a real JS DOM element
- **AND** `_init_new_node()` SHALL set attributes and event listeners on the returned node

#### Scenario: Rendering a div on the server
- **WHEN** `element.render()` is called on the server
- **THEN** `_create_node()` SHALL call `ServerDOMPort.create_element("div")`
- **AND** return a `VirtualDOMNode` with `nodeName == "DIV"`
- **AND** `_init_new_node()` SHALL set attributes and event listeners on the returned node
- **AND** no exception SHALL be raised

#### Scenario: Static-subtree element falls back when port hook returns None
- **WHEN** an `Element` holds an unmaterialized static subtree and renders against a custom `DOMPort` whose `_create_static_element()` returns `None`
- **THEN** the element SHALL materialize its descendant child elements and render through the standard `_create_node()` and child-appending path
- **AND** the resulting DOM tree SHALL match the bulk-materialized structure

### Requirement: _patch_children() and _is_patchable() shall support node reuse across conditional branches

`_patch_children(old_children, new_children)` SHALL recursively compare old and new element lists by tag name, adopting matching DOM nodes and cleaning up unmatched old elements. Matched old elements are detached via `_detach_from_node()`; unmatched old elements are removed via `_remove_element()`. When repositioning nodes within the parent DOM, the DynamicElement's `_node_idx` SHALL be added as an offset so that children are placed at the correct global DOM position (accounting for any preceding sibling DOM nodes).

`_is_patchable(old, new)` SHALL return `True` when two elements share the same tag name (for `ElementBase`) or are both `TextElement` instances, EXCEPT when either `ElementBase` holds an unmaterialized static subtree: in that case `_is_patchable()` SHALL return `True` only when BOTH elements hold unmaterialized static subtrees with matching static-template identity, and `False` otherwise. `DynamicElement` pairs are never patchable. `Component` pairs are patchable when their root tag names match.

#### Scenario: Patching children with matching tag names
- **WHEN** `_patch_children()` compares old and new children with matching tag names
- **THEN** matching old elements SHALL be detached via `_detach_from_node()` and their nodes adopted by new elements
- **AND** only unadopted new children SHALL call `_render()`

#### Scenario: Patching children with unmatched elements
- **WHEN** `_patch_children()` finds old elements with no matching new element
- **THEN** unmatched old elements SHALL be removed via `_remove_element()`

#### Scenario: Checking patchability of two elements
- **WHEN** `_is_patchable(old, new)` is called on two `ElementBase` instances with the same tag name
- **THEN** it SHALL return `True`
- **WHEN** `_is_patchable(old, new)` is called on a `DynamicElement` pair
- **THEN** it SHALL return `False`

#### Scenario: Differing static subtrees with the same root tag are replaced rather than patched
- **WHEN** `_patch_children()` compares an old `<div class="a"><p>Old</p></div>` static-subtree element against a new `<div class="b"><span>New</span></div>` static-subtree element (or a regular dynamic `<div>`)
- **THEN** `_is_patchable(old, new)` SHALL return `False`
- **AND** the old DOM subtree SHALL be removed and the new subtree rendered via bulk creation without leaving stale interior DOM nodes

#### Scenario: Identical static subtrees reuse the adopted root node
- **WHEN** `_patch_children()` compares two unmaterialized static-subtree `Element`s sharing the same root tag and static template identity
- **THEN** `_is_patchable(old, new)` SHALL return `True`
- **AND** the existing DOM node SHALL be adopted and patched cleanly

#### Scenario: Repositioning children when DynamicElement has preceding siblings
- **WHEN** `_patch_children()` is called on a DynamicElement whose `_node_idx` is greater than 0 (i.e., there are sibling DOM nodes before the DynamicElement's content in the parent)
- **AND** a child element is repositioned via `_reposition_node()`
- **THEN** the child SHALL be placed at `DynamicElement._node_idx + local_child_index` in the parent DOM
- **AND** preceding sibling DOM nodes SHALL remain at their original positions

### Requirement: Adopted children of dynamic containers shall complete a hydration render

Every child of a hydrated dynamic container (`DynamicElement` subclasses: RouterView, ErrorBoundary, Switch, Repeat, Suspense, Transition, ClientOnly) SHALL complete a hydration render when its DOM node was adopted during `_hydrate_node()` (which marks it mounted). During hydration, the parent SHALL schedule the child's render through the `ASYNC_SCHEDULER_PORT_KEY` unless the adopted child is an already-mounted pure static-subtree `Element` (having an unmaterialized static subtree, no reactive attributes, no event handlers, and no `:ref` or `:bind`), in which case `_hydrate_node()` has already completed all adoption work and scheduling a no-op `_hydration_render` task MAY be omitted. For all scheduled children, the hydration render SHALL NOT skip children because they are mounted, mount operations SHALL be no-ops on adopted nodes, and all DOM writes SHALL remain diff-only, so the hydration render is visually neutral when server and client content match. Outside the initial hydration, the existing render-skip semantics for mounted children SHALL be preserved.

#### Scenario: Hydration render is visually neutral for matching content
- **WHEN** a dynamic container's adopted children complete their hydration render after SSR with matching content
- **THEN** no DOM node REMOVAL or insertion SHALL occur as a result of the hydration render
- **AND** the element's reactive registrations (signal callbacks, key maps, rendered-branch state) SHALL be established

#### Scenario: Adopted pure static-subtree Element skips redundant hydration render scheduling
- **WHEN** `DynamicElement._hydrate_node()` adopts a pure static-subtree `Element` (`_mounted is True` and no reactive attributes, events, `:ref`, or `:bind`)
- **THEN** `DynamicElement._hydrate_node()` MAY omit scheduling an async `_hydration_render` task for that child
- **AND** the adopted DOM subtree SHALL remain intact with zero mismatch records and zero excess DOM operations

#### Scenario: Reactive behavior works after adopting a hydrated switch
- **WHEN** a `Switch` branch was adopted from prerendered DOM inside a hydrated dynamic container
- **AND** a user interaction flips the switch condition after hydration completes
- **THEN** the DOM SHALL update to the new branch
- **AND** the adopted branch's DOM nodes SHALL be reused when the branch structure matches (patching), preserving node identity

#### Scenario: Adopted switch branch containing a dynamic element stays wired
- **WHEN** the adopted branch of a hydrated `Switch` contains a dynamic element (e.g., a `Repeat` over a transferred list)
- **THEN** the branch subtree SHALL complete exactly one hydration render (the scheduled hydration-render wrappers SHALL NOT be cancelled by the unchanged-branch first refresh)
- **AND** the nested dynamic element's reactive wiring SHALL be established (e.g., list mutations update the DOM after hydration)

#### Scenario: Refresh outside hydration keeps mounted-skip behavior
- **WHEN** a dynamic container refreshes after hydration (signal-triggered refresh)
- **THEN** mounted children SHALL NOT be re-rendered merely because they are mounted (existing refresh semantics SHALL be preserved)

## ADDED Requirements

### Requirement: Hybrid static-subtree Elements shall materialize DOM in bulk while lazily expanding Python children on inspection

An `Element` configured with an unmaterialized static subtree SHALL retain `_node_count == 1` and SHALL defer creating Python child `Element` / `TextElement` / `NewLine` objects unless child elements are explicitly accessed or mutated via `_children` or child-list operations (`_append_child`, `_insert_child`, `_pop_child`, `_init_children`). During `_render()`, an unmaterialized static-subtree `Element` SHALL materialize its DOM node and descendants via `DOMPort._create_static_element()` without invoking `_children_length`-based excess-child trimming on its unmaterialized descendants, while applying the owning component's scoped-CSS `webcompy-cid-{id}` attribute to all descendant HTML elements except `<br>`. During `_hydrate_node()`, an unmaterialized static-subtree `Element` SHALL verify and adopt only its root DOM node in $O(1)$ without running `_normalize_hydration_text_runs` or creating/walking descendant elements.

#### Scenario: Bulk DOM creation renders descendants without Python child allocation or trimming
- **WHEN** an `Element` holding an unmaterialized static subtree renders via `_render()`
- **THEN** DOM child nodes SHALL be produced in bulk via `DOMPort._create_static_element()` without creating intermediate Python child element objects
- **AND** rendered descendant nodes SHALL NOT be deleted by `_children_length` excess-node trimming
- **AND** all non-`<br>` descendant HTML elements inside a scoped component SHALL carry `webcompy-cid-{id}`

#### Scenario: Root-only $O(1)$ hydration adoption skips descendant traversal
- **WHEN** `_hydrate_node()` runs on an unmaterialized static-subtree `Element` whose root tag matches a prerendered DOM node
- **THEN** the root node SHALL be adopted and marked `__webcompy_node__ = True` with diff-only root attribute updates
- **AND** descendant DOM nodes SHALL be preserved intact without per-child Python hydration walks or text-run normalization

#### Scenario: Inspecting or mutating `_children` lazily materializes Python children
- **WHEN** code reads `element._children` or mutates children (`_append_child`, `_insert_child`, `_pop_child`, `_init_children`) on an unmaterialized static-subtree `Element` (either before or after mounting)
- **THEN** the full Python `Element` / `TextElement` / `NewLine` child subtree SHALL be expanded once and returned/mutated transparently
- **AND** if already mounted in the DOM, existing DOM child nodes SHALL be adopted by the expanded Python children so subsequent renders and cleanups remain consistent
