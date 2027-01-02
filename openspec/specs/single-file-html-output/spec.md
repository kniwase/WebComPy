# Single-File HTML Output

## Purpose

Self-contained single-file HTML static site generation (`single_file=True` / `webcompy generate --single-file`) embeds framework CSS, runtime JS bundles, `#wc-manifest`, and Base64-encoded application/framework/worker archives directly into a standalone `index.html` backed by CDN Pyodide.

## Requirements

### Requirement: Single-file HTML output bundle emission [REQ-SINGLEHTML-001]

- **Boundary**: `api`

With `single_file=True`, the CLI SHALL emit only `index.html` inlining JS runtime bundles, bundled `index.css` (`<style data-webcompy-index-css>`), bundled `prose.css` (`<style data-webcompy-prose-css>` when `use_prose_style=True`), collected `<style data-webcompy-css>` after them, `#wc-manifest`, and Base64 `inline:` archives against CDN Pyodide. Missing bytes SHALL raise `WebComPyException`.

#### Scenario: [API] Generating a single-file HTML build and rejecting missing inline bytes

- **WHEN** `webcompy generate --single-file` runs on a valid CDN-backed `hash`-routed app (with `use_prose_style=True` and `False`), and separately when archive or worker bytes are missing
- **THEN** valid builds SHALL emit only `index.html` with inline JS, `<style data-webcompy-index-css>`, `<style data-webcompy-prose-css>` only when `use_prose_style=True`, `<style data-webcompy-css>` after them when rules are collected, `#wc-manifest`, and `inline:<archive>;base64,<payload>` with no `<base>`, `<link>`, or `<script src=`
- **AND** missing inline bytes SHALL raise `WebComPyException` matching `Missing inline asset bytes for '<filename>'`

### Requirement: Inline Base64 archive decoding without fetch calls [REQ-SINGLEHTML-002]

- **Boundary**: `end-user`

In `single_file=True` mode, `inline:` archive entries SHALL decode Base64 directly to `ArrayBuffer` bytes with zero `fetch()` calls.

#### Scenario: [EndUser] Decoding inline archives with zero relative fetch calls

- **WHEN** a generated single-file `index.html` boots `inline:<archive>;base64,<payload>` entries
- **THEN** every `inline:` entry SHALL decode to exact source archive bytes with zero `fetch()` requests issued

### Requirement: Context-specific inline script and style escaping [REQ-SINGLEHTML-003]

- **Boundary**: `api`

The emitter SHALL replace `</` with `<\/` and `<!--` with `\u003c!--` in JSON `<script>` payloads, and SHALL replace `</script` (case-insensitive, case preserved) with `<\/script` in executable JS and `</style` (case-insensitive, case preserved) with `<\/style` in `<style>` content.

#### Scenario: [API] Embedded assets contain closing tag sequences

- **WHEN** inlined JS contains `</script>` and `</SCRIPT>` plus `</regex/`, inlined CSS contains `</style>` and `</STYLE>`, and a JSON payload contains `</script><!--`
- **THEN** executable JS SHALL contain `<\/script>` and `<\/SCRIPT>` with `</regex/` unchanged, CSS SHALL contain `<\/style>` and `<\/STYLE>`, and JSON SHALL contain `<\/script>` and `\u003c!--`, with no unescaped closing terminator in those blocks

### Requirement: Warning for non-inlined static assets and relative-URL resources [REQ-SINGLEHTML-004]

- **Boundary**: `api`

When `single_file` is enabled and files exist under `static/` or relative-URL entries exist in `resources`, the CLI SHALL write one stderr warning that those assets are not inlined and will not resolve from standalone `index.html`; virtual `static_routes` SHALL be skipped with a second stderr warning.

#### Scenario: [API] Project with static assets builds in single-file mode

- **WHEN** `webcompy generate --single-file` runs on a project with files under `static/` or relative-URL entries in `resources`
- **THEN** the build SHALL succeed, stderr SHALL contain `single_file=True`, `static/`, and `resources`, and the dist directory SHALL contain only `index.html`
- **WHEN** no files exist under `static/` and no relative-URL `resources` entries exist
- **THEN** stderr SHALL NOT contain `does not inline files under`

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

### Requirement: Single-script single-file HTML output path resolution and CWD safety [REQ-SINGLEHTML-008]

- **Boundary**: `api`

Project-mode `single_file=True` builds SHALL keep emitting `<dist>/index.html`. Single-script `single_file=True` builds SHALL emit `./<stem>.html` relative to CWD by default (without creating `dist/`), support `--out <file.html>` (creating parent directories without deleting sibling files), support `--dist <dir>` emitting `./<dir>/index.html`, and honor PEP 723 `[tool.webcompy]` with CLI precedence.

#### Scenario: [API] Single-script single-file HTML writes only the target file

- **WHEN** `webcompy generate app.py --single-file` runs in a directory containing an unrelated file
- **THEN** `./app.html` SHALL be emitted as a self-contained single-file HTML page, `./dist` SHALL NOT exist, and the unrelated file SHALL remain unchanged

#### Scenario: [API] Single-script --out and --dist overrides produce expected HTML paths

- **WHEN** `webcompy generate app.py --single-file --out reports/out.html` runs
- **THEN** only `./reports/out.html` SHALL be written and existing files in `reports/` SHALL remain unchanged
- **WHEN** `webcompy generate app.py --single-file --dist public` runs
- **THEN** `./public/index.html` SHALL be written
