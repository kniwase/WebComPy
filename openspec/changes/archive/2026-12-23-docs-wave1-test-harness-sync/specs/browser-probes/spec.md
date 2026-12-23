# Spec Delta

## ADDED Requirements

### Requirement: Probe battery shall reside under the browser probes directory and execute via the browser tier harness [REQ-BPROBES-001]

- **Boundary**: `contract`

Probe tests SHALL live in the browser probes directory and SHALL execute as ordinary browser-tier tests through the harness with per-test isolation and console-error capture. Each probe SHALL codify a single browser-runtime contract under an idiomatic test name. Probe results SHALL group under a probes suite and any probe failure SHALL be a hard failure.

#### Scenario: [Contract] Probe failure is authoritative

- **WHEN** a probe test fails in the browser tier
- **THEN** the session SHALL fail non-zero and the probes suite SHALL list the probe as failed

#### Scenario: [Contract] Probe authoring is a normal browser test

- **WHEN** an author adds a probe module using ordinary browser-tier fixtures
- **THEN** the test SHALL be collected as a browser-tier item without a custom probe DSL

### Requirement: Initial probe set shall cover the core environment contracts [REQ-BPROBES-002]

- **Boundary**: `contract`

The initial probe set SHALL cover nine contract areas: sleep-zero loop ordering, proxy lifecycle, JS interop conversions, lazy browser proxy resolution, UTF-16 DOM text splitting, non-COI worker startup and messaging, buffer transfer ownership, worker termination with environment parity, and direct peer-to-peer worker channel transfer. Each probe SHALL document its contract in its module docstring.

#### Scenario: [Contract] Initial probes cover nine areas

- **WHEN** the browser probes directory is listed
- **THEN** at least one probe file for each of the nine contract areas SHALL exist

#### Scenario: [Contract] Worker messaging probe verifies the worker contract without cross-origin isolation

- **WHEN** the probes entry point runs without cross-origin isolation headers
- **THEN** the worker messaging probe SHALL verify worker boot, control-channel access, bidirectional buffer transfer with sender detachment, worker environment flags, logging, clean termination, and zero console errors

#### Scenario: [Contract] Peer channel probe verifies direct transfer

- **WHEN** the probes entry point runs without cross-origin isolation headers
- **THEN** the peer-channel probe SHALL verify two workers exchanging buffers directly after main-thread brokering with no relay frames and clean termination

### Requirement: Version-bump sweep shall execute probes (and optionally dual-run) at two Pyodide versions and emit a delta [REQ-BPROBES-003]

- **Boundary**: `contract`

A manually triggered sweep SHALL execute the probe suite, and the dual-run tier when enabled, twice with pinned and candidate Pyodide assets supplied by environment variable obtained through the runtime downloader. Both runs SHALL use the same harness code. The sweep SHALL write a versioned delta artifact and SHALL fail when any probe regresses from pinned pass to candidate fail. Candidate assets SHALL never be promoted automatically.

#### Scenario: [Contract] Sweep detects a candidate regression

- **WHEN** the sweep runs with a candidate version and a probe passes pinned but fails candidate
- **THEN** the delta artifact SHALL list that probe as a regression and the job SHALL exit non-zero

#### Scenario: [Contract] Sweep without candidate is a no-op

- **WHEN** no candidate version is supplied
- **THEN** the sweep SHALL skip without overwriting any existing sweep artifact

### Requirement: Probe and sweep entry points [REQ-BPROBES-004]

- **Boundary**: `contract`

The probes entry point SHALL run only the probes directory through the browser tier. The sweep SHALL trigger manually with a candidate version input or environment variable. New probe files SHALL be discovered automatically without manual registration.

#### Scenario: [Contract] Probes-only run collects only probes

- **WHEN** the probes-only entry point is invoked
- **THEN** only files under the probes directory SHALL be collected and executed

#### Scenario: [Contract] New probes are auto-discovered

- **WHEN** a new probe file is added to the probes directory
- **THEN** the next probe run SHALL include it without harness code changes

### Requirement: Probe battery shall verify Blob object URLs and file slice chunked reading [REQ-BPROBES-005]

- **Boundary**: `contract`

The probes directory SHALL include a probe verifying in a real browser that the blob URL port creates fetchable blob URLs from binary bytes including empty bytes, that revocation invalidates subsequent fetches, and that local-file chunk reading over sliced files preserves bytes exactly.

#### Scenario: [Contract] Blob lifecycle and sliced reading pass in-browser

- **WHEN** the probe suite runs in a real browser
- **THEN** blob URL creation, fetch, and revocation plus chunked slice reading SHALL pass with zero console errors

### Requirement: Probe battery shall verify the browser IndexedDB port across main thread and worker [REQ-BPROBES-006]

- **Boundary**: `contract`

The probes directory SHALL include a probe verifying in a real browser runtime that the IndexedDB port writes binary bytes on the main thread and reads and updates the exact bytes inside a spawned worker resolving the port from the worker dependency scope without cross-origin isolation headers.

#### Scenario: [Contract] Cross-thread IndexedDB persistence passes in Chromium

- **WHEN** the probe suite runs in a real browser
- **THEN** bytes written on the main thread SHALL be readable byte-for-byte inside a worker procedure with zero console errors

## REMOVED Requirements

### Requirement: Probe battery shall reside under tests/browser/probes/ and execute via the browser tier harness
**Reason**: Title generalized with requirement ID and boundary; paths removed from the contract body.
**Migration**: See the ADDED requirement `Probe battery shall reside under the browser probes directory and execute via the browser tier harness` (`REQ-BPROBES-001`).

### Requirement: Initial probe set shall cover the core environment contracts
**Reason**: Refreshed in place with requirement ID and boundary; seven-area prose reconciled to nine covered areas across this requirement and the blob URL and IndexedDB probe requirements.
**Migration**: See the ADDED requirement with the same title (`REQ-BPROBES-002`).

### Requirement: Version-bump sweep shall execute probes (and optionally dual-run) at two PyScript versions and emit a delta
**Reason**: Legacy runtime wording replaced with Pyodide versions; requirement ID and boundary added.
**Migration**: See the ADDED requirement `Version-bump sweep shall execute probes (and optionally dual-run) at two Pyodide versions and emit a delta` (`REQ-BPROBES-003`).

### Requirement: Probe and sweep entry points
**Reason**: Refreshed in place with requirement ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-BPROBES-004`).

### Requirement: Probe battery shall verify PyScript Blob Object URLs and File.slice chunked reading
**Reason**: Legacy runtime wording removed from the title; requirement ID and boundary added.
**Migration**: See the ADDED requirement `Probe battery shall verify Blob object URLs and file slice chunked reading` (`REQ-BPROBES-005`).

### Requirement: Probe battery shall verify BrowserIndexedDBPort across main thread and PyWorker
**Reason**: Title normalized to the public port name; requirement ID and boundary added.
**Migration**: See the ADDED requirement `Probe battery shall verify the browser IndexedDB port across main thread and worker` (`REQ-BPROBES-006`).
