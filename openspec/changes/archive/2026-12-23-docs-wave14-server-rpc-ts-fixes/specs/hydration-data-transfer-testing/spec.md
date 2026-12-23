# Delta for hydration-data-transfer-testing

## MODIFIED Requirements

### Requirement: codec round-trip verification [TEST-HYDRATE-006]

- **Traces**: `REQ-HYDRATE-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `datetime` round-trips through the `datetime` type tag to an equal value, a dataclass instance round-trips to an equal instance, an unencodable value (and `None` async_results/signals in `v0.0.20`) is dropped with a warning, and a non-`None` plain JSON-native value round-trips with no type tags added.

#### Scenario: Traced requirement 006 holds

- **WHEN** payloads holding a datetime, a dataclass instance, an unencodable value, and a plain JSON-native value are serialized and deserialized in-process
- **THEN** decoded values SHALL equal the originals exactly, the unencodable entry SHALL be absent, and plain JSON SHALL carry no type tags

### Requirement: server fetch caching verification [TEST-HYDRATE-007]

- **Traces**: `REQ-HYDRATE-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the first self-site GET issues one network request and an identical second GET issues zero additional requests returning an equal response (keyed by resolved path, SHA-256 body hash for non-GET, and `Accept` header for binary responses); two identical external fetches issue two network requests; after `clear_cache()` the next self-site GET issues a new network request.

#### Scenario: Traced requirement 007 holds

- **WHEN** self-site and external fetches run against a counting fake transport, including a cache clear
- **THEN** network request counts and returned responses SHALL match expectations exactly
