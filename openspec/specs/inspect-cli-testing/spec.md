# inspect-cli-testing Specification

## Purpose

Verification specification for `inspect-cli`, including the absorbed `pyexec` capability: each requirement traces exactly one `REQ-INSPECT-*` requirement to deterministic pass criteria. Browser-driving checks and server-subprocess lifecycle checks are `tier-2` because they require real Chromium or a real server process. `TEST-INSPECT-010` is `tier-1` in-process with the `playwright` import blocked. For `TEST-INSPECT-012`, parser and code-source resolution is `tier-1`-verifiable in-process, but traced evaluation and harness confinement require a real browser harness, so the traced requirement is `tier-2`. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: PID file lifecycle verification [TEST-INSPECT-001]

- **Traces**: `REQ-INSPECT-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; fresh PID record exact field equality, stale PID record replacement, verified running server conflict error and exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the PID file parses to the exact `pid`, `port`, `url`, and `config_path` record for the started server; a stale record is replaced by the new record; a verified running server on the port yields a JSON error and exit `1`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `serve` starts on a free port, then again with a stale PID file for a second port, then again on a port with a verified running server
- **THEN** `.tmp/webcompy-inspect/N.pid` SHALL equal `{"pid": P, "port": N, "url": "http://localhost:N/", "config_path": "..."}` with P equal to the subprocess pid, the stale record SHALL be replaced, and the conflicting-port case SHALL exit `1` with a JSON error

### Requirement: Server stop verification [TEST-INSPECT-002]

- **Traces**: `REQ-INSPECT-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; running server stopped JSON and PID removal, missing PID error JSON exit, custom timeout wait bound, stale PID stopped-false exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: success prints stopped-true JSON and removes the PID file; a missing PID file prints error-only JSON and exits `1`; `--timeout 30` sets the wait bound to `30` with no elapsed-time assertion; a stale PID file prints stopped-false JSON, is removed, and exits `1`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `stop` runs against a running server, a port with no PID file, a running server with `--timeout 30`, and a stale PID file
- **THEN** outputs SHALL equal `{"stopped": true, "port": 8080}`, `{"error": "No server found on port 9999"}` with exit `1`, wait bound `30`, and `{"stopped": false, "port": 8080, "error": "No server found on port 8080"}` with exit `1` respectively

### Requirement: Screenshot capture verification [TEST-INSPECT-003]

- **Traces**: `REQ-INSPECT-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; full-page PNG output, selector-scoped PNG output, wait-for visibility capture gate, missing selector JSON error exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--full-page --output page.png` creates a PNG file for the full page; `--selector "#my-widget" --output widget.png` creates a PNG containing only that element; `--wait-for "#webcompy-app"` captures only after that selector is visible; a missing selector prints a JSON error and exits `1`.

#### Scenario: Traced requirement 003 holds

- **WHEN** screenshots run with `--full-page`, with `--selector`, with `--wait-for`, and with a missing selector against a fixed page
- **THEN** output files SHALL contain the exact expected PNG regions and the missing-selector case SHALL exit `1` with a JSON error

### Requirement: Console collection verification [TEST-INSPECT-004]

- **Traces**: `REQ-INSPECT-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; level-filtered message order and field equality, wait-for initialization message inclusion, wait duration collection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `--level warning`, the `messages` array equals exactly the fixed page `error` and `warning` entries in emission order, each with equal `type`, `text`, and `location`; with `--wait-for`, initialization messages emitted before visibility are included and collection runs for the `--wait` duration value.

#### Scenario: Traced requirement 004 holds

- **WHEN** `console` runs with `--level warning` and separately with `--wait-for "#webcompy-app"` against a fixed page emitting known messages
- **THEN** the `messages` array SHALL equal the exact expected entries stated above

### Requirement: DOM query verification [TEST-INSPECT-005]

- **Traces**: `REQ-INSPECT-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; text query result equality, visibility query result equality, multi-element document order, count matched and zero-match boundaries, unknown property JSON error exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text query for `h1` returns `{"results": ["Hello World"]}`; `visible` query returns `{"results": [true]}`; text query for `li` with three items returns the three exact strings in document order; `count` returns `[N]` for `N >= 1` matches and `[]` for `0` matches in `v0.0.20`; an unknown property on a matched element prints a JSON error and exits `1`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `query` runs for text, visibility, multiple elements, matched/unmatched count, and an unknown property against a fixed page
- **THEN** `results` values and the unknown-property exit code SHALL equal the exact values stated above

### Requirement: Click and wait verification [TEST-INSPECT-006]

- **Traces**: `REQ-INSPECT-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; click JSON output, click with wait-for appeared true output
- **Pass-Criteria**: The traced behavior SHALL hold exactly: clicking `#increment-btn` prints `{"clicked": true, "selector": "#increment-btn"}`; clicking `#submit-btn` with `--wait-for ".success-message"` prints `clicked` true with `wait_for` equal to `".success-message"` and `appeared` equal to `true` exactly when that selector becomes visible.

#### Scenario: Traced requirement 006 holds

