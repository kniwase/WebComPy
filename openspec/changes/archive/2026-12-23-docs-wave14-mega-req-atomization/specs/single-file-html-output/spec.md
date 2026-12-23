# Delta for single-file-html-output

## REMOVED Requirements

### Requirement: Self-contained single-file HTML bundle emission [REQ-SINGLEHTML-001]
**Reason**: Mixed single-file emission format with 8 mutual-exclusion validation rules in one multi-WHEN scenario.
**Migration**: Split into `REQ-SINGLEHTML-001` (emission format & missing-bytes error) and `REQ-SINGLEHTML-005` (config validation).

### Requirement: Inline asset decoding, file:// origin safety, and scoped Blob Workers [REQ-SINGLEHTML-002]
**Reason**: Mixed three orthogonal contracts (Base64 `inline:` decoding, `file://` storage fallback, and Blob Worker spawning).
**Migration**: Split into `REQ-SINGLEHTML-002` (`inline:` decoding), `REQ-SINGLEHTML-006` (`file://` storage fallback), and `REQ-SINGLEHTML-007` (Blob Worker scoping).

## ADDED Requirements

### Requirement: Single-file HTML output bundle emission [REQ-SINGLEHTML-001]

- **Boundary**: `api`

With `single_file=True` (`webcompy generate --single-file`), the CLI SHALL emit only `index.html`, inlining `pre-paint.js`, `main.js`, `worker-entry.js` (`workers.inline_entry_code`), `@import`-expanded `index.css` in `<style data-webcompy-index-css>`, `#wc-manifest`, and Base64 `inline:` archives against CDN Pyodide. Missing archive/worker bytes SHALL raise `WebComPyException`.

#### Scenario: [API] Generating a single-file HTML build and rejecting missing inline bytes

- **WHEN** `webcompy generate --single-file` runs on a valid CDN-backed `hash`-routed app, and separately when archive or worker bytes are missing
- **THEN** valid builds SHALL emit only `index.html` with inline JS, `<style data-webcompy-index-css>`, `#wc-manifest`, and `inline:<archive>;base64,<payload>` with no `<base>`, `<link>`, or `<script src=`
- **AND** missing inline bytes SHALL raise `WebComPyException` matching `Missing inline asset bytes for '<filename>'`

### Requirement: Inline Base64 archive decoding without fetch calls [REQ-SINGLEHTML-002]

- **Boundary**: `end-user`

In `single_file=True` mode, `inline:` archive entries SHALL decode Base64 directly to `ArrayBuffer` bytes with zero `fetch()` calls.

#### Scenario: [EndUser] Decoding inline archives with zero relative fetch calls

- **WHEN** a generated single-file `index.html` boots `inline:<archive>;base64,<payload>` entries
- **THEN** every `inline:` entry SHALL decode to exact source archive bytes with zero `fetch()` requests issued

### Requirement: Mutual-exclusion and runtime option validation for single-file builds [REQ-SINGLEHTML-005]

- **Boundary**: `api`

`single_file=True` SHALL reject non-boolean values, `standalone=True`, local `wasm_serving` or `runtime_serving`, `pwa.enabled=True`, a configured `history` router, `mode="dev"`, and `prebuilt_dir` with `WebComPyException` naming the rejected option (while routerless apps default to accepting `single_file=True`).

#### Scenario: [API] Invalid single_file combinations raise WebComPyException

- **WHEN** `single_file` is non-bool or `single_file=True` combines with `standalone=True`, local serving, `pwa.enabled=True`, `history` router, `mode="dev"`, or `prebuilt_dir`
- **THEN** `WebComPyException` SHALL be raised naming the incompatible option

### Requirement: file:// origin StoragePort fallback [REQ-SINGLEHTML-006]

- **Boundary**: `end-user`

When `window.origin === "null"` (e.g., `file://` origin), `BrowserStoragePort` SHALL set `storage_unavailable=True`, return default values on reads, retain writes in memory only, and avoid raising security errors.

#### Scenario: [EndUser] Opening a single-file build under file:// origin

- **WHEN** storage reads and writes execute under `window.origin === "null"` (`storage_unavailable=True`)
- **THEN** `storage_unavailable` SHALL be `True`, reads SHALL return fallback defaults, and writes SHALL stay in memory only without modifying native storage

### Requirement: Scoped Blob Workers for single-file builds [REQ-SINGLEHTML-007]

- **Boundary**: `contract`

When `default_entry_url` is absent and `workers.inline_entry_code` is present (single-file mode), `WorkerHost` SHALL spawn workers from a Blob URL of `inline_entry_code` (revoking on terminate); standard `single_file=False` builds SHALL spawn from `default_entry_url` with zero Blob URLs.

#### Scenario: [Contract] Worker spawning selects Blob URL only in single-file mode

- **WHEN** a worker spawns with `inline_entry_code` and no `default_entry_url` vs. a standard `default_entry_url` manifest
- **THEN** single-file mode SHALL spawn via Blob URL and standard mode SHALL spawn via `default_entry_url` with zero Blob allocations
