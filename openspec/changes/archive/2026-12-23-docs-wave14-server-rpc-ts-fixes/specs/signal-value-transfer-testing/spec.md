# Delta for signal-value-transfer-testing

## MODIFIED Requirements

### Requirement: signal collection during SSR verification [TEST-SIGXFER-001]

- **Traces**: `REQ-SIGXFER-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly with payload-value equality: collected entries equal the expected mapping for auto-key, explicit-key, list, and dict values; computed, non-encodable, and `None` (`v0.0.20`) keys are absent, with a warning for dropped entries; no-composable components have no entry; duplicate instances keep distinct ids and values.

#### Scenario: Traced requirement 001 holds

- **WHEN** SSR collection and serialization run in-process over components using auto-key, explicit-key, list, dict, computed, non-encodable, no-composable, and duplicate-instance setups
- **THEN** the serialized payload `signals` mapping SHALL equal the expected mapping exactly, including key absence and per-instance values
