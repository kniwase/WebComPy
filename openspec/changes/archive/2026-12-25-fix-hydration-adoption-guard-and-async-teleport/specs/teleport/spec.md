## ADDED Requirements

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
