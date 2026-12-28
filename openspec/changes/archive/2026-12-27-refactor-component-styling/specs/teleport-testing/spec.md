## MODIFIED Requirements

### Requirement: Target-node rendering verification [TEST-TELEPORT-001]

- **Traces**: `REQ-TELEPORT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `to` mount + update, `.wc-<hash8>` classes, zero `webcompy-cid-*`, handlers, empty/non-string `to` `ValueError`
- **Pass-Criteria**: SHALL hold: `Teleport` mounts under target only; signal updates target only; `.wc-<hash8>` and handler survive with zero `webcompy-cid-*`; invalid `to` raises `ValueError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a Teleport to `body` mounts with reactive, `webcompy.css`-styled, and handler-bearing content, its signal changes, and Teleports with empty and non-string `to` are constructed
- **THEN** target placement, logical-position absence, update location, `.wc-<hash8>` class presence, zero `webcompy-cid-*`, handler firing, and construction errors SHALL match expectations exactly
