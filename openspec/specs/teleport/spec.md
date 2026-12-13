# Teleport

## Purpose

WebComPy provides a `Teleport` element for relocating a subtree of DOM nodes to a different container in the document (for example `body`), which enables modals, dropdowns, and menus that must escape ancestor CSS contexts (overflow clipping, stacking contexts). Teleport renders a single static anchor placeholder at its logical position in the element tree, mounts the children under the resolved target node, preserves the full node identity of the relocated subtree, and cooperates with server-side rendering and hydration so the anchor slot survives HTML parsing.

## Requirements

### Requirement: Teleport shall render children under the resolved target node

`Teleport({"to": "<selector>"}, *children)` SHALL be a public element exported from `webcompy.elements`. At mount time it SHALL resolve the target node via the `DOMPort` `query_selector` with the `to` selector, and its children SHALL be mounted under the target node instead of under the Teleport's logical parent. The `to` value SHALL be a static string; reactive targets are not supported. Teleported children SHALL retain their component attribution (scoped-style attributes), reactive bindings, and event handlers after relocation, because relocation moves the DOM nodes themselves.

#### Scenario: Modal content renders under body

- **WHEN** a component renders `Teleport({"to": "body"}, modal_element)` inside a page component
- **THEN** the modal's DOM node SHALL be a child of `<body>` in the rendered document
- **AND** the modal SHALL NOT be a DOM descendant of the page component's root node

#### Scenario: Reactive updates apply at the target

- **WHEN** a teleported child contains reactive content (e.g. a text interpolation bound to a Signal) and the Signal changes
- **THEN** the update SHALL be applied to the DOM node under the target container
- **AND** no duplicate node SHALL appear at the logical position

#### Scenario: Scoped styles and event handlers survive relocation

- **WHEN** a teleported element has scoped styles and an event handler
- **THEN** its scoped-style attribute SHALL remain on the relocated node so document-global scoped style rules still match
- **AND** the event handler SHALL fire when the relocated node is interacted with

### Requirement: Teleport shall occupy exactly one static anchor node at its logical position

The Teleport element SHALL contribute exactly one DOM node — a placeholder — at its logical position in the element tree, and SHALL report a node count of one regardless of how many nodes its teleported subtree contains or how that count changes over time. The placeholder SHALL be a comment node whose data is `webcompy-teleport-anchor` in both the server-rendered output and the browser-created anchor, so that the anchor slot survives HTML parsing without creating a layout box. Sibling node-index accounting SHALL therefore remain stable across any change inside the teleported subtree (conditional children, repeated children, async children).

#### Scenario: Sibling indices are stable while teleported content changes

- **WHEN** an element tree contains a text node, a Teleport, and another text node in sequence, and the teleported subtree gains or loses nodes
- **THEN** the trailing text node SHALL remain at its correct position among the logical parent's child nodes
- **AND** no re-indexing error or node drift SHALL occur at the logical position

#### Scenario: Anchor is a placeholder, not rendered content

- **WHEN** a Teleport with children is mounted
- **THEN** the node at the logical position SHALL be a comment node with data `webcompy-teleport-anchor`
- **AND** the anchor SHALL introduce no rendered content or text into the document
- **AND** the teleported children SHALL exist only under the target container

### Requirement: Server-side rendering shall emit teleported children at the resolved target by default

During server-side rendering and static generation, a Teleport SHALL render its children's content under the resolved target node unless explicitly opted out via `"ssr": False` in its props. Emission SHALL occur after the application tree and document scaffold have fully rendered and pending async work has settled: the teleport registers itself in a per-render-context ordered registry during the main pass, and the HTML assembly drains that registry by resolving each `to` selector against the completed virtual document tree, rendering the children under the resolved target wrapped in start/end block markers, before serializing the final HTML. Whenever target resolution succeeds, the start/end marker pair SHALL be emitted even when the children initially render no nodes; content that arrives only after emission (e.g. deferred scheduled tasks or signal updates settling after the registry drain) SHALL land inside the delimited block, so hydration can claim it. Reactive initial state (including computed inline styles such as a closed dropdown's `display: none`) SHALL be evaluated normally so that emitted markup represents the true initial UI state. A Teleport whose target cannot be resolved on the server, or whose resolution is rejected, SHALL fall back to emitting only the anchor comment at its logical position (current behavior) after logging a warning. When emission succeeds, the logical position SHALL still contain exactly the anchor comment.

#### Scenario: SSR output contains teleported content under the target

- **WHEN** a page containing `Teleport({"to": "body"}, modal)` is server-rendered with default props
- **THEN** the SSR HTML SHALL contain the modal markup under `<body>`, delimited by block markers
- **AND** the SSR HTML SHALL contain the anchor placeholder at the modal's logical position
- **AND** the anchor SHALL remain the teleport's single node contribution at the logical position

