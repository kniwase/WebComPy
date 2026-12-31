## MODIFIED Requirements

### Requirement: HTTP response accessors verification [TEST-ASYNC-003]

- **Traces**: `REQ-ASYNC-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; status/ok/headers/text/`content` accuracy, binary `application/octet-stream` raw-bytes forwarding, raise-for-status error check
- **Pass-Criteria**: SHALL hold: status, ok, headers, text, and `content` bytes equal the canned response (incl. empty `text` with binary `content`); raise-for-status fails only on non-success status.

#### Scenario: Traced requirement 003 holds

- **WHEN** canned success, error, and `application/octet-stream` binary responses are returned through the fetch port and inspected through the response object
- **THEN** metadata, `text`, `content`, and error raising SHALL match the canned values exactly
