# Delta for json-rpc-testing

## MODIFIED Requirements

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream verification [TEST-JRPC-009]

- **Traces**: `REQ-JRPC-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: flagged streams return the stated status, headers, and ordered events; pre-iteration binary negotiation uses `application/vnd.webcompy.rpc-stream+bin` when `Accept` allows and element schema has binary types or request used WCPB; mid-stream raises emit one error frame and no done.

#### Scenario: Traced requirement 009 holds

- **WHEN** the contract behavior for the HTTP dispatcher shall answer flagged streaming requests with an SSE stream is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The typed browser client shall support RPC middleware on HTTP transports verification [TEST-JRPC-011]

- **Traces**: `REQ-JRPC-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: middleware SHALL observe the procedure name, pre-encoding typed params, mutable headers, and result type on `call`, `notify`, `batch`, and both SSE and WCPB streaming paths; an added `Authorization` header SHALL appear verbatim on the outgoing POST alongside `Content-Type: application/json`.

#### Scenario: Traced requirement 011 holds

- **WHEN** the api behavior for the typed browser client shall support RPC middleware on HTTP transports is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers verification [TEST-JRPC-013]

- **Traces**: `REQ-JRPC-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: core internal dispatch/envelope helpers run single/batch/notify with `webcompy_server` absent and matching error codes; cancellation closes generators; `create_dispatcher_app` and `dispatch_payload` import from `webcompy_server.rpc` and serve.

#### Scenario: Traced requirement 013 holds

- **WHEN** the api behavior for core RPC package shall provide transport-neutral envelope and dispatch helpers is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
