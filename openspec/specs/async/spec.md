# Async Utilities and HTTP Client

## Purpose

Web applications frequently need to perform asynchronous operations: fetching data from APIs, loading resources, or running long computations. In a reactive system, these operations integrate directly with the signal graph so completion updates flow into the UI automatically.

WebComPy provides `use_async_result` for structured reactive async state with loading/error/success predicates, `use_async` for fire-and-forget async operations, `AsyncResult` as a standalone async state container, and `HttpClient` for making HTTP requests from the browser. Together, these enable developers to work with asynchronous data using the same patterns as synchronous reactive state.

`Suspense` is a complementary approach — a declarative async boundary that shows fallback content while children load and swaps to real content when complete. In SSR, `Suspense` awaits children (with a configurable timeout) so resolved data appears in the output HTML. During hydration, `AsyncResult` states are restored from a transfer payload, eliminating duplicate fetches and the flash of loading states. See the `suspense` spec for details.

## Requirements

### Requirement: Async operations shall integrate with the reactive system [REQ-ASYNC-001]

- **Boundary**: `api`

Developers SHALL be able to create reactive async state that starts pending and updates automatically when an operation completes. The async result container SHALL expose pending, loading, success, and error state signals with boolean computed predicates, and the composable SHALL bind execution and cleanup to the component lifecycle.

#### Scenario: [API] Loading data on mount

- **WHEN** a developer calls the async-result composable with a fetch function inside component setup
- **THEN** the state SHALL start pending, transition to loading after rendering, and on success expose the result value with success state and predicate true

#### Scenario: [API] Failure retains last successful value

- **WHEN** the operation raises after a prior success
- **THEN** the state SHALL be error, the error signal SHALL hold the exception, and the data signal SHALL retain the last successful value or its default

#### Scenario: [API] Predicates mirror state

- **WHEN** a developer reads the pending, loading, success, and error predicates
- **THEN** each SHALL be a computed boolean reflecting the current state and suitable as a switch condition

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
