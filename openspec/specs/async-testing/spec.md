# async-testing Specification

## Purpose

Verification specification for async utilities and the HTTP client: each requirement traces exactly one `REQ-ASYNC-*` requirement to deterministic tier-1 pass criteria using fake fetch ports and in-process async execution.

## Requirements

### Requirement: Async reactive integration verification [TEST-ASYNC-001]

- **Traces**: `REQ-ASYNC-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: pending precedes loading, success exposes the exact value, failure retains the last success or default, and predicates mirror state at every step.

#### Scenario: Traced requirement 001 holds

- **WHEN** the async-result composable runs resolving and failing operations
- **THEN** state, data, error, and predicate values SHALL match each step exactly

### Requirement: Browser HTTP requests verification [TEST-ASYNC-002]

- **Traces**: `REQ-ASYNC-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: verb methods dispatch through the fetch port, form posts construct form data, and server dispatch raises the HTTP client exception.

#### Scenario: Traced requirement 002 holds

- **WHEN** client verbs and form posts run through the fake fetch port and on the server
- **THEN** dispatched requests and the server exception SHALL match expectations exactly

### Requirement: HTTP response accessors verification [TEST-ASYNC-003]

- **Traces**: `REQ-ASYNC-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: status, ok flag, and headers equal the canned response, and raise-for-status fails only on non-success statuses.

#### Scenario: Traced requirement 003 holds

- **WHEN** canned success and error responses are inspected through the response object
- **THEN** metadata SHALL equal the canned values and error raising SHALL match status exactly
