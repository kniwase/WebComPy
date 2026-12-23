# Delta for async-testing

## MODIFIED Requirements

### Requirement: Browser HTTP requests verification [TEST-ASYNC-002]

- **Traces**: `REQ-ASYNC-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: verb methods for JSON, `body_data`, and `form_data` dispatch through `FETCH_PORT_KEY` in both browser and server contexts, while `form_element` on server or missing `FETCH_PORT_KEY` raises `WebComPyHttpClientException`.

#### Scenario: Traced requirement 002 holds

- **WHEN** client verbs and `form_data` run through the fake/server fetch port and `form_element` or missing-port calls run on the server
- **THEN** dispatched requests and `WebComPyHttpClientException` errors SHALL match expectations exactly
