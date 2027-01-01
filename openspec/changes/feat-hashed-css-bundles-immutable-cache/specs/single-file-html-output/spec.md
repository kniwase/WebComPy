## MODIFIED Requirements

### Requirement: Single-file HTML output bundle emission [REQ-SINGLEHTML-001]

- **Boundary**: `api`

With `single_file=True`, the CLI SHALL emit only `index.html` inlining JS runtime bundles, bundled `index.css` (`<style data-webcompy-index-css>`), bundled `prose.css` (`<style data-webcompy-prose-css>` when `use_prose_style=True`), collected `<style data-webcompy-css>` after them, `#wc-manifest`, and Base64 `inline:` archives against CDN Pyodide. Missing bytes SHALL raise `WebComPyException`.

#### Scenario: [API] Generating a single-file HTML build and rejecting missing inline bytes

- **WHEN** `webcompy generate --single-file` runs on a valid CDN-backed `hash`-routed app (with `use_prose_style=True` and `False`), and separately when archive or worker bytes are missing
- **THEN** valid builds SHALL emit only `index.html` with inline JS, `<style data-webcompy-index-css>`, `<style data-webcompy-prose-css>` only when `use_prose_style=True`, `<style data-webcompy-css>` after them when rules are collected, `#wc-manifest`, and `inline:<archive>;base64,<payload>` with no `<base>`, `<link>`, or `<script src=`
- **AND** missing inline bytes SHALL raise `WebComPyException` matching `Missing inline asset bytes for '<filename>'`
