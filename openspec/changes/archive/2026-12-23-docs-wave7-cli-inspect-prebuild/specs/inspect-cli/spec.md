# Spec Delta

## ADDED Requirements

### Requirement: The inspect serve command shall manage PID files for server lifecycle [REQ-INSPECT-001]

- **Boundary**: `contract`

`serve` SHALL create `.tmp/webcompy-inspect/` if absent and write `<port>.pid` as JSON with `pid`, `port`, `url`, and `config_path`. On a port conflict, `serve` SHALL remove a stale PID file whose process is absent or unverified and start; a verified running server SHALL produce a JSON error and exit `1`.

#### Scenario: [Contract] PID file creation

- **WHEN** `serve` successfully starts a server on port N
- **THEN** `.tmp/webcompy-inspect/N.pid` SHALL contain `{"pid": P, "port": N, "url": "http://localhost:N/", "config_path": "..."}`

#### Scenario: [Contract] Cleaning up stale PID file

- **WHEN** `serve` finds a PID file for port N but the process is absent or unverified
- **THEN** the stale PID file SHALL be removed
- **AND** the server SHALL start normally on port N

### Requirement: The inspect stop command shall stop a running server [REQ-INSPECT-002]

- **Boundary**: `api`

`webcompy inspect stop <port>` SHALL verify the PID file process is running and verified, send `SIGTERM`, wait up to `--timeout` seconds (default `10`), escalate to `SIGKILL` if still running, remove PID and log files, and print `{"stopped": true, "port": N}`.

#### Scenario: [API] Stopping a running server

- **WHEN** a developer runs `webcompy inspect stop 8080` and a server is running on port 8080
- **THEN** the server process SHALL receive `SIGTERM`
- **AND** the PID file SHALL be removed
- **AND** JSON output SHALL be `{"stopped": true, "port": 8080}`

#### Scenario: [API] Stopping a non-existent server

- **WHEN** a developer runs `webcompy inspect stop 9999` and no PID file exists for port 9999
- **THEN** JSON output SHALL be `{"error": "No server found on port 9999"}`
- **AND** the exit code SHALL be `1`

#### Scenario: [API] Stopping with custom timeout

- **WHEN** a developer runs `webcompy inspect stop 8080 --timeout 30`
- **THEN** the command SHALL wait up to `30` seconds before escalating to `SIGKILL`

#### Scenario: [API] Stopping with stale PID file

- **WHEN** a developer runs `webcompy inspect stop 8080` and the PID file process no longer exists
- **THEN** the stale PID file SHALL be removed
- **AND** JSON output SHALL include `{"stopped": false, "port": 8080, "error": "No server found on port 8080"}`
- **AND** the exit code SHALL be `1`

### Requirement: The inspect screenshot command shall capture browser screenshots [REQ-INSPECT-003]

- **Boundary**: `api`

`screenshot <url>` SHALL launch headless Chromium, navigate, honor `--wait-for`, capture the full page or the `--selector` element, write the PNG to `--output` with JSON `{"output", "size"}`, or emit JSON `{"screenshot": <base64>}`; a missing selector element SHALL print a JSON error and exit `1`.

#### Scenario: [API] Full-page screenshot

- **WHEN** a developer runs `webcompy inspect screenshot http://localhost:8080/ --full-page --output page.png`
- **THEN** `page.png` SHALL exist containing the full scrollable page as PNG

#### Scenario: [API] Element screenshot

- **WHEN** a developer runs `webcompy inspect screenshot http://localhost:8080/ --selector "#my-widget" --output widget.png`
- **THEN** `widget.png` SHALL exist containing only the `#my-widget` element

#### Scenario: [API] Waiting for element before screenshot

- **WHEN** a developer runs `webcompy inspect screenshot http://localhost:8080/ --wait-for "#webcompy-app" --output app.png`
- **THEN** the browser SHALL wait until `#webcompy-app` is visible before capturing
- **AND** the screenshot SHALL show the fully rendered application

### Requirement: The inspect console command shall collect browser console messages [REQ-INSPECT-004]

- **Boundary**: `api`

