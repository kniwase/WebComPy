# Proposal: Single-File HTML Output Mode

## Why

After cutting over to direct Pyodide and a minimal zero-chunk TypeScript runtime (Changes 1-3), WebComPy can emit a self-contained single-file HTML artifact (`single_file=True` / `webcompy generate --single-file`) that embeds CSS, JS runtime bundles, and application/framework/worker archives directly inside `index.html` while loading Pyodide from CDN. This enables effortless sharing, static embedding, and portable demos without multi-file hosting.

## What Changes

- **Configuration and CLI support**: Add `single_file: bool = False` to `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`), `webcompy_config.py`, and `webcompy generate --single-file`. Allow routerless apps (`self.app.router is None`) or `hash` routing (`self.app.router_mode == "hash"`).
- **Mutual-exclusion validation & non-SSG commands**: Always validate mutual exclusions on `WebComPyBuildConfig` (rejecting `single_file=True` when combined with `standalone=True`, resolved `wasm_serving == "local"`, resolved `runtime_serving == "local"`, `pwa.enabled == True`, or a configured `"history"` router per `config/_build_config.py:161-163,216-246`). When `webcompy start` or `webcompy prebuild` loads a valid config with `single_file=True`, log a warning and ignore `single_file` (running standard server/prebuild mode).
- **Safe inline HTML emission (`webcompy_server/_html.py`)**:
  - Inline `index.css` as `<style data-webcompy-index-css>...</style>` and insert `scoped_styles_html` immediately after it so `_html.py:1340-1345` never raises `AssertionError` and `@layer` cascade order is preserved.
  - Inline `pre-paint.js`, `main.js`, `#wc-manifest`, and Base64-encoded archives using `loadAsset("inline:...")` decoding with zero relative `fetch()` calls.
  - Apply context-appropriate escaping: `</` -> `<\/` inside JSON `<script type="application/json">` blocks, case-insensitive `</script` -> `<\/script` inside executable JS `<script>` blocks (avoiding regex-literal corruption such as `</regex/`), and case-insensitive `</style` -> `<\/style` inside inline `<style>` elements.
  - Emit a clear build warning when the project contains `static/` files or relative-URL `resources` that cannot be resolved under `file://` or single-file distribution.
- **Scoped runtime behavior for `single_file=True`**:
  - Under `file://` (`origin === "null"`), gracefully fall back to `storage_unavailable` when browser storage throws, while issuing zero relative `fetch()` calls.
  - Use single-bundle Blob Workers **only** when `single_file=True` (keeping standard `single_file=False` builds Strict CSP compatible with zero Blob URLs).
- **Governance & docs sync**: Update `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md`.

## Non-goals

- Do not inline the Pyodide WebAssembly binary (`pyodide.asm.wasm`) or Python stdlib into HTML (CDN Pyodide is required; `standalone=True` and local WASM serving are explicitly rejected).
- Do not support Strict CSP in `single_file=True` mode (inline `<script>` and Blob Workers are intentionally used only in this mode).
- Do not bundle arbitrary binary files under `static/` into data URIs automatically in this initial release.

## Known Issues Addressed

- Prevents `AssertionError` at `webcompy_server/_html.py:1340-1345` (`assert index_css_link_html in html_output`) when scoped CSS components are built with `single_file=True`.
- Closes the configuration validation gap where explicit `wasm_serving="local"`, `runtime_serving="local"`, `pwa.enabled=True`, or history routing would otherwise produce broken single-file HTML output.
- Prevents premature tag termination in inline `<style>` and `<script>` blocks via distinct HTML/CSS-safe escaping.

## Impact

- **Added**: Opt-in `single_file` build mode on `WebComPyBuildConfig` (`webcompy_config.py`) and `webcompy generate --single-file`.
- **Default Behavior**: Unchanged when `single_file=False` (default); standard builds retain full Strict CSP compliance.
