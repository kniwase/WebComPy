# Spec Delta

## ADDED Requirements

### Requirement: MicroPython renderer shall execute advanced browser port hooks, non-eval custom elements, and zero-copy File/Download bridges

`webcompy._mpy_renderer` SHALL execute all Change 6 browser port and UI lifecycle operations through the Approach 1A JavaScript `try`/`catch` boundary gate while remaining strictly within the MicroPython `v1.28+` subset:
1. Capture `cookie`, `local_storage`, `session_storage` (degrading cleanly to `{}` on `SecurityError`), `media` (`prefers-color-scheme: dark`, `prefers-reduced-motion: reduce`), `defined_custom_elements`, `scroll`, and body-level Plan Beta snapshots (marking `<script>` and `<template>` nodes `inert: true` and rejecting any mutation targeting inert nodes) in `boot_app`.
2. Apply `ck`, `st_set`, `st_rm`, `storage_listen` (`storage_ev`), `media_ev`, `scroll_mode`, `scroll_to` (3-attempt macro-task height-clamped retry superseded by newer `nav_seq`), `raf2` (double `requestAnimationFrame`), `q_style` (`getComputedStyle`), `q_rect` (`getBoundingClientRect`), and `clipboard_write` (`navigator.clipboard.writeText`).
3. Register Light DOM custom elements via `window.__wcp_js_gate.defineCustomElement` using `Reflect.construct(HTMLElement, [], new.target)` without `eval()` and coalesce same-turn disconnect/reconnect pairs in a microtask before sending `ce_ev`.
4. Forward structured-cloned JS `File` objects on `change`/`drop` events without reading file bytes into the MicroPython heap, and execute `download` messages by constructing a `Blob` from the transferred `ArrayBuffer`, clicking an `<a download>` element, and revoking the object URL after 60 seconds.

#### Scenario: Non-eval custom element registration and File/Download bridging preserve strict CSP and flat MicroPython memory
- **WHEN** `_mpy_renderer` runs on a page with `Content-Security-Policy: script-src 'self' 'wasm-unsafe-eval'` (no `'unsafe-eval'`), registers `<my-card>`, forwards a 50 MB `File` from `<input type="file">`, and triggers a transferred `ArrayBuffer` download
- **THEN** `<my-card>` SHALL upgrade without `EvalError`, the `File` handle SHALL reach the Pyodide App Worker without allocating file bytes in MicroPython, and the browser download SHALL trigger cleanly via `Blob` URL with delayed revocation
