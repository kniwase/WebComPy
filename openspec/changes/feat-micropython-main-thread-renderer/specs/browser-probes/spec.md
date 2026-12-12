# Spec Delta

## ADDED Requirements

### Requirement: MicroPython main-thread renderer probe shall verify VM traps, security gate, and hybrid Phase 1-to-2 handoff

`tests/browser/probes/test_probe_micropython_renderer.py` SHALL execute in headless Chromium without `COOP`/`COEP` headers (`crossOriginIsolated == False`) and codify the MicroPython `type="mpy"` main-thread renderer contract: `is_js_nullish` handling of truthy `js.undefined`, 50 consecutive DOM `JsError` traps via the Approach 1A JS gate with zero WASM NLR corruption, DOM Security Gatekeeper rejections (`<script>`, `on*`, `javascript:`) reported via `dom_err`, Phase 1 local UI interaction and Event Replay handoff into a Pyodide App Worker running `WorkerAppRenderContext`, 500-op JSONL patch batch application, and `wc_peer_*` P2P `MessageChannel` zero-copy `ArrayBuffer` transfer between Pyodide workers brokered by MicroPython with zero console errors.

#### Scenario: Non-COI MicroPython renderer probe passes in headless Chromium
- **WHEN** `scripts/run-browser-tests.sh --probes` runs in headless Chromium without `COOP`/`COEP` headers
- **THEN** `tests/browser/probes/test_probe_micropython_renderer.py` SHALL pass all Approach 1A gate, DOM security gatekeeper, Phase 1-to-Phase 2 hydration/replay, JSONL batch patching, and P2P worker broker assertions with zero uncaught page or console errors
