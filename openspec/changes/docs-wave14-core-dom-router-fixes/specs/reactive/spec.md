# Delta for reactive

## REMOVED Requirements

### Requirement: SignalReceivable shall track signal members by attribute name [REQ-REACT-010]
**Reason**: Referenced non-exported internal class `SignalReceivable` and duplicated `REQ-REACT-001..009` / `REQ-ELEM-041` signal-ownership contracts.
**Migration**: Signal ownership and attribute tracking contracts are covered by `REQ-ELEM-041` (`elements/spec.md`) and `REQ-SIGXFER-001` (`signal-value-transfer/spec.md`).

### Requirement: CallbackConsumerNode shall bind to a SignalBase producer [REQ-REACT-013]
**Reason**: Referenced non-exported internal class `CallbackConsumerNode` and duplicated `INV-REACT-001` (`reactive-invariants/spec.md`) plus `REQ-REACT-012`.
**Migration**: Authoritative invariant is `INV-REACT-001` in `openspec/specs/reactive-invariants/spec.md` and `REQ-REACT-012` in `openspec/specs/reactive/spec.md`.
