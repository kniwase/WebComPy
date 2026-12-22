# Tasks: Single-File HTML Output Mode

## 1. Configuration and Validation

- [x] 1.1 Add `single_file: bool = False` to `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`), `webcompy_config.py` handling, and `webcompy generate --single-file` CLI flag.
- [x] 1.2 Add mutual-exclusion validation on `WebComPyBuildConfig` rejecting `single_file=True` with `standalone=True`, resolved `wasm_serving="local"`, resolved `runtime_serving="local"`, `pwa.enabled=True`, or a configured `"history"` router (`self.app.router is not None and self.app.router_mode != "hash"`), while allowing routerless apps (`self.app.router is None`), and emit a warning while ignoring `single_file=True` in `webcompy start` / `webcompy prebuild`.

## 2. Single-File HTML Emitter, Inline Loader, and Escaping

- [x] 2.1 Implement inline embedding of `pre-paint.js`, `main.js`, `worker-entry.js`, `index.css` (`<style data-webcompy-index-css>...</style>`), `#wc-manifest`, and Base64-encoded app/FW/worker archives (`inline:...`) in `webcompy_server/_html.py`.
- [x] 2.2 Implement `loadAsset("inline:...")` Base64 decoding, `file://` (`origin === "null"`) `storage_unavailable` fallback with zero relative `fetch()`, and `single_file=True`-only Blob Worker launching in `runtime/`.
- [x] 2.3 Update `webcompy_server/_html.py:1340-1345` to insert `scoped_styles_html` immediately after `<style data-webcompy-index-css>...</style>` in `single_file=True` mode without raising `AssertionError`, preserving `@layer` order.
- [x] 2.4 Implement distinct JSON (`</` -> `<\/`), executable JS (case-insensitive `</script` -> `<\/script`), and `<style>` (case-insensitive `</style` -> `<\/style`) escaping helpers.
- [x] 2.5 Emit a CLI warning when `single_file=True` is used on a project containing `static/` files or relative-URL `resources`.

## 3. Tests, Docs, and Governance Verification

- [x] 3.1 Add unit tests for config validation (all rejected combinations including configured `"history"` router, routerless `router=None` acceptance, and `start`/`prebuild` warn-and-ignore), `loadAsset("inline:...")`, `file://` `storage_unavailable` fallback, `<script>` vs `<style>` escaping, scoped CSS `@layer` ordering under `single_file=True`, and `static/` warning emission.
- [x] 3.2 Add an E2E test verifying a single-file HTML output boots cleanly in Chromium (including scoped CSS and a Blob Worker when configured) while confirming `single_file=False` stays Strict CSP compatible.
- [ ] 3.3 Update `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md`.
- [ ] 3.4 Run `pytest`, `python3 scripts/check-doc-spec-refs.py`, and `python3 scripts/check_llms_docs.py`.
