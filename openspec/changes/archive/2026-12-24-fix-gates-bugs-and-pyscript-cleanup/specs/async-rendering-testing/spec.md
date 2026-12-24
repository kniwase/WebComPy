## MODIFIED Requirements

### Requirement: Identity-guarded repositioning verification [TEST-ASYNCR-015]

- **Traces**: `REQ-ASYNCR-015`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; absent node no-op, null/typeless falsy parent no-op, falsy live parent, truthy parent
- **Pass-Criteria**: SHALL hold: absent node and typeless falsy/`None` parent are no-ops; falsy live and truthy parents place the node at target index.

#### Scenario: Traced requirement 015 holds

- **WHEN** repositioning runs with an absent node, a null-like parent, a falsy live parent carrying a node type, and a truthy parent
- **THEN** every stated no-op and target-index placement criterion SHALL hold exactly
