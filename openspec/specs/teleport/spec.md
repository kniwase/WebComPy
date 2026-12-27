# Teleport

## Purpose

WebComPy provides a `Teleport` element for relocating a subtree of DOM nodes to a different container in the document (for example `body`), which enables modals, dropdowns, and menus that must escape ancestor CSS contexts (overflow clipping, stacking contexts). Teleport renders a single static anchor placeholder at its logical position in the element tree, mounts the children under the resolved target node, preserves the full node identity of the relocated subtree, and cooperates with server-side rendering and hydration so the anchor slot survives HTML parsing.

## Requirements

### Requirement: Teleport shall render children under the resolved target node [REQ-TELEPORT-001]

- **Boundary**: `api`

`Teleport` SHALL be importable from `webcompy.elements`, accept a non-empty static string `to` selector and optional `ssr` flag, and at mount SHALL resolve `to` and mount children under that node, retaining `webcompy.css` class names, bindings, and handlers without `webcompy-cid-*` attributes. An empty or non-string `to` SHALL raise `ValueError`.

#### Scenario: [API] Modal content renders under body

- **WHEN** a component renders `Teleport({"to": "body"}, modal_element)` inside a page component
- **THEN** the modal node SHALL be a child of `<body>`
- **AND** the modal SHALL NOT be a descendant of the page root node

#### Scenario: [API] Reactive updates apply at the target

- **WHEN** teleported reactive content bound to a signal changes
- **THEN** the update SHALL apply to the node under the target
- **AND** no duplicate node SHALL appear at the logical position

#### Scenario: [API] Scoped styles and event handlers survive relocation

- **WHEN** a teleported element has `webcompy.css` hashed `.wc-<hash8>` classes and an event handler
- **THEN** the `.wc-<hash8>` classes SHALL remain on the relocated node with zero `webcompy-cid-*` attributes so `@layer app` rules match
- **AND** the handler SHALL fire on the relocated node

#### Scenario: [API] Invalid target selector is rejected at construction

- **WHEN** `to` is an empty string or a non-string value
- **THEN** construction SHALL raise `ValueError`

### Requirement: Teleport shall occupy exactly one static anchor node at its logical position [REQ-TELEPORT-002]

- **Boundary**: `contract`

Unless inline fallback applies, a Teleport SHALL contribute exactly one comment node with data `webcompy-teleport-anchor` at its logical position, in server-rendered and browser-created output. Its node count SHALL be one regardless of subtree size or changes, keeping sibling positions stable.

#### Scenario: [Contract] Sibling indices are stable while teleported content changes

- **WHEN** a tree contains a text node, a Teleport, and another text node, and the subtree gains or loses nodes
- **THEN** the trailing text node SHALL remain at its correct sibling position
- **AND** no node drift SHALL occur at the logical position

#### Scenario: [Contract] Anchor is a placeholder, not rendered content

- **WHEN** a Teleport with a resolved target is mounted
- **THEN** the logical-position node SHALL be a comment node with data `webcompy-teleport-anchor`
- **AND** the anchor SHALL introduce no rendered content
- **AND** teleported children SHALL exist only under the target

### Requirement: Server-side rendering shall emit teleported children at the resolved target by default [REQ-TELEPORT-003]

- **Boundary**: `contract`

SSR/SSG emission SHALL, by default, render children under the resolved target after the app tree and pending async work settle, delimited by block markers, while the anchor remains at the logical position. Explicit `ssr: False` SHALL emit the anchor only; unresolvable targets SHALL warn and emit the anchor only.

#### Scenario: [Contract] SSR output contains teleported content under the target

- **WHEN** `Teleport({"to": "body"}, modal)` is server-rendered with default props
- **THEN** SSR HTML SHALL contain the modal markup under `<body>` delimited by markers
- **AND** SSR HTML SHALL contain the anchor at the logical position as the single-node contribution

#### Scenario: [Contract] Opted-out teleport emits anchor only