#### Scenario: Opted-out teleport emits anchor only

- **WHEN** a page contains `Teleport({"to": "body", "ssr": False}, child)` and is server-rendered
- **THEN** the SSR HTML SHALL NOT contain the child's markup anywhere
- **AND** the SSR HTML SHALL contain the anchor comment at the logical position
- **AND** the child SHALL be mounted client-side during hydration as today

#### Scenario: Unresolvable target falls back to anchor-only

- **WHEN** a Teleport with default props targets a selector that matches no node in the completed virtual document tree
- **THEN** a warning SHALL be logged
- **AND** the SSR HTML SHALL contain only the anchor comment for that teleport
- **AND** the client SHALL mount the children itself during hydration without requiring any server-emitted block

#### Scenario: Async children settle before emission

- **WHEN** a teleported child performs an async setup during server rendering
- **THEN** the emitted markup SHALL reflect the setup's result
- **AND** SSG error policy for errors surfacing from that child SHALL follow the standard SSG fail-fast behavior

#### Scenario: Initially-empty block keeps its markers and receives deferred content

- **WHEN** a teleported child renders no nodes at emission time (e.g. a repeated list that is initially empty) and a scheduled task adds items during the settle that follows the registry drain
- **THEN** the SSR HTML SHALL still contain the start/end marker pair for that teleport
- **AND** the deferred items SHALL be serialized inside the delimited block
- **AND** during hydration the Teleport SHALL claim the block and reproduce its content exactly once

### Requirement: Teleport block markers shall delimit emitted blocks for deterministic hydration consumption

Each server-emitted Teleport block SHALL be delimited by a start marker comment and an end marker comment carrying a per-document ordinal and the URL-encoded `to` selector (`wc-teleport-block:<n>:<selector>` / `wc-teleport-block-end:<n>`), such that: markers survive HTML parsing as distinct comment nodes; ordinals are assigned in registry order, which equals the application's document-order traversal of Teleports and is identical in the server render pass and the client hydration pass; a hydration Teleport can locate its own block by scanning its resolved target for the first unclaimed start marker that matches its selector sequence. A Teleport SHALL be enqueued for emission at most once per server render context even when its element tree renders multiple times (e.g. a router-driven render pass followed by the main document render pass), so each Teleport produces exactly one block. Markers SHALL carry no styling or layout impact.

#### Scenario: Marker format survives parsing

- **WHEN** the SSR output of a teleporting page is parsed by an HTML parser
- **THEN** each emitted block boundary SHALL appear as a distinct comment node
- **AND** no text-run merging around markers SHALL occur

#### Scenario: Ordinals match between server and client passes

- **WHEN** a page contains multiple Teleports, some sharing a target and some targeting different targets
- **THEN** the ordinal assignment order in the SSR output SHALL equal the ordinal consumption order in the client hydration pass
- **AND** each Teleport claims exactly one block, so every emitted block is consumed at most once

#### Scenario: Divergent ordinal discovery degrades safely

- **WHEN** client hydration cannot find an unclaimed marker matching a Teleport (e.g. serving stale HTML generated before this change, or ordinals diverged due to out-of-tree DOM edits)
- **THEN** the Teleport SHALL log a warning and mount its children via the normal client path
- **AND** no duplicate visible content SHALL exist beyond the leftover inert server-emitted block, which remains part of the served document's original content

### Requirement: Server emission shall reject targets produced by the application subtree and head

When a Teleport's `to` selector resolves, during server emission, to the application's own rendered subtree, to the app mount container itself, or to the `<head>` element, the resolver SHALL treat the target as rejected: log a warning naming the selector, skip emission, and emit only the anchor (same fallback as unresolvable targets). This enforces the documented rule that teleport targets must be stable nodes outside the reactive tree. Resolution MAY proceed for stable scaffolding containers outside the app subtree (typically `body`).

#### Scenario: Target inside app subtree is rejected

- **WHEN** a component renders a container `<div id="inner-root">` and a Teleport targeting `#inner-root`, and the page is server-rendered
- **THEN** a warning naming `#inner-root` SHALL be logged
- **AND** the SSR output SHALL emit only the anchor comment for that Teleport
- **AND** the client SHALL resolve `#inner-root` normally at mount time and behave per existing client rules

#### Scenario: Head target is rejected

- **WHEN** a Teleport targets `head` during server rendering
- **THEN** a warning SHALL be logged
- **AND** the SSR output SHALL contain no teleported content inside `<head>`

### Requirement: Teleport shall degrade to inline rendering with a warning when the target is missing

