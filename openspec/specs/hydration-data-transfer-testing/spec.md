# hydration-data-transfer-testing Specification

## Purpose

Verification specification for `hydration-data-transfer`: each requirement traces exactly one `REQ-HYDRATE-*` requirement to deterministic, environment-independent pass criteria at tier-3, exercisable in-process with constructed payloads, fake ports, and fake DOM elements, without a real browser or network access.

## Requirements

### Requirement: hydration data key verification [TEST-HYDRATE-001]

- **Traces**: `REQ-HYDRATE-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; typed DI key import, injected async-results mapping identity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `HYDRATION_DATA_KEY` imports from `webcompy.di` and accepts the async-results mapping as its injected value, with the injected mapping equal to the provided mapping.

#### Scenario: Traced requirement 001 holds

- **WHEN** the key is imported and injected with a constructed async-results mapping in-process
- **THEN** the injected value SHALL equal the provided mapping exactly

### Requirement: resolved-data query verification [TEST-HYDRATE-002]

- **Traces**: `REQ-HYDRATE-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; present transfer id returns True, absent transfer id returns False, missing payload returns False without exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a payload containing the queried transfer id yields `True`, a payload without it yields `False`, and no payload yields `False` with no exception raised.

#### Scenario: Traced requirement 002 holds

- **WHEN** `has_resolved_data` runs against a payload with the id, a payload without the id, and no payload
- **THEN** the three return values SHALL be `True`, `False`, and `False` respectively

### Requirement: payload sections and versions verification [TEST-HYDRATE-003]

- **Traces**: `REQ-HYDRATE-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; default version 3 section exposure, version 3 section round-trip, version 2 resources default empty, version 1 signals and resources default empty
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a default payload reports version `3` with all five sections accessible; a serialized version 3 payload contains the version and `signals`/`resources` keys; deserialized version 3 sections equal the serialized sections; version 2 yields empty `resources`; version 1 yields empty `signals` and `resources`.

#### Scenario: Traced requirement 003 holds

- **WHEN** version 3, version 2, and version 1 payload JSON values are constructed, serialized, and deserialized in-process
- **THEN** versions, section presence, and every section mapping SHALL match expectations exactly

### Requirement: HTML-escaped serialization verification [TEST-HYDRATE-004]

- **Traces**: `REQ-HYDRATE-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; HTML-escaped JSON round-trip, special-character escaping, unencodable entry omission with warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: serialized output HTML-unescapes to valid JSON equal to the expected sections, special characters in string values appear only in escaped form, and an unencodable async-result entry is absent from the output with a warning logged.

#### Scenario: Traced requirement 004 holds

- **WHEN** payloads containing special characters and one unencodable async-result entry are serialized in-process
- **THEN** the unescaped JSON SHALL equal the expected sections exactly, with the unencodable entry absent and one warning recorded

### Requirement: payload parsing and version validation verification [TEST-HYDRATE-005]

- **Traces**: `REQ-HYDRATE-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; valid versions 1 through 3 parsing, unsupported version 999 rejection, malformed and non-object JSON rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid version 1, 2, and 3 JSON return payloads with the stated section defaults; version `999`, malformed JSON, and a non-object document each return `None` with no exception propagating.

#### Scenario: Traced requirement 005 holds

- **WHEN** version 1, 2, 3, 999, malformed, and non-object JSON strings are deserialized in-process
- **THEN** returned sections SHALL match expectations exactly and every invalid input SHALL return `None`

### Requirement: codec round-trip verification [TEST-HYDRATE-006]

- **Traces**: `REQ-HYDRATE-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; datetime type-tag round-trip, dataclass reconstruction, unencodable value drop with warning, plain JSON-native passthrough without tags
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `datetime` round-trips through the `datetime` type tag to an equal value, a dataclass instance round-trips to an equal instance, an unencodable value (and `None` async_results/signals in `v0.0.20`) is dropped with a warning, and a non-`None` plain JSON-native value round-trips with no type tags added.

#### Scenario: Traced requirement 006 holds

- **WHEN** payloads holding a datetime, a dataclass instance, an unencodable value, and a plain JSON-native value are serialized and deserialized in-process
- **THEN** decoded values SHALL equal the originals exactly, the unencodable entry SHALL be absent, and plain JSON SHALL carry no type tags

### Requirement: server fetch caching verification [TEST-HYDRATE-007]