- **WHEN** `Teleport({"to": "body", "ssr": False}, child)` is server-rendered
- **THEN** SSR HTML SHALL NOT contain the child markup anywhere
- **AND** SSR HTML SHALL contain the anchor comment at the logical position
- **AND** the child SHALL be mounted client-side during hydration

#### Scenario: [Contract] Unresolvable target falls back to anchor-only

- **WHEN** the selector matches no node in the completed document or uses unsupported selector syntax
- **THEN** a warning naming the selector SHALL be logged
- **AND** SSR HTML SHALL contain only the anchor comment for that Teleport
- **AND** the client SHALL mount the children during hydration without a server-emitted block

#### Scenario: [Contract] Async children settle before emission

- **WHEN** a teleported child performs async setup during server rendering
- **THEN** emitted markup SHALL reflect the setup result
- **AND** a child error SHALL propagate under standard SSG fail-fast behavior

#### Scenario: [Contract] Initially-empty block keeps its markers and receives deferred content

- **WHEN** a child renders no nodes at emission and a scheduled task adds items during the following settle
- **THEN** SSR HTML SHALL still contain the start/end marker pair
- **AND** deferred items SHALL be serialized inside the block
- **AND** hydration SHALL claim the block and reproduce its content exactly once

### Requirement: Teleport block markers shall delimit emitted blocks for deterministic hydration consumption [REQ-TELEPORT-004]

- **Boundary**: `contract`

Each emitted block SHALL be delimited by `wc-teleport-block:<ordinal>:<encoded-selector>` and `wc-teleport-block-end:<ordinal>` comments, where encoding percent-encodes the selector including `-`. Ordinals SHALL follow document order identically on server and client, each block SHALL be claimed at most once, and a Teleport SHALL be enqueued at most once per render context.

#### Scenario: [Contract] Marker format survives parsing

- **WHEN** SSR output of a teleporting page is parsed by an HTML parser
- **THEN** each block boundary SHALL appear as a distinct comment node
- **AND** no text-run merging around markers SHALL occur

#### Scenario: [Contract] Ordinals match between server and client passes

- **WHEN** a page contains multiple Teleports sharing and differing in targets
- **THEN** server ordinal order SHALL equal client consumption order
- **AND** each Teleport SHALL claim exactly one block

#### Scenario: [Contract] Repeated rendering enqueues once

- **WHEN** the element tree renders multiple times in one server render context
- **THEN** each Teleport SHALL produce exactly one emitted block

#### Scenario: [Contract] Divergent ordinal discovery falls back to client mount

- **WHEN** hydration cannot find an unclaimed marker for its ordinal and encoded selector, for example with stale HTML or out-of-tree DOM edits
- **THEN** a warning SHALL be logged and children SHALL mount via the client path
- **AND** the leftover served block SHALL remain in the document as served

### Requirement: Server emission shall reject targets produced by the application subtree and head [REQ-TELEPORT-005]

- **Boundary**: `contract`

Server emission SHALL reject a target that is the app mount container, a descendant of it, or inside `head`: it SHALL log a warning naming the selector, skip emission, and emit only the anchor. Stable scaffolding outside the app subtree, typically `body`, MAY receive emission.

#### Scenario: [Contract] Target inside app subtree is rejected

- **WHEN** a component renders `<div id="inner-root">` and a Teleport targeting `#inner-root` is server-rendered
- **THEN** a warning naming `#inner-root` SHALL be logged
- **AND** SSR output SHALL emit only the anchor comment
- **AND** the client SHALL resolve `#inner-root` normally at mount

#### Scenario: [Contract] Head target is rejected

- **WHEN** a Teleport targets `head` during server rendering
- **THEN** a warning naming the selector SHALL be logged
- **AND** SSR output SHALL contain no teleported content inside `<head>` and only the anchor for that Teleport

### Requirement: Teleport shall degrade to inline rendering with a warning when the target is missing [REQ-TELEPORT-006]

- **Boundary**: `api`

When `to` matches no node at mount, Teleport SHALL log a warning naming the selector, render children inline at the logical position in place of the anchor, and SHALL NOT raise into the render tree because of the missing target.

