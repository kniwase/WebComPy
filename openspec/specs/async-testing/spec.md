# async-testing Specification

## Purpose

Verification specification for async utilities and the HTTP client: each requirement traces exactly one `REQ-ASYNC-*` requirement to deterministic tier-1 pass criteria using fake fetch ports and in-process async execution.

## Requirements

### Requirement: Async reactive integration verification [TEST-ASYNC-001]

- **Traces**: `REQ-ASYNC-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial pending-to-loading transition, success value and predicates, failure retaining last success or default
- **Pass-Criteria**: The traced behavior SHALL hold exactly: pending precedes loading, success exposes the exact value, failure retains the last success or default, and predicates mirror state at every step.

#### Scenario: Traced requirement 001 holds

- **WHEN** the async-result composable runs resolving and failing operations
- **THEN** state, data, error, and predicate values SHALL match each step exactly

### Requirement: Browser HTTP requests verification [TEST-ASYNC-002]

- **Traces**: `REQ-ASYNC-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; HTTP verbs (JSON/body_data/form_data) via FETCH_PORT_KEY in browser and server, missing FETCH_PORT_KEY or server form_element WebComPyHttpClientException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: verb methods for JSON, `body_data`, and `form_data` dispatch through `FETCH_PORT_KEY` in both browser and server contexts, while `form_element` on server or missing `FETCH_PORT_KEY` raises `WebComPyHttpClientException`.

#### Scenario: Traced requirement 002 holds

- **WHEN** client verbs and `form_data` run through the fake/server fetch port and `form_element` or missing-port calls run on the server
- **THEN** dispatched requests and `WebComPyHttpClientException` errors SHALL match expectations exactly

### Requirement: HTTP response accessors verification [TEST-ASYNC-003]

- **Traces**: `REQ-ASYNC-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; response status/ok/headers metadata accuracy, raise-for-status passing on success and raising on error status
- **Pass-Criteria**: The traced behavior SHALL hold exactly: status, ok flag, and headers equal the canned response, and raise-for-status fails only on non-success statuses.

#### Scenario: Traced requirement 003 holds

- **WHEN** canned success and error responses are inspected through the response object
- **THEN** metadata SHALL equal the canned values and error raising SHALL match status exactly
