## ADDED Requirements

### Requirement: Async component Teleport anchor adoption and SSR block claim verification [TEST-TELEPORT-012]

- **Traces**: `REQ-TELEPORT-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: async component Teleport against SSR anchor and block (empty and non-empty); missing-target inline fallback; client navigation without SSR anchor
- **Pass-Criteria**: SHALL reuse SSR anchor with zero node-count mismatches, removed block markers, and no duplicate target nodes; fallback renders inline; navigation adds one anchor.

#### Scenario: Traced requirement 012 holds

- **WHEN** async components render Teleports for empty and non-empty SSR blocks, missing-target inline fallback, and client navigation without a prerendered anchor
- **THEN** anchor identity, zero node-count mismatches, removed block markers, single target content, inline fallback placement, and preserved foreign siblings SHALL hold exactly