`console <url>` SHALL collect messages from navigation while waiting for `--wait-for` and for `--wait` milliseconds (default `5000`), filter by `--level` (default `warning`, including more severe levels), and print `{"messages": [{"type", "text", "location"}]}`.

#### Scenario: [API] Collecting console errors and warnings

- **WHEN** a developer runs `webcompy inspect console http://localhost:8080/ --level warning`
- **THEN** JSON output SHALL be `{"messages": [...]}` where each entry has `type`, `text`, and `location`
- **AND** only `error` and `warning` messages SHALL be included

#### Scenario: [API] Waiting for app initialization before collecting

- **WHEN** a developer runs `webcompy inspect console http://localhost:8080/ --wait-for "#webcompy-app"`
- **THEN** the collection duration SHALL start after `#webcompy-app` is visible
- **AND** messages from initialization SHALL be included in the output

### Requirement: The inspect query command shall retrieve DOM element properties [REQ-INSPECT-005]

- **Boundary**: `api`

`query <url> <selector>` SHALL return `{"results": [...]}` for `--property` values `text` (default), `html`, `attr:NAME`, `visible`, or `count` (`count` yields one integer total); an unknown property on a matched element SHALL print a JSON error and exit `1`.

#### Scenario: [API] Querying element text

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "h1" --property text`
- **THEN** JSON output SHALL include `{"results": ["Hello World"]}`

#### Scenario: [API] Querying element visibility

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "#webcompy-app" --property visible`
- **THEN** JSON output SHALL include `{"results": [true]}`

#### Scenario: [API] Querying multiple elements

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "li" --property text` and three `<li>` elements exist
- **THEN** JSON output SHALL include `{"results": ["Item 1", "Item 2", "Item 3"]}`

### Requirement: The inspect click command shall click an element and optionally wait for state changes [REQ-INSPECT-006]

- **Boundary**: `api`

`click <url> <selector>` SHALL wait for the target element, click it, and print `{"clicked": true, "selector": ...}`; with `--wait-for` it SHALL also report `wait_for` and `appeared` for that selector after the click.

#### Scenario: [API] Clicking a button

- **WHEN** a developer runs `webcompy inspect click http://localhost:8080/ "#increment-btn"`
- **THEN** the button SHALL be clicked
- **AND** JSON output SHALL include `{"clicked": true, "selector": "#increment-btn"}`

#### Scenario: [API] Clicking and waiting for result

- **WHEN** a developer runs `webcompy inspect click http://localhost:8080/ "#submit-btn" --wait-for ".success-message"`
- **THEN** the button SHALL be clicked
- **AND** JSON output SHALL include `{"clicked": true, "selector": "#submit-btn", "wait_for": ".success-message", "appeared": true}`

### Requirement: The inspect navigate command shall navigate to a path and wait for readiness [REQ-INSPECT-007]

- **Boundary**: `api`

`navigate <url> <path>` SHALL join the path to the base URL, navigate in headless Chromium, optionally wait for `--wait-for`, and print `{"current_url": ..., "title": ...}`.

#### Scenario: [API] Navigating to a sub-page

- **WHEN** a developer runs `webcompy inspect navigate http://localhost:8080/ "/about" --wait-for "#about-page"`
- **THEN** the browser SHALL navigate to `http://localhost:8080/about`
- **AND** wait until `#about-page` is visible
- **AND** JSON output SHALL include `{"current_url": "http://localhost:8080/about", "title": "About"}`

### Requirement: The inspect verify command shall assert expectations about a page [REQ-INSPECT-008]

- **Boundary**: `api`

`verify <url>` SHALL collect console messages from navigation, wait for `--wait-for` or `5` seconds, evaluate repeatable `--expect` assertions (`=`, `*=`, `:visible`, `:attr:name=value`, `console:no-error`, `console:no-level=LEVEL`), print `passed`/`failed`, and exit `0` only if none failed.

#### Scenario: [API] Verifying element text, visibility, substring, and attribute

- **WHEN** a developer runs `verify` with `--expect "h1=Hello World"`, `--expect "#counter:visible"`, `--expect "h1*=Hello"`, and `--expect "#home:attr:href=/home"` and all hold
- **THEN** JSON output SHALL include `passed` listing all four expectations and `failed` equal to `[]`
- **AND** the exit code SHALL be `0`