- **Traces**: `REQ-HYDRATE-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; self-site GET cache hit and miss, non-GET body hash keying, binary Accept header keying, external URL non-caching, clear_cache invalidation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the first self-site GET issues one network request and an identical second GET issues zero additional requests returning an equal response (keyed by resolved path, SHA-256 body hash for non-GET, and `Accept` header for binary responses); two identical external fetches issue two network requests; after `clear_cache()` the next self-site GET issues a new network request.

#### Scenario: Traced requirement 007 holds

- **WHEN** self-site and external fetches run against a counting fake transport, including a cache clear
- **THEN** network request counts and returned responses SHALL match expectations exactly

### Requirement: transfer fetch data exclusion verification [TEST-HYDRATE-008]

- **Traces**: `REQ-HYDRATE-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; self-site textual entry inclusion, external and empty body exclusion, 204 and binary media type exclusion, JSON inclusion at binary-equal size
- **Pass-Criteria**: The traced behavior SHALL hold exactly: transfer data contains only self-site textual entries with status other than `204` and a non-empty body; external, empty, `204`, `application/vnd.webcompy.rpc-frame+bin`, and `application/vnd.webcompy.rpc-stream+bin` entries are absent, while an `application/json` entry of equal size is present.

#### Scenario: Traced requirement 008 holds

- **WHEN** a server fetch cache holding self-site, external, empty, `204`, JSON, and binary entries is converted to transfer data in-process
- **THEN** the transfer mapping SHALL equal the expected self-site textual entries exactly

### Requirement: async-result restoration verification [TEST-HYDRATE-009]

- **Traces**: `REQ-HYDRATE-009`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; restored success state and data, zero async-function invocation, no loading-state observation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after restoration the state is success, the data equals the transferred value, the error is `None`, the original async function invocation count is `0`, and no loading state is ever observed.

#### Scenario: Traced requirement 009 holds

- **WHEN** a transferred value is restored into a counting async result in-process
- **THEN** state, data, and error SHALL match expectations exactly with zero function invocations and zero loading observations

### Requirement: async-result payload precedence verification [TEST-HYDRATE-010]

- **Traces**: `REQ-HYDRATE-010`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; open-window matching success restoration, missing payload entry fallback, closed-window fallback despite matching component name
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in an open window with a matching `success` entry the result restores with zero async-function invocations; with no entry or a closed window the async function runs exactly once through the normal lifecycle, even when the payload names the same component.

#### Scenario: Traced requirement 010 holds

- **WHEN** `use_async_result` setups run in-process against fake payloads covering open-window match, no entry, and closed-window cases
- **THEN** restored data and async-function invocation counts SHALL match expectations exactly in every case

### Requirement: browser fetch cache seeding verification [TEST-HYDRATE-011]

- **Traces**: `REQ-HYDRATE-011`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; seeded transfer response equality with zero network, unseeded URL network fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fetch for a seeded transferred URL returns a response equal in status, headers, and body with zero network requests, and a fetch for an unseeded URL issues exactly one network request returning the network response.

#### Scenario: Traced requirement 011 holds

- **WHEN** transferred entries are seeded into a browser fetch port backed by a counting fake transport and both URLs are fetched
- **THEN** network request counts SHALL be `0` and `1` respectively and the seeded response SHALL equal the transferred entry exactly

### Requirement: HTML data script injection verification [TEST-HYDRATE-012]

- **Traces**: `REQ-HYDRATE-012`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; prerendered data script placement and payload equality, non-prerendered script absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: prerendered HTML contains the `__webcompy_data__` script at the end of the body immediately before the app-loader scripts, its content HTML-unescapes to JSON equal to the collected payload, and non-prerendered HTML contains no data script.

#### Scenario: Traced requirement 012 holds

- **WHEN** HTML is generated in-process with prerendering enabled and disabled
- **THEN** the data script position and decoded payload SHALL match expectations exactly, with no data script in the disabled case

### Requirement: app.run payload restoration verification [TEST-HYDRATE-013]

- **Traces**: `REQ-HYDRATE-013`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; valid payload seeding and script removal, missing payload provides no sections, initial-window signal restoration, render-failure payload closure, hydration-disabled and JavaScript-callback closure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a valid data script, the fetch cache is seeded, all three DI sections equal the payload sections during setup, and the script element is removed; with no script, no section is provided; signal restoration occurs only in the initial window, including on render failure, hydration-disabled, and JavaScript-callback cases.

