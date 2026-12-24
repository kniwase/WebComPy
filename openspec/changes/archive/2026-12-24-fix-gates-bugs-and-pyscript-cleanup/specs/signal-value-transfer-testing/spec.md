## MODIFIED Requirements

### Requirement: signal collection during SSR verification [TEST-SIGXFER-001]

- **Traces**: `REQ-SIGXFER-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; auto-key and explicit-key signal entries, `None` value preservation without warning, list and dict value entries, computed and non-encodable exclusion warnings, no-composable absence, duplicate-instance distinct ids
- **Pass-Criteria**: SHALL hold with payload-value equality: collected entries equal the expected mapping for auto-key, explicit-key, `None`, list, and dict values.

#### Scenario: Traced requirement 001 holds

- **WHEN** SSR collection and serialization run in-process over components using auto-key, explicit-key, `None`, list, dict, computed, non-encodable, no-composable, and duplicate-instance setups
- **THEN** the serialized payload `signals` mapping SHALL equal the expected mapping exactly, including key absence and per-instance values
- **AND** `None` values are preserved with zero warnings; computed and non-encodable keys are absent, with a warning for unencodable drops; no-composable components have no entry; duplicate instances keep distinct ids and values.
