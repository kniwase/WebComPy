# Delta: teleport

## MODIFIED Requirements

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

## ADDED Requirements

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