#### Scenario: Traced requirement 013 holds

- **WHEN** app startup runs against a fake DOM covering valid/missing scripts, failing render, hydration disabled, and a JavaScript-originated callback
- **THEN** provided sections, script removal, and restoration outcomes SHALL match expectations exactly

### Requirement: transfer collection verification [TEST-HYDRATE-014]

- **Traces**: `REQ-HYDRATE-014`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; four-section collection, signal-less component omission, duplicate instance distinct transfer ids, base64 resource and successful async selection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all four sections equal expectations, with fetches equal to port transfer data, resources equal to base64 of recorded bytes, async entries only for successful transferable results, and signals by attribute name; a signal-less component is absent from `signals` and duplicate instances keep distinct ids and values.

#### Scenario: Traced requirement 014 holds

- **WHEN** collection runs over a tree with fetches, resources, async results, signals, a signal-less component, and duplicate instances
- **THEN** every section mapping SHALL equal the expected mapping exactly

### Requirement: compressed payload round-trip verification [TEST-HYDRATE-015]

- **Traces**: `REQ-HYDRATE-015`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; above-threshold compressed envelope round-trip, unflagged direct JSON parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a payload serialized above the threshold carries the `__webcompy_compressed__` envelope with its version, deserializes equal to the original payload in every section, and an unflagged payload deserializes identically to direct JSON parsing.

#### Scenario: Traced requirement 015 holds

- **WHEN** oversized and unflagged payloads are serialized and deserialized in-process
- **THEN** envelope presence, version, and every deserialized section SHALL match expectations exactly

### Requirement: embedded resource key verification [TEST-HYDRATE-016]

- **Traces**: `REQ-HYDRATE-016`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; resource DI key import, embedded resource base64 decode with zero HTTP fetch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `RESOURCE_DATA_KEY` imports from `webcompy.di`, and a resource load for a mapped path returns the base64-decoded bytes with zero HTTP fetch requests issued.

#### Scenario: Traced requirement 016 holds

- **WHEN** the key is imported and a mapped resource path is loaded against a counting fake transport in-process
- **THEN** the returned content SHALL equal the decoded entry exactly and the fetch count SHALL be `0`

### Requirement: SSR resource recording verification [TEST-HYDRATE-017]

- **Traces**: `REQ-HYDRATE-017`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; loaded resource base64 recording, failed load omission, repeated path single entry, cross-page resource isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a loaded resource appears in `resources` as base64 of its bytes, a failed load is absent, two loads of one path in one pass yield one entry, and page B resources contain `documents/b.md` without `documents/a.md` while page A contains only `documents/a.md`.

#### Scenario: Traced requirement 017 holds

- **WHEN** server rendering and two-page generation run in-process with successful, failed, repeated, and cross-page resource loads
- **THEN** every `resources` mapping SHALL equal the expected mapping exactly

### Requirement: full text-resource transfer verification [TEST-HYDRATE-018]

- **Traces**: `REQ-HYDRATE-018`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; all-text mode full allowlisted embedding, order-independent page resources, binary resource exclusion, navigation zero endpoint requests, oversize text embedding
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `all-text` mode every generated page payload contains all allow-listed text resources regardless of generation order, a binary `assets/logo.png` entry is absent, a client-side navigation load issues zero resource-endpoint requests, and an oversize text resource is still embedded.

#### Scenario: Traced requirement 018 holds

- **WHEN** generation runs in-process in `all-text` mode over multiple routes and paths, followed by a simulated client-side navigation load
- **THEN** every page `resources` mapping SHALL equal the expected allow-listed text set exactly and the endpoint request count SHALL be `0`

### Requirement: compression over resources verification [TEST-HYDRATE-019]

- **Traces**: `REQ-HYDRATE-019`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; threshold-triggered compression with resources, resources equality after decompression, absence of resource-specific envelope fields
- **Pass-Criteria**: The traced behavior SHALL hold exactly: when the unencoded payload exceeds `compression_threshold`, the serialized output decompresses to JSON whose `resources` section equals the original resources mapping, with no resource-specific envelope fields present.

#### Scenario: Traced requirement 019 holds

- **WHEN** a version 3 payload with large resources is serialized above threshold and decompressed in-process
- **THEN** the decompressed `resources` mapping SHALL equal the original mapping exactly