When the `to` selector matches no node at mount time, the Teleport SHALL log a warning and SHALL render its children inline at the logical position (replacing the anchor with the children's nodes), so that functionality survives misconfiguration. The element SHALL NOT raise an exception into the render tree because of a missing target.

#### Scenario: Unknown selector falls back inline

- **WHEN** a component renders `Teleport({"to": "#nonexistent-root"}, child)` and no element matches the selector
- **THEN** a warning SHALL be logged
- **AND** the child SHALL render at the Teleport's logical position in the element tree

### Requirement: Multiple Teleports targeting the same node shall append in mount order

Multiple Teleports resolving to the same target SHALL render in mount order without post-mount reordering. Shared-target bookkeeping SHALL anchor blocks to live DOM child nodes and captured non-marker sibling anchors rather than numeric offsets or tail assumptions, so external DOM mutations SHALL NOT skew sibling positions. Remote-target children SHALL synchronize live indices before mount or dynamic refresh. Guarantees are scoped per `RenderContext` and exclude same-target nesting.

#### Scenario: Two teleports to body

- **WHEN** Teleport A mounts with content `A` targeting `body`, and afterwards Teleport B mounts with content `B` targeting `body`
- **THEN** under `<body>`, content `A` SHALL precede content `B` among the teleported nodes

#### Scenario: Same-target nesting is not supported

- **WHEN** a Teleport nested inside another Teleport targets the same node as its ancestor
- **THEN** the ordering guarantees of this requirement SHALL NOT apply
- **AND** the nesting SHALL be restructured into sibling Teleports

#### Scenario: Shared-target order is maintained while teleported subtrees change

- **WHEN** Teleport A and Teleport B target the same node and mount in that order, and A's teleported subtree later grows or shrinks (e.g. a repeated child gains or loses items) before B's teleported subtree changes again
- **THEN** each teleported node SHALL remain within its own teleport's block under the shared target
- **AND** B's teleported content SHALL continue to follow A's teleported content in the target node, with no interleaving

#### Scenario: Shared-target order is maintained while a teleported subtree is pending

- **WHEN** Teleport A and Teleport B target the same node and mount in that order, A's teleported subtree contains an async-setup child whose rendering has not completed, and B's teleported subtree changes (e.g. a repeated child gains or loses items) during that window
- **THEN** B's teleported content SHALL remain positioned after A's block under the shared target, with no interleaving
- **AND** when A's pending child completes, its nodes SHALL be placed within A's own block, preceding B's content
- **AND** subsequent changes to B's subtree SHALL keep both teleports' blocks contiguous

#### Scenario: External appends do not skew shared-target blocks

- **WHEN** a non-Teleport script or widget appends nodes to the shared target after Teleport A and Teleport B have mounted
- **THEN** subsequent A/B block growth SHALL remain anchored at the respective block positions
- **AND** external nodes SHALL NOT be absorbed into either block

#### Scenario: Preceding external node removal does not skew subsequent empty Teleport mount

- **WHEN** multiple SSR-emitted Teleports share `body` ahead of host elements (`#__webcompy_data__`, `<script type="py">`), `#__webcompy_data__` and a preceding `#webcompy-loading` element are removed after hydration claims the blocks, and a previously empty second Teleport wrapped in a dynamic container (`Transition`, `Switch`, `Repeat`, `Fragment`, `Suspense`, `ErrorBoundary`) subsequently mounts content
- **THEN** the second Teleport SHALL synchronize against the first Teleport's live DOM position and insert immediately after the first Teleport's block
- **AND** host nodes following the Teleport blocks (including `<script type="py">`) SHALL remain intact and in place

#### Scenario: Preceding external insertion does not skew subsequent Teleport growth

- **WHEN** Teleport A and Teleport B share `body` and an external node is subsequently inserted into `body` before Teleport A
- **THEN** opening, closing, or mutating Teleport A or Teleport B SHALL anchor at each Teleport's live DOM position rather than stale numerical indices

### Requirement: Removing a Teleport shall remove both teleported nodes and the anchor

When a Teleport element is removed from the element tree (conditional removal, parent removal, reconciliation replacement), the framework SHALL remove the teleported child nodes from the target container and the anchor placeholder from the logical parent, and SHALL destroy the element's callback consumers through the standard removal path. No orphaned nodes SHALL remain under the target or at the logical position.

#### Scenario: Conditional removal cleans the target

- **WHEN** a Teleport rendered under a condition is removed because the condition becomes false
- **THEN** the teleported nodes SHALL be removed from the target container
- **AND** the anchor placeholder SHALL be removed from the logical parent
- **AND** no node owned by the Teleport SHALL remain in the document

### Requirement: Teleport targets shall be stable nodes outside the app's reactive tree

Documentation and the spec SHALL require `to` selectors to address stable nodes that are not produced or removed by the application's own rendering — typically `body` or a static element present in the host page. If a target node is removed by external means, the teleported content is detached with it; the framework SHALL NOT re-resolve or re-mount the target automatically.

#### Scenario: Documented constraint for target selection

- **WHEN** a developer chooses a teleport target
- **THEN** the documentation SHALL direct them to stable nodes outside the app's reactive tree (e.g. `body`)
- **AND** the framework SHALL NOT provide automatic recovery if the target node is removed externally

### Requirement: Teleport DOM identity checks shall tolerate distinct host proxy wrappers

Shared-target registry lookup, mounted-node ownership checks, and sibling-index scans SHALL compare DOM nodes via structural equality (`==`) rather than Python `id()` or `is` identity checks. When DOM bindings yield distinct wrapper instances across calls for the same underlying node, multiple Teleports targeting that container SHALL share one registry entry and accurately locate their mounted nodes and anchors.

#### Scenario: Distinct proxy wrappers for the same target share a registry bucket

- **WHEN** two Teleports resolve `to="body"` via a `DOMPort` whose `query_selector`, `parentNode`, and `childNodes` return fresh distinct wrapper objects supporting `==` for the same underlying DOM node
- **THEN** both Teleports SHALL register under the same shared-target entry in mount order
- **AND** direct mounted-node counting and sibling anchor lookups SHALL recognize nodes owned by each Teleport despite wrapper non-identity

### Requirement: Children mounting into a remote Teleport target shall preserve non-Teleport target siblings

For non-inline Teleports targeting an external container, child node resolution during mount, hydration fallback, or dynamic refresh SHALL skip existing-node probing (`_get_existing_node()`) on that target instead of adopting or removing target siblings, and dynamic-container hydration SHALL skip target text-run normalization. Inline-fallback Teleports SHALL retain normal probing. No persistent synthetic comments SHALL remain after SSR consumption.

#### Scenario: Opening an initially empty modal targeting body preserves host script elements

- **WHEN** an empty Teleport (`Modal` inside `Transition`) targeting `body` opens after `#webcompy-loading` and `#__webcompy_data__` are removed from `body` while `<script type="py" config="...">` remains in `body`
- **THEN** mounting the modal element SHALL insert before `<script type="py" config="...">` without probing or calling `.remove()` on any host or `<script>` node in `body`
- **AND** `document.querySelector('script[type="py"][config]')` SHALL remain present in `document.body`

#### Scenario: Concrete, text, and line-break children preserve foreign nodes in a remote target

- **WHEN** a remote `Teleport({"to": "body"}, ...)` renders `ElementBase`, `TextElement`, or `NewLine` children (directly or inside a `DynamicElement`) into a `body` containing pre-existing foreign elements
- **THEN** no pre-existing child in `body` SHALL be removed, coalesced, or overwritten as a hydration tag mismatch

#### Scenario: DynamicElement hydration text-run normalization is skipped on remote Teleport targets

- **WHEN** a `DynamicElement` child of a remote `Teleport` executes `_hydrate_node()` against a target containing host `#text` siblings
- **THEN** `_normalize_hydration_text_runs` SHALL NOT modify, split, coalesce, or record mismatches against those host `#text` siblings

### Requirement: Hybrid worker hydration shall snapshot body-level Teleport targets and consume SSR blocks without disturbing host scripts

In `micropython-worker` mode, the Plan Beta `boot_app["body"]` snapshot SHALL capture `document.body` (including `#webcompy-app`, outside-app container elements such as `#modal-root`, and SSR `<!--wc-teleport-block:...-->` ... `<!--wc-teleport-block-end:...-->` comment-delimited blocks) while representing `<script>` and `<template>` host elements as inert nodes (`inert: true`) whose inner script text is omitted from the snapshot and protected from removal or mutation. `TeleportElement` inside `WorkerAppRenderContext` SHALL resolve `"body"` and CSS selector targets against `RemoteDOMPort`, claim and consume its matching SSR `wc-teleport-block` ordinal once without duplicating content, and preserve all non-Teleport sibling nodes and host runtime `<script>` tags.

#### Scenario: Teleport targeting body consumes SSR block once and preserves host MicroPython scripts
- **WHEN** an SSR page containing `<script type="mpy">...</script>`, `<script id="wc-manifest" type="application/json">...</script>`, and a server-emitted `wc-teleport-block` under `<body>` hydrates in `micropython-worker` mode
- **THEN** `Teleport({"to": "body"}, ...)` SHALL claim and replace the `wc-teleport-block` range so the teleported nodes appear under `<body>` exactly once without marker comments
- **AND** all `<script>` elements under `<body>` SHALL remain untouched in place

