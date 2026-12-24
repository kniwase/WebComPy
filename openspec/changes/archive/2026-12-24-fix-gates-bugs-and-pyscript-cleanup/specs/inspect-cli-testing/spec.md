## MODIFIED Requirements

### Requirement: DOM query verification [TEST-INSPECT-005]

- **Traces**: `REQ-INSPECT-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; text, visibility, multi-element order, count `N >= 0` including `[0]`, invalid property / empty `attr:` exit `1`
- **Pass-Criteria**: SHALL hold: `text`, `visible`, and ordered multi-element outputs match; `count` returns `[N]` for `N >= 0`; invalid properties exit `1`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `query` runs for text, visibility, multiple elements, matched/unmatched count, empty `attr:`, and an unknown property
- **THEN** `results` values and exit code `1` on invalid properties SHALL equal the exact values stated above
