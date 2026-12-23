# Delta for async

## REMOVED Requirements

### Requirement: HTTP requests shall be made from the browser [REQ-ASYNC-002]
**Reason**: Incorrectly stated server-side HTTP client requests are rejected; `HttpClient` routes JSON, `body_data`, and `form_data` via `inject(FETCH_PORT_KEY)`, which works on both browser (`BrowserFetchPort`) and server (`ServerFetchPort`), failing only when `FETCH_PORT_KEY` is unprovided or `form_element` is passed without a browser.
**Migration**: Replaced by `HttpClient dispatches via injected FetchPort across browser and server [REQ-ASYNC-002]`.

## ADDED Requirements

### Requirement: HttpClient dispatches via injected FetchPort across browser and server [REQ-ASYNC-002]

- **Boundary**: `contract`

`HttpClient` SHALL dispatch common HTTP methods for JSON, `body_data`, and `form_data` through `inject(FETCH_PORT_KEY)` in both browser and server render contexts, wrapping port or missing-injection errors in `WebComPyHttpClientException`. `form_element` requests SHALL require a browser environment and raise `WebComPyHttpClientException` on the server.

#### Scenario: [Contract] Fetching JSON data via injected FetchPort

- **WHEN** a developer awaits an `HttpClient` GET request inside a browser or server render context with `FETCH_PORT_KEY` provisioned
- **THEN** a `Response` SHALL be returned exposing text, headers, status code, ok flag, and parsed JSON

#### Scenario: [Contract] Posting form_data works via multipart port dispatch

- **WHEN** a developer posts `form_data` through `HttpClient`
- **THEN** a multipart `bytes` body SHALL be sent via `FETCH_PORT_KEY.fetch(...)`

#### Scenario: [Contract] Missing FetchPort or server form_element raises WebComPyHttpClientException

- **WHEN** `HttpClient` dispatches without a provisioned `FETCH_PORT_KEY` or sends `form_element` outside a browser
- **THEN** `WebComPyHttpClientException` SHALL be raised
