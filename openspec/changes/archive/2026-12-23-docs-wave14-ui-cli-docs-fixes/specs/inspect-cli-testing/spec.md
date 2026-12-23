# Delta for inspect-cli-testing

## MODIFIED Requirements

### Requirement: DOM query verification [TEST-INSPECT-005]

- **Traces**: `REQ-INSPECT-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text query for `h1` returns `{"results": ["Hello World"]}`; `visible` query returns `{"results": [true]}`; text query for `li` with three items returns the three exact strings in document order; `count` returns `[N]` for `N >= 1` matches and `[]` for `0` matches in `v0.0.20`; an unknown property on a matched element prints a JSON error and exits `1`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `query` runs for text, visibility, multiple elements, matched/unmatched count, and an unknown property against a fixed page
- **THEN** `results` values and the unknown-property exit code SHALL equal the exact values stated above

### Requirement: Pyexec harness evaluation verification [TEST-INSPECT-012]

- **Traces**: `REQ-INSPECT-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single-shot results equal the exact `stdout` and `result_repr` values in the scenario; `--file` returns the same six JSON keys; division by zero returns the exact `exc_type` with non-null `traceback`; REPL state persists across inputs; `--wait-for` waits before evaluation; `--repl-timeout` default `300` exits `124` on idle timeout and `130` on `SIGINT`; production-server request count equals `0`.

#### Scenario: Traced requirement 012 holds

- **WHEN** `pyexec` runs `"print(2+2)"` and `"2+2"`, via `--file`, with `"1/0"`, with `--wait-for`, and in `--repl` (including `--repl-timeout`) while a production server is running
- **THEN** `stdout`, `result_repr`, six-key schema, `exc_type`, timeout exit `124`, and production-server request count `0` SHALL hold with exact equality