#### Scenario: [API] Verification failure

- **WHEN** a developer runs `webcompy inspect verify http://localhost:8080/ --expect "h1=Goodbye"` and the `h1` text is `"Hello World"`
- **THEN** JSON output SHALL include `{"passed": [], "failed": [{"expect": "h1=Goodbye", "actual": "Hello World"}]}`
- **AND** the exit code SHALL be `1`

#### Scenario: [API] Verifying console has no errors

- **WHEN** a developer runs `webcompy inspect verify http://localhost:8080/ --expect "console:no-error" --wait-for "#webcompy-app"`
- **THEN** console messages SHALL be collected from navigation until `#webcompy-app` is visible
- **AND** `"console:no-error"` SHALL be in `passed` exactly when no `error` message was collected

### Requirement: Each inspect browser command shall launch an independent browser session [REQ-INSPECT-009]

- **Boundary**: `contract`

Each browser-driving invocation (`screenshot`, `console`, `query`, `click`, `navigate`, `verify`) SHALL launch a fresh headless Chromium, perform only its operation, and close the browser before exiting; sessions SHALL NOT be reused across invocations.

#### Scenario: [Contract] Running two consecutive inspect commands

- **WHEN** a developer runs `webcompy inspect screenshot http://localhost:8080/ --output a.png` and then the same command with `--output b.png`
- **THEN** each command SHALL launch its own browser instance
- **AND** the two browser instances SHALL be independent

### Requirement: The inspect command shall report missing Playwright with exit code 1 [REQ-INSPECT-010]

- **Boundary**: `api`

When the `playwright` package is not installed, each browser-driving `inspect` subcommand and `pyexec` SHALL print installation instructions to stderr and exit `1` without launching a browser or harness session.

#### Scenario: [API] Running inspect without Playwright installed

- **WHEN** a developer runs `webcompy inspect screenshot http://localhost:8080/` and the `playwright` package is not installed
- **THEN** stderr SHALL contain installation instructions
- **AND** the exit code SHALL be `1`
- **AND** no browser SHALL be launched

### Requirement: The inspect serve command shall launch a WebComPy app server subprocess on an auto-detected port [REQ-INSPECT-011]

- **Boundary**: `api`

`serve` SHALL launch the app server as a background subprocess, or an `http.server` subprocess for `--source=ssg` with `--dist`, auto-detect a free port when `--port` is `0` or omitted, forward `--config`, `--dev`, and `--runtime-serving`, and print `{"port", "url", "pid", "source"}` after HTTP responds.

#### Scenario: [API] Starting a server with auto-detected port

- **WHEN** a developer runs `webcompy inspect serve --config my_app.config`
- **THEN** the server SHALL start on an OS-assigned free port
- **AND** JSON output SHALL include `{"port": N, "url": "http://localhost:N/", "pid": P, "source": "app"}`

#### Scenario: [API] Starting a server with a specific port

- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --port 8080`
- **THEN** the server SHALL start on port 8080
- **AND** JSON output SHALL include `{"port": 8080, "url": "http://localhost:8080/", "pid": P, "source": "app"}`

#### Scenario: [API] Starting a server in dev mode

- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --dev`
- **THEN** the server subprocess SHALL receive `--dev` with hot-reload enabled

#### Scenario: [API] Starting a server with runtime-serving override

- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --runtime-serving local`
- **THEN** the server subprocess SHALL receive `--runtime-serving local`

#### Scenario: [API] Starting a server using default config discovery

- **WHEN** a developer runs `webcompy inspect serve` without `--config` and `webcompy_config.py` exists at the project root
- **THEN** the CLI SHALL discover the config using the same rules as `webcompy start`

#### Scenario: [API] Starting an SSG server

- **WHEN** a developer runs `webcompy inspect serve --source=ssg --dist SITE_DIR`
- **THEN** an `http.server` subprocess SHALL serve `SITE_DIR`
- **AND** JSON output SHALL include `"source": "ssg"` for that port

### Requirement: The inspect pyexec command shall evaluate Python code in a Direct Pyodide harness session [REQ-INSPECT-012]

- **Boundary**: `contract`

Absorbing the former pyexec capability, `pyexec` SHALL evaluate CODE, `--file` contents, or `--repl` stdin in a Direct Pyodide harness session, independent of browser `inspect` commands and production servers, printing one JSON object per evaluation with `stdout`, `stderr`, `result_repr`, `console_error_delta`, `exc_type`, and `traceback`; invalid code-source combinations SHALL exit `2`.

#### Scenario: [Contract] Single-shot pyexec returns JSON

- **WHEN** a developer runs `webcompy inspect pyexec "print(2+2)"`
- **THEN** JSON output SHALL contain `"stdout": "4\n"` with `result_repr` equal to `"None"`
- **AND** for `webcompy inspect pyexec "2+2"`, `result_repr` SHALL equal `"4"`

#### Scenario: [Contract] pyexec via --file

- **WHEN** a developer runs `webcompy inspect pyexec --file ./snippet.py`
- **THEN** the contents of `snippet.py` SHALL be evaluated in the harness session and the same JSON shape SHALL be returned

#### Scenario: [Contract] pyexec captures exception

- **WHEN** a developer runs `webcompy inspect pyexec "1/0"`
- **THEN** JSON output SHALL contain `"exc_type": "ZeroDivisionError"` and a non-null `traceback` string

#### Scenario: [Contract] pyexec REPL mode loops in the same interpreter

- **WHEN** a developer starts `webcompy inspect pyexec --repl` and sends `"x=1"` then `"x+1"` on stdin
- **THEN** the second evaluation SHALL return `result_repr` equal to `"2"` in the same harness session

#### Scenario: [Contract] pyexec does not run on the production server

- **WHEN** a production `webcompy start` server is running on some port and a developer runs `webcompy inspect pyexec "2+2"`
- **THEN** `pyexec` SHALL NOT contact that server
- **AND** evaluation SHALL occur in its own harness session

## REMOVED Requirements

### Requirement: The inspect serve command shall manage PID files for server lifecycle
**Reason**: Replaced by refreshed `REQ-INSPECT-001` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-001` in ADDED Requirements above.

### Requirement: The inspect stop command shall stop a running server
**Reason**: Replaced by refreshed `REQ-INSPECT-002` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-002` in ADDED Requirements above.

### Requirement: The inspect screenshot command shall capture browser screenshots
**Reason**: Replaced by refreshed `REQ-INSPECT-003` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-003` in ADDED Requirements above.

### Requirement: The inspect console command shall collect browser console messages
**Reason**: Replaced by refreshed `REQ-INSPECT-004` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-004` in ADDED Requirements above.

### Requirement: The inspect query command shall retrieve DOM element properties
**Reason**: Replaced by refreshed `REQ-INSPECT-005` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-005` in ADDED Requirements above.

### Requirement: The inspect click command shall click an element and optionally wait for state changes
**Reason**: Replaced by refreshed `REQ-INSPECT-006` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-006` in ADDED Requirements above.

### Requirement: The inspect navigate command shall navigate to a path and wait for readiness
**Reason**: Replaced by refreshed `REQ-INSPECT-007` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-007` in ADDED Requirements above.

### Requirement: The inspect verify command shall assert expectations about a page
**Reason**: Replaced by refreshed `REQ-INSPECT-008` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-008` in ADDED Requirements above.

### Requirement: Each inspect browser command shall launch an independent browser session
**Reason**: Replaced by refreshed `REQ-INSPECT-009` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-009` in ADDED Requirements above.

### Requirement: The inspect command shall handle missing Playwright gracefully
**Reason**: Replaced by refreshed `REQ-INSPECT-010` with a Boundary declaration, scenario prefixes, a body under 400 chars, and the vague word removed from the title.
**Migration**: See `REQ-INSPECT-010` in ADDED Requirements above.

### Requirement: The inspect serve command shall launch a WebComPy app server subprocess on an auto-detected port
**Reason**: Replaced by refreshed `REQ-INSPECT-011` with a Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-INSPECT-011` in ADDED Requirements above.
