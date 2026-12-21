# Delta Specification: loading-screen

## REMOVED Requirements

### Requirement: Staged progress driven by runtime events
**Reason**: PyScript lifecycle events (`py:progress`, `py:ready`) are retired in Change 3.
**Migration**: Drive the five loading stages directly from the TypeScript `LoadingController` inside `main.ts`.

### Requirement: Stall watchdog
**Reason**: Superseded to replace `py:ready` event resets with direct-Pyodide `LoadingController` progress/readiness updates.
**Migration**: Reset the stall watchdog on each direct-Pyodide loader stage transition and readiness signal.

## ADDED Requirements

### Requirement: Staged progress driven by direct-Pyodide loader stages
`LoadingController` in `main.ts` SHALL drive the five stage keys (`runtime_prepare`, `runtime_download`, `packages`, `runtime_ready`, `app_start`) directly without PyScript events, honoring localized `messages`, rejecting unknown message keys, surfacing optional `micropip` sub-status lines, and allowing disabling via `stages: false`.

#### Scenario: Stage label follows runtime download
- **WHEN** `main.ts` enters Pyodide download
- **THEN** the status label SHALL display the default or configured label mapped to `runtime_download`

#### Scenario: Localized stage labels
- **WHEN** the loading configuration provides `messages` with custom labels
- **THEN** the status label SHALL display the configured label for each stage instead of the default

#### Scenario: Unknown message key rejected
- **WHEN** the loading configuration provides a `messages` entry whose key is not a known stage key
- **THEN** a configuration error SHALL be raised

#### Scenario: Stages disabled
- **WHEN** the loading configuration sets `stages` to `False`
- **THEN** no status label SHALL be rendered and no stage transitions SHALL occur

### Requirement: Stall watchdog driven by direct-Pyodide boot activity
The loading screen SHALL show a stall message with reload affordance after `timeout_seconds` (default 30; `0` disables) without boot progress, resetting the timer on every direct-Pyodide loader stage update and readiness transition regardless of `stages`, and stopping once `data-wc-complete` fires.

#### Scenario: Stall message after prolonged silence
- **WHEN** no boot progress has been observed for the configured timeout during boot
- **THEN** a message indicating prolonged loading SHALL be displayed along with a way to reload the page

#### Scenario: Watchdog reset by progress
- **WHEN** loader progress updates keep arriving
- **THEN** the stall message SHALL NOT appear

#### Scenario: Watchdog reset by runtime-ready signal
- **WHEN** the direct-Pyodide runtime-ready signal is observed after the last progress update with `stages` disabled
- **THEN** the stall timer SHALL be reset, and the stall message SHALL NOT appear unless no further boot activity occurs for a further `timeout_seconds`, and never after `data-wc-complete`
