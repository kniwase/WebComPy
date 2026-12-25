## ADDED Requirements

### Requirement: Unclaimed prerendered node adoption guard verification [TEST-ELEM-047]

- **Traces**: `REQ-ELEM-047`
- **Tier**: `tier-1`
- **Boundary-Classes**: empty-to-nonempty sibling switch next to adopted element; already-adopted node for element, text, line-break, raw-HTML, Teleport; preserved prerendered marker
- **Pass-Criteria**: New sibling SHALL be distinct ahead of intact adopted sibling; no re-adoption or removal; prerendered marker stays true.

#### Scenario: Traced requirement 047 holds

- **WHEN** an empty-to-nonempty sibling conditional flips next to an adopted prerendered element and each element, leaf, and Teleport node initializes at an index occupied by an already-adopted prerendered node
- **THEN** the new sibling SHALL be distinct, the adopted sibling SHALL remain attached with identical content, no re-adoption or removal SHALL occur, and the prerendered-origin marker SHALL remain true
