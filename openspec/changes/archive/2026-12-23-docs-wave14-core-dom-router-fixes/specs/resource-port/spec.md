# Delta for resource-port

## MODIFIED Requirements

### Requirement: `BrowserResourcePort` reads resources from the hydration payload or fetches from the resource endpoint [REQ-RESPORT-008]

- **Boundary**: `contract`

`BrowserResourcePort(base_url, *, resource_version=None)` SHALL require a live client (`WebComPyException` otherwise), reject empty, absolute, and `..` paths, return base64 payload entries and cached bytes before fetching, and otherwise GET `{base_url}_webcompy-resource/{path}` plus `?v={resource_version}` when set, coalescing concurrent fetches and raising `ResourceNotFoundError` on fetch failure.

#### Scenario: [Contract] Embedded resource returned from payload

- **WHEN** the payload contains a base64 entry for `"templates/card.html"` and `load_text` runs
- **THEN** the decoded content SHALL be returned and no fetch SHALL be issued

#### Scenario: [Contract] Embedded bytes returned from payload

- **WHEN** the payload contains a base64 entry for `"icons/star.png"` and `load_bytes` runs
- **THEN** the decoded raw bytes SHALL be returned and no fetch SHALL be issued

#### Scenario: [Contract] Resource not in payload triggers fetch

- **WHEN** the payload lacks `"templates/late.html"` and `load_text` runs
- **THEN** a GET SHALL be issued for `{base_url}_webcompy-resource/templates/late.html` and a successful response SHALL be returned as text

#### Scenario: [Contract] Versioned resource URL appends cache-busting query string

- **WHEN** a port with `resource_version="a1b2c3d4"` fetches `"documents/guide.md"` absent from the payload
- **THEN** the fetch SHALL target `"/_webcompy-resource/documents/guide.md?v=a1b2c3d4"` for base URL `"/"`

#### Scenario: [Contract] Fetch failure raises ResourceNotFoundError

- **WHEN** the resource fetch returns a non-success status or raises
- **THEN** `ResourceNotFoundError` SHALL be raised with the path and both the payload miss and fetch failure identified

#### Scenario: [Contract] Live client environment required

- **WHEN** `BrowserResourcePort` is constructed outside a live client
- **THEN** `WebComPyException` SHALL be raised
