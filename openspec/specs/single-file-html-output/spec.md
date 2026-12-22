# Single-File HTML Output

## Purpose

Self-contained single-file HTML static site generation (`single_file=True` / `webcompy generate --single-file`) embeds framework CSS, runtime JS bundles, `#wc-manifest`, and Base64-encoded application/framework/worker archives directly into a standalone `index.html` backed by CDN Pyodide.

## Requirements

### Requirement: Self-contained single-file HTML bundle emission
When `single_file` is enabled, `webcompy generate` SHALL emit a single `index.html` containing inline `pre-paint.js`, inline `main.js`, inline `worker-entry.js` (when workers are used), inline `index.css` (`<style data-webcompy-index-css>...</style>`), inline `#wc-manifest`, and Base64-encoded app/framework/worker archives (`inline:...`), loading Pyodide from CDN.

#### Scenario: Generating a single-file HTML build
- **WHEN** `webcompy generate --single-file` runs on a valid CDN-backed `hash`-routed application
- **THEN** a standalone `index.html` is emitted with all runtime JS, CSS, and archive assets embedded inline

### Requirement: Inline asset decoding, file:// origin safety, and scoped Blob Workers
In `single_file=True` mode, `loadAsset("inline:...")` SHALL decode Base64 payloads directly to `ArrayBuffer` with zero relative `fetch()` calls, storage helpers SHALL report `storage_unavailable` gracefully when `window.origin === "null"` (`file://`), and workers SHALL launch from a single-bundle Blob URL without introducing Blob URLs into standard `single_file=False` Strict CSP builds.

#### Scenario: Opening a single-file build under file:// origin
- **WHEN** a generated single-file `index.html` runs with `origin === "null"`
- **THEN** archives load via `loadAsset("inline:...")` with zero relative `fetch()` calls and restricted storage gracefully falls back to `storage_unavailable`

### Requirement: Context-specific inline script and style escaping
The single-file HTML emitter SHALL escape `</` as `<\/` inside JSON `<script>` blocks, replace `</script` (case-insensitive) with `<\/script` inside executable JS `<script>` blocks, and replace `</style` (case-insensitive) with `<\/style` inside `<style>` blocks.

#### Scenario: Embedded assets contain closing tag sequences
- **WHEN** an inlined JS bundle contains `</script>` or an inlined stylesheet contains `</STYLE>`
- **THEN** the generated HTML escapes both sequences appropriately without corrupting JS/CSS semantics or closing HTML tags early

### Requirement: Warning for non-inlined static assets and relative-URL resources
When `single_file` is enabled and the project contains files under `static/` or relative-URL entries in `resources`, the CLI SHALL emit a warning explaining that those assets are not inlined into the single HTML file.

#### Scenario: Project with static assets builds in single-file mode
- **WHEN** `webcompy generate --single-file` runs on a project with files in `static/`
- **THEN** the build succeeds and prints a clear warning noting that `static/` files and relative-URL resources will not resolve in standalone single-file distribution
