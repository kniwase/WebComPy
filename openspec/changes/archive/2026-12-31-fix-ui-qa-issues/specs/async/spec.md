## MODIFIED Requirements

### Requirement: HTTP responses shall provide convenient accessors [REQ-ASYNC-003]

- **Boundary**: `api`

HTTP client requests SHALL return a response object exposing status code, ok flag, headers, decoded text, and raw `content: bytes` (defaulting to `b""` and forwarded from the underlying fetch port response even when `text` is empty for binary media types), with a raise-for-status operation that fails on non-success status codes.

#### Scenario: [API] Response metadata is exposed

- **WHEN** a response is received
- **THEN** its status code, ok flag, headers, text, and raw bytes `content` SHALL reflect the actual response

#### Scenario: [API] Binary response forwards raw content bytes

- **WHEN** the fetch port returns an `application/octet-stream` response with empty `text` and non-empty `content` bytes
- **THEN** the HTTP client response SHALL preserve `text == ""` and expose the exact `content` bytes

#### Scenario: [API] Error responses raise

- **WHEN** raise-for-status is called on a non-success response
- **THEN** the HTTP client exception type SHALL be raised
