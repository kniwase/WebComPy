## MODIFIED Requirements

### Requirement: codec round-trip verification [TEST-HYDRATE-006]

- **Traces**: `REQ-HYDRATE-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; datetime/dataclass tags, `None` round-trip, unencodable drop, plain JSON passthrough
- **Pass-Criteria**: SHALL hold: datetime and dataclass round-trip identically; `None` entries survive with zero warnings; unencodable values drop with a warning.

#### Scenario: Traced requirement 006 holds

- **WHEN** payloads with `datetime`, dataclass, `None`, plain JSON, and unencodable objects round-trip
- **THEN** every stated pass criterion SHALL hold with exact equality and warning counts