#### Scenario: [API] Unknown selector falls back inline

- **WHEN** `Teleport({"to": "#nonexistent-root"}, child)` mounts and no element matches
- **THEN** a warning naming the selector SHALL be logged
- **AND** the child SHALL render at the Teleport logical position

### Requirement: Multiple Teleports targeting the same node shall append in mount order [REQ-TELEPORT-007]

- **Boundary**: `end-user`

Multiple Teleports to one target SHALL appear in mount order without post-mount reordering, each block contiguous and anchored to live target nodes so external insertions, appends, or removals do not skew positions. Remote-target children SHALL sync live indices before mount or dynamic refresh; guarantees are per render context and exclude same-target nesting.

#### Scenario: [EndUser] Two teleports to body

- **WHEN** Teleport A mounts content `A` to `body`, then Teleport B mounts content `B` to `body`
- **THEN** under `<body>`, `A` SHALL precede `B` among teleported nodes

#### Scenario: [EndUser] Same-target nesting is not supported

- **WHEN** a Teleport nested inside another Teleport targets the same node as its ancestor
- **THEN** the ordering guarantees of this requirement SHALL NOT apply
- **AND** the nesting SHALL be restructured into sibling Teleports

#### Scenario: [EndUser] Shared-target order is maintained while teleported subtrees change

- **WHEN** Teleports A and B share a target in mount order and A's subtree later grows or shrinks before B changes again
- **THEN** each node SHALL remain within its own block
- **AND** B content SHALL continue to follow A content with no interleaving

#### Scenario: [EndUser] Shared-target order is maintained while a teleported subtree is pending

- **WHEN** A contains an async-setup child not yet rendered and B changes during that window
- **THEN** B content SHALL remain after A's block with no interleaving
- **AND** when A's child completes, its nodes SHALL be placed within A's block before B
- **AND** later B changes SHALL keep both blocks contiguous

#### Scenario: [EndUser] External appends do not skew shared-target blocks

- **WHEN** a non-Teleport script or widget appends nodes to the shared target after A and B mount
- **THEN** subsequent A/B growth SHALL remain anchored at the block positions
- **AND** external nodes SHALL NOT be absorbed into either block

#### Scenario: [EndUser] Preceding external node removal does not skew subsequent empty Teleport mount

- **WHEN** SSR-emitted Teleports share `body` ahead of host elements, `#__webcompy_data__` and a preceding `#webcompy-loading` are removed after hydration claims the blocks, and a previously empty second Teleport in a dynamic container mounts content
- **THEN** the second Teleport SHALL sync to the first Teleport live position and insert immediately after its block
- **AND** following host nodes, including the runtime module script element, SHALL remain intact in place

#### Scenario: [EndUser] Preceding external insertion does not skew subsequent Teleport growth

- **WHEN** Teleports A and B share `body` and an external node is inserted into `body` before A
- **THEN** subsequent A/B opening, closing, or mutation SHALL anchor at live DOM positions, not stale numeric indices

### Requirement: Removing a Teleport shall remove both teleported nodes and the anchor [REQ-TELEPORT-008]

- **Boundary**: `end-user`

When a Teleport is removed by condition change, parent removal, or replacement, teleported nodes SHALL be removed from the target, the anchor SHALL be removed from the logical parent, and reactive bindings SHALL be destroyed. No Teleport-owned node SHALL remain under the target or at the logical position.

#### Scenario: [EndUser] Conditional removal cleans the target

- **WHEN** a conditional Teleport is removed because the condition becomes false
- **THEN** teleported nodes SHALL be removed from the target
- **AND** the anchor SHALL be removed from the logical parent
- **AND** no Teleport-owned node SHALL remain in the document

### Requirement: Teleport targets shall be stable nodes outside the app's reactive tree [REQ-TELEPORT-009]

- **Boundary**: `api`

