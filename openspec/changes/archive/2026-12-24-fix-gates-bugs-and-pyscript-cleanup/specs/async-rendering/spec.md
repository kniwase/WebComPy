## RENAMED Requirements

- FROM: `### Requirement: DOM node repositioning shall guard cached node by identity and require a truthy parent [REQ-ASYNCR-015]`
- TO: `### Requirement: DOM node repositioning shall guard cached node and parent using null-DOM check [REQ-ASYNCR-015]`

## MODIFIED Requirements

### Requirement: DOM node repositioning shall guard cached node and parent using null-DOM check [REQ-ASYNCR-015]

- **Boundary**: `contract`

Node repositioning SHALL skip when the cached node is absent by identity. After the null-parent fallback, a null-DOM parent (missing or falsy without a node type) SHALL make repositioning a no-op with no error; any live parent carrying a node type (even if falsy in Python) SHALL receive the node at the target index.

#### Scenario: [Contract] Falsy parent makes repositioning a no-op

- **WHEN** repositioning resolves `None` or a falsy parent wrapper without a DOM node type
- **THEN** the node SHALL NOT be moved and no error SHALL be raised

#### Scenario: [Contract] Falsy live parent receives the node at the target index

- **WHEN** repositioning resolves a parent wrapper with a DOM node type that evaluates as falsy in Python
- **THEN** the node SHALL be inserted or appended at the target index

#### Scenario: [Contract] Truthy parent receives the node at the target index

- **WHEN** repositioning resolves a truthy present parent
- **THEN** the node SHALL be inserted at the target index
