# Delta for teleport

## MODIFIED Requirements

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
