# Spec Delta

## ADDED Requirements

### Requirement: Self-contained single-file HTML bundle emission [REQ-SINGLEHTML-001]

- **Boundary**: `api`

With `single_file=True` (`webcompy generate --single-file`), the CLI SHALL emit only `index.html`, inlining `pre-paint.js`, `main.js`, `worker-entry.js`, `@import`-expanded `index.css` in `<style data-webcompy-index-css>`, `#wc-manifest`, and Base64 `inline:` app/framework/worker archives, loading Pyodide from CDN.

#### Scenario: [API] Generating a single-file HTML build

- **WHEN** `webcompy generate --single-file` runs on a valid CDN-backed `hash`-routed application
- **THEN** only `index.html` SHALL be emitted, containing inline `pre-paint.js`, inline `main.js`, manifest `workers.inline_entry_code` equal to `worker-entry.js`, `<style data-webcompy-index-css>` with no `@import url(`, `#wc-manifest`, and `inline:<archive>;base64,<payload>` entries, with Pyodide `index_url` on CDN and no `<base>`, stylesheet or preload links, or `<script src=`
- **WHEN** `single_file=True` is combined with a non-boolean value, `standalone=True`, local WASM or runtime serving, `pwa.enabled=True`, a configured `history` router, `mode='dev'`, or `prebuilt_dir`
- **THEN** `WebComPyException` SHALL name the rejected combination before HTML generation
- **WHEN** app, framework, or worker archive bytes are missing for an `inline:` entry
- **THEN** rendering SHALL raise `WebComPyException` with `Missing inline asset bytes for '<filename>'`

### Requirement: Inline asset decoding, file:// origin safety, and scoped Blob Workers [REQ-SINGLEHTML-002]

- **Boundary**: `end-user`

In `single_file=True` mode, `inline:` archives SHALL decode Base64 to `ArrayBuffer` bytes with zero relative `fetch()` calls; when `window.origin === "null"` (`file://`), storage SHALL set `storage_unavailable=True` and retain in-memory values; workers SHALL spawn from a Blob URL of inline entry code only when no default entry URL is present.

#### Scenario: [EndUser] Opening a single-file build under file:// origin

- **WHEN** a generated single-file `index.html` runs with `window.origin === "null"`
- **THEN** `inline:` archives SHALL decode to exact archive bytes with zero relative `fetch()` calls, storage reads SHALL return default values, writes SHALL update in-memory values only, and `storage_unavailable=True` SHALL be recorded
- **WHEN** a standard `single_file=False` build spawns a worker
- **THEN** spawning SHALL use `default_entry_url` and SHALL NOT create a Blob URL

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

## REMOVED Requirements

### Requirement: Self-contained single-file HTML bundle emission
**Reason**: Replaced by the refreshed `REQ-SINGLEHTML-001` with a Boundary declaration, a single `api` boundary, and verified current behavior.
**Migration**: See `REQ-SINGLEHTML-001` in ADDED Requirements above.

### Requirement: Inline asset decoding, file:// origin safety, and scoped Blob Workers
**Reason**: Replaced by the refreshed `REQ-SINGLEHTML-002` with a Boundary declaration, a single `end-user` boundary, verified current behavior, and removal of vague wording.
**Migration**: See `REQ-SINGLEHTML-002` in ADDED Requirements above.

### Requirement: Context-specific inline script and style escaping
**Reason**: Replaced by the refreshed `REQ-SINGLEHTML-003` with a Boundary declaration, a single `api` boundary, verified current behavior, and removal of vague wording.
**Migration**: See `REQ-SINGLEHTML-003` in ADDED Requirements above.

### Requirement: Warning for non-inlined static assets and relative-URL resources
**Reason**: Replaced by the refreshed `REQ-SINGLEHTML-004` with a Boundary declaration, a single `api` boundary, and verified current behavior.
**Migration**: See `REQ-SINGLEHTML-004` in ADDED Requirements above.
