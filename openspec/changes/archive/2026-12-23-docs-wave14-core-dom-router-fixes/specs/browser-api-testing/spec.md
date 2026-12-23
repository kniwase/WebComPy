# Delta for browser-api-testing

## MODIFIED Requirements

### Requirement: fetch port access verification [TEST-BAPI-004]

- **Traces**: `REQ-BAPI-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: JSON, `body_data`, and `form_data` requests reach `FETCH_PORT_KEY.fetch` with exact URL, method, headers, and multipart/serialized body without touching raw `browser.fetch`; only `form_element` uses raw fetch with `FormData` and `FFI_PORT_KEY.to_js(headers)`.

#### Scenario: Traced requirement 004 holds

- **WHEN** JSON, `body_data`, `form_data`, and `form_element` requests are sent through the ajax module in the Pyodide harness
- **THEN** every stated pass criterion SHALL hold with exact request arguments and exact fetch-call counts per path

### Requirement: lazy browser proxy verification [TEST-BAPI-009]

- **Traces**: `REQ-BAPI-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `browser.document` is the live `window.document`; initialization iterates `dir(js)` zero times with `pyodide` immediately present and `browser.js` raising `AttributeError`; a late-assigned `window` global reads back its current value; `dir(browser)` includes module attributes and JS names.

#### Scenario: Traced requirement 009 holds

- **WHEN** the proxy initializes, `browser.document` and `browser.js` are read, and a new `window` global is assigned and read back in the Pyodide harness
- **THEN** every stated pass criterion SHALL hold with exact identity, `AttributeError` on `browser.js`, iteration count of zero, and exact name-set inclusion

### Requirement: worker async scheduling verification [TEST-BAPI-010]

- **Traces**: `REQ-BAPI-010`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: without a live-client context a scheduled coroutine completes on the worker loop with zero `asyncio.run` calls and zero missing-context warnings; when `is_live_client()` is true with a scheduler port, scheduling delegates exactly once and pending tasks drain to zero.

#### Scenario: Traced requirement 010 holds

- **WHEN** coroutines are scheduled in the worker harness with `is_live_client()` false and again true with a provided scheduler port
- **THEN** every stated pass criterion SHALL hold with exact delegation counts, warning counts of zero, and drained pending count of zero