- **WHEN** `click` runs on a button alone and on a button with `--wait-for` against a fixed page
- **THEN** JSON output SHALL equal the exact objects stated above

### Requirement: Navigate and readiness verification [TEST-INSPECT-007]

- **Traces**: `REQ-INSPECT-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; path join current_url equality, page title equality under wait-for readiness
- **Pass-Criteria**: The traced behavior SHALL hold exactly: navigating from `http://localhost:8080/` to `/about` with `--wait-for "#about-page"` prints `{"current_url": "http://localhost:8080/about", "title": "About"}` for a fixed page with that title.

#### Scenario: Traced requirement 007 holds

- **WHEN** `navigate` runs to `/about` with `--wait-for "#about-page"` against a fixed page
- **THEN** JSON output SHALL equal `{"current_url": "http://localhost:8080/about", "title": "About"}` exactly

### Requirement: Page expectation verification [TEST-INSPECT-008]

- **Traces**: `REQ-INSPECT-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; holding exact visible substring attribute expectations pass, failing exact expectation actual and exit, console no-error pass condition
- **Pass-Criteria**: The traced behavior SHALL hold exactly: holding exact, `visible`, substring, and attribute expectations pass in order with `failed` equal to `[]` and exit `0`; a failing exact expectation records the exact `actual` text and exits `1`; `console:no-error` passes exactly when zero `error` messages were collected.

#### Scenario: Traced requirement 008 holds

- **WHEN** `verify` runs with holding exact, visible, substring, and attribute expectations, with a failing exact expectation, and with `console:no-error` against fixed pages
- **THEN** `passed` SHALL list each holding expectation, the failing case SHALL produce `{"expect": "h1=Goodbye", "actual": "Hello World"}` with exit `1`, and exit `0` SHALL occur only when `failed` is empty

### Requirement: Independent browser session verification [TEST-INSPECT-009]

- **Traces**: `REQ-INSPECT-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; per-invocation browser launch count, per-invocation browser close count, session state isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each browser-driving invocation launches exactly one fresh browser and closes it before exit, so browser launch count and close count each equal the invocation count and no session state is shared between invocations.

#### Scenario: Traced requirement 009 holds

- **WHEN** two consecutive `screenshot` invocations run against the same fixed URL
- **THEN** launch count SHALL equal `2`, close count SHALL equal `2`, and the two sessions SHALL share no state

### Requirement: Missing Playwright verification [TEST-INSPECT-010]

- **Traces**: `REQ-INSPECT-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser subcommand missing-playwright stderr and exit, pyexec missing-playwright stderr and exit, zero launch count
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with the `playwright` import blocked in-process, a browser-driving subcommand and `pyexec` each print the installation instructions to stderr, exit `1`, and launch zero browsers and zero harness sessions.

#### Scenario: Traced requirement 010 holds

- **WHEN** `screenshot` and `pyexec` run in-process with the `playwright` import blocked
- **THEN** stderr SHALL contain the installation instructions, exit code SHALL equal `1`, and launch counts SHALL equal `0`

### Requirement: Serve subprocess launch verification [TEST-INSPECT-011]

- **Traces**: `REQ-INSPECT-011`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; auto free port JSON source app, explicit port JSON, dev and runtime-serving flag forwarding, omitted config discovery, SSG source and directory serving
- **Pass-Criteria**: The traced behavior SHALL hold exactly: omitted `--port` prints a free port, subprocess `pid`, and `"source": "app"`; `--port 8080` prints port `8080`; `--dev` and `--runtime-serving local` are forwarded exactly; omitted `--config` discovers config by `webcompy start` rules; `--source=ssg --dist SITE_DIR` prints `"source": "ssg"` and serves that directory.

#### Scenario: Traced requirement 011 holds

- **WHEN** `serve` runs with auto port, explicit port, `--dev`, `--runtime-serving local`, omitted config, and `--source=ssg --dist SITE_DIR`
- **THEN** printed JSON SHALL include the exact port and `source` values stated above, forwarded arguments SHALL equal the supplied flags, and SSG content SHALL equal the `SITE_DIR` content

### Requirement: Pyexec harness evaluation verification [TEST-INSPECT-012]

- **Traces**: `REQ-INSPECT-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; single-shot stdout and result_repr equality, file mode six-key schema and exception traceback, REPL state persistence and timeout exit, wait-for pre-evaluation gate, production server zero-request isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single-shot results equal the exact `stdout` and `result_repr` values in the scenario; `--file` returns the same six JSON keys; division by zero returns the exact `exc_type` with non-null `traceback`; REPL state persists across inputs; `--wait-for` waits before evaluation; `--repl-timeout` default `300` exits `124` on idle timeout and `130` on `SIGINT`; production-server request count equals `0`.

#### Scenario: Traced requirement 012 holds

- **WHEN** `pyexec` runs `"print(2+2)"` and `"2+2"`, via `--file`, with `"1/0"`, with `--wait-for`, and in `--repl` (including `--repl-timeout`) while a production server is running
- **THEN** `stdout`, `result_repr`, six-key schema, `exc_type`, timeout exit `124`, and production-server request count `0` SHALL hold with exact equality
