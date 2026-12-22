# Async Utilities and HTTP Client

## Purpose

Web applications frequently need to perform asynchronous operations: fetching data from APIs, loading resources, or running long computations. In a reactive system, these operations must integrate seamlessly — when an async operation completes, its result should flow into the reactive graph just like any synchronous state change, triggering UI updates automatically.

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

### Requirement: HTTP requests shall be made from the browser [REQ-ASYNC-002]

- **Boundary**: `contract`

The HTTP client SHALL provide methods for the common HTTP verbs in the browser environment through the fetch port. Requests dispatched outside a live browser client SHALL raise the HTTP client exception type.

#### Scenario: [Contract] Fetching JSON data

- **WHEN** a developer awaits a client GET request
- **THEN** a response object SHALL be returned exposing text, headers, status code, and ok flag, with parsed JSON available from the body

#### Scenario: [Contract] Posting form data

- **WHEN** a developer posts form fields through the client
- **THEN** a form-data body SHALL be constructed in the browser and sent with the request

#### Scenario: [Contract] Server dispatch is rejected

- **WHEN** a client request is dispatched on the server without a browser
- **THEN** the HTTP client exception type SHALL be raised

### Requirement: HTTP responses shall provide convenient accessors [REQ-ASYNC-003]

- **Boundary**: `api`

HTTP client requests SHALL return a response object exposing status code, ok flag, and headers, with a raise-for-status operation that fails on non-success status codes.

#### Scenario: [API] Response metadata is exposed

- **WHEN** a response is received
- **THEN** its status code, ok flag, and headers SHALL reflect the actual response

#### Scenario: [API] Error responses raise

- **WHEN** raise-for-status is called on a non-success response
- **THEN** the HTTP client exception type SHALL be raised