`to` SHALL address a stable node outside the app reactive tree, typically `body` or a static host-page element, that the app does not produce or remove. If external code removes the target, content is detached with it; Teleport SHALL NOT automatically re-resolve or re-mount the target.

#### Scenario: [API] Documented constraint for target selection

- **WHEN** a developer chooses a teleport target
- **THEN** documentation SHALL direct them to stable nodes outside the app reactive tree, such as `body`
- **AND** the framework SHALL NOT automatically recover if the target is removed externally

### Requirement: Teleport DOM identity checks shall tolerate distinct host proxy wrappers [REQ-TELEPORT-010]

- **Boundary**: `contract`

DOM-node comparisons for shared-target lookup, mounted-node ownership, and sibling scans SHALL treat nodes as the same when structurally equal, including distinct host wrappers for one underlying node. Null nodes SHALL NOT match any node, including another null node.

#### Scenario: [Contract] Distinct proxy wrappers for the same target share a registry bucket

- **WHEN** two Teleports resolve `to="body"` through bindings returning fresh distinct wrappers that compare equal for the same underlying node
- **THEN** both SHALL register under the same shared-target entry in mount order
- **AND** mounted-node counting and sibling lookups SHALL recognize nodes owned by each Teleport despite wrapper non-identity

### Requirement: Children mounting into a remote Teleport target shall preserve non-Teleport target siblings [REQ-TELEPORT-011]

- **Boundary**: `end-user`

Children mounting, hydrating, or refreshing into a remote non-inline Teleport target SHALL NOT adopt, remove, coalesce, or overwrite pre-existing non-Teleport target siblings. Inline-fallback Teleports SHALL use normal sibling handling. No synthetic block comments SHALL remain after SSR consumption.

#### Scenario: [EndUser] Opening an initially empty modal targeting body preserves host script elements

- **WHEN** an empty Teleport targeting `body` opens after `#webcompy-loading` and `#__webcompy_data__` are removed while `#wc-manifest` and runtime module script elements remain in `body`
- **THEN** the modal SHALL insert without removing host or script nodes
- **AND** the `#wc-manifest` and runtime script elements SHALL remain present in `body`

#### Scenario: [EndUser] Concrete, text, and line-break children preserve foreign nodes in a remote target

- **WHEN** a remote Teleport renders element, text, or line-break children directly or inside a dynamic container into a target with pre-existing foreign elements
- **THEN** no pre-existing target child SHALL be removed, coalesced, or overwritten as a hydration tag mismatch

#### Scenario: [EndUser] Dynamic container hydration preserves host text siblings on remote targets

- **WHEN** a dynamic container child of a remote Teleport hydrates against a target containing host text siblings
- **THEN** host text siblings SHALL NOT be modified, split, coalesced, or recorded as mismatches

### Requirement: Teleports resolving inside async components shall adopt prerendered anchors and claim SSR blocks [REQ-TELEPORT-012]

- **Boundary**: `contract`

During live client rendering, a non-inline Teleport mounted after initial hydration inside an asynchronous component SHALL adopt an unclaimed prerendered anchor comment at its logical index and claim its matching server-emitted block before rendering children. When no unclaimed prerendered anchor exists, it SHALL create a fresh anchor without removing foreign nodes.

#### Scenario: [Contract] Async component Teleport adopts its SSR anchor and claims its emitted block

- **WHEN** an asynchronous component finishes setup on the client and renders a Teleport whose parent holds an unclaimed prerendered anchor comment while the target holds the matching server-emitted block
- **THEN** the Teleport SHALL adopt that anchor comment without creating a second anchor or recording a node-count mismatch
- **AND** the matching server-emitted block markers SHALL be removed from the target without duplicating target content

#### Scenario: [Contract] Post-hydration client navigation async Teleport creates a fresh anchor

- **WHEN** an asynchronous component mounts during client-side navigation with no unclaimed prerendered anchor comment at its logical index
- **THEN** the Teleport SHALL create a fresh anchor comment and render its children into the resolved target
- **AND** no existing sibling DOM node or unmatched target content SHALL be removed or re-adopted
