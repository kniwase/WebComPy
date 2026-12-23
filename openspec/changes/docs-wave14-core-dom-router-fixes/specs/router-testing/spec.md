# Delta for router-testing

## REMOVED Requirements

### Requirement: lazy generator delegation verification [TEST-ROUTER-019]
**Reason**: Paired `REQ-ROUTER-019` retired (covered by `INV-ARCH-015`).
**Migration**: Covered by `INV-ARCH-015` in `openspec/specs/architecture-invariants/spec.md`.

### Requirement: location class absence verification [TEST-ROUTER-021]
**Reason**: Paired `REQ-ROUTER-021` retired as a historical migration note.
**Migration**: `HistoryPort` contract covered by `TEST-ROUTER-020`.

### Requirement: removed browser module absence verification [TEST-ROUTER-022]
**Reason**: Paired `REQ-ROUTER-022` retired as a historical migration note with private directory leak.
**Migration**: Port abstraction contracts covered in `port-abstraction-testing/spec.md`.
