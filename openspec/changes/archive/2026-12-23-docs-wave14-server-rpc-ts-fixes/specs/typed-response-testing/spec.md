# Delta for typed-response-testing

## MODIFIED Requirements

### Requirement: metadata encoder verification [TEST-TRESP-001]

- **Traces**: `REQ-TRESP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: typed values (`bytes`, `bytearray`, `memoryview`, `set`, `frozenset`, `tuple`, `decimal`, `datetime`, `date`, `time`, `uuid`, `path`) encode to the stated tagged payload/meta pairs, plain values encode with empty meta, and model values encode through their dump mapping.

#### Scenario: Traced requirement 001 holds

- **WHEN** tagged, pure-JSON, and `model_dump()` values are encoded
- **THEN** each body and meta pair SHALL equal the stated values exactly

### Requirement: FastAPI contrib verification [TEST-TRESP-004]

- **Traces**: `REQ-TRESP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: Default `TypedJSONResponse({"name": "alice"})` SHALL produce body exactly `{"name": "alice"}` and no `X-WebComPy-Transfer-Meta` header. With Starlette absent, importing `webcompy_server` or `webcompy_server.contrib` SHALL raise `ImportError`, while importing `encode_with_meta` from `webcompy.hydration` SHALL succeed.

#### Scenario: Traced requirement 004 holds

- **WHEN** a plain payload is returned by default and imports run with Starlette absent
- **THEN** the body SHALL equal `{"name": "alice"}` with no meta header, `webcompy_server` / `contrib` imports SHALL raise `ImportError`, and `encode_with_meta` import SHALL succeed
