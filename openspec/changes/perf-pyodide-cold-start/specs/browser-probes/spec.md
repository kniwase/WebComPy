# Spec Delta

## MODIFIED Requirements

### Requirement: Initial probe set shall cover the core environment contracts

The initial probe set SHALL include probes for: `asyncio.sleep(0)` and scheduler microtask ordering under WebLoop, `create_proxy`/`destroy` lifecycle (including idempotent destroy and survival across awaits), `js` `to_js`/`is_none`/`undefined` interop, lazy `_PyScriptBrowserModule` live `window` global delegation (and `dir(browser)`), and `Text.splitText` UTF-16 boundary splitting. Each probe file SHALL document its contract in its module docstring.

#### Scenario: Initial probes are present
- **WHEN** the `tests/browser/probes/` directory is listed
- **THEN** at least one file matching each of the five contract areas above SHALL exist
