# Spec Delta

## ADDED Requirements

### Requirement: MicroPython renderer shall execute advanced browser port hooks, non-eval custom elements, and zero-copy File/Download bridges

`webcompy._mpy_renderer` SHALL execute all advanced browser port and UI lifecycle operations through the Approach 1A JavaScript `try`/`catch` boundary gate while remaining strictly within the MicroPython `v1.28+` subset:
1. Capture `cookie`, `local_storage`, `session_storage` (degrading cleanly to `{}` on `SecurityError`), `media` (`prefers-color-scheme: dark`, `prefers-reduced-motion: reduce`), `defined_custom_elements`, `scroll`, `location` (including `origin`, `href`, `pathname`, `search`, and `hash` for worker `blob:` base resolution), and body-level Plan Beta snapshots (marking `<script>` and `<template>` nodes `inert: true` and rejecting any mutation, call, or listener targeting inert nodes) in `boot_app`.
2. Apply `ck`, `st_set`, `st_rm`, `storage_listen` (`storage_ev`), `media_ev`, `scroll_mode`, `scroll_to` (3-attempt macro-task height-clamped retry superseded by newer `nav_seq`), `raf2` (double `requestAnimationFrame`), `q_style` (`getComputedStyle`), `q_rect` (`getBoundingClientRect`), `clipboard_write` (`navigator.clipboard.writeText`), and optional `svg`/`math` element namespaces on `cr` via `document.createElementNS` while still enforcing `BLOCKED_TAGS`.
3. Treat JavaScript `null`/`undefined` and MicroPython `JsNull`/`jsnull` sentinels uniformly as nullish (`window.__wcp_js_gate.isNullish` / `is_js_nullish`), surface `worker_error` messages to `console.error`, register Light DOM custom elements via `window.__wcp_js_gate.defineCustomElement` using `Reflect.construct(HTMLElement, [], new.target)` without `eval()` or `new Function()`, and coalesce same-turn disconnect/reconnect pairs in a microtask before sending `ce_ev`.
4. Forward structured-cloned JS `File` objects on `change`/`drop` events without reading file bytes into the MicroPython heap, and execute `download` messages by constructing a `Blob` from the transferred `ArrayBuffer`, clicking an `<a download>` element, and revoking the object URL after 60 seconds.

#### Scenario: Non-eval custom element factory and File/Download bridging keep WebComPy gate CSP-clean and MicroPython memory flat
- **WHEN** `_mpy_renderer` registers `<my-card>` through `window.__wcp_js_gate.defineCustomElement` without `eval()`/`new Function()` in WebComPy's gate script, forwards a 50 MB `File` from `<input type="file">`, and triggers a transferred `ArrayBuffer` download
- **THEN** `<my-card>` SHALL upgrade without `eval()`/`new Function()`, the `File` handle SHALL reach the App Worker without allocating file bytes in MicroPython, and the browser download SHALL trigger cleanly via `Blob` URL with delayed revocation
