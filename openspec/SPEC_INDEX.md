# WebComPy Specification Index

`openspec/specs/` is the single source of truth for WebComPy requirements and API naming. Always start with `openspec/specs/overview/spec.md` and `openspec/specs/architecture/spec.md`, then consult the tables below for subsystem specs and invariants.

## Framework Invariants

These are rules that apply across the entire codebase. Violations are 🔴 Must Fix.
The authoritative requirements live in the owning specs — see the File → Spec Mapping
table below and the `.agents/skills/webcompy-review/SKILL.md` invariant headings for
the per-area reference.

- **Dual Environment** — `architecture/spec.md`
- **No New Globals** — `architecture/spec.md`, `di-scope/spec.md`
- **RenderContext Isolation** — `render-context/spec.md`
- **Reactive Contracts** — `reactive/spec.md`, `effect/spec.md`
- **Element Signal Ownership** — `elements/spec.md`, `reactive/spec.md`
- **Event Handler Leaks** — `elements/spec.md`
- **Error Handling** — `error-handling/spec.md`
- **Lifecycle Ordering** — `components/spec.md`, `async-rendering/spec.md`
- **Async Rendering Pipeline** — `async-rendering/spec.md`
- **DI Scope Rules** — `di-scope/spec.md`, `di-injection/spec.md`
- **Hydration** — `hydration-data-transfer/spec.md`, `elements/spec.md`, `async-rendering/spec.md`
- **Hydration Adopt & Render** — `elements/spec.md`, `async-rendering/spec.md`
- **Hydration Mismatch Diagnostics** — `elements/spec.md`, `async-rendering/spec.md`
- **Hybrid Static-Subtree Lazy Materialization & Patch Guard** — `elements/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md`, `virtual-dom/spec.md`, `code-block/spec.md`
- **Scheduler Render-Task Scoping** — `async-scheduler/spec.md`
- **Metadata Type-Tag Decoding** — `typed-response/spec.md`, `typed-api-client/spec.md`
- **JSON-RPC Allowlist Decoding** — `json-rpc/spec.md`
- **RPC Contract Binding** — `rpc-contracts/spec.md`, `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`
- **RPC WebSocket Rejoin & Cursor Integrity** — `rpc-websocket/spec.md`, `json-rpc/spec.md`
- **RouterView Depth and Level Reuse** — `router/spec.md`
- **Router Dual API, Lazy Compilation & SubRouter** — `router/spec.md`, `router-hooks/spec.md`, `router-testing/spec.md`
- **Teleport Live DOM Anchoring, SSR Block Emission, Proxy-Safe Matching & Host Preservation** — `teleport/spec.md`
- **Custom Element Components** — `custom-element-components/spec.md`, `components/spec.md`
- **UI Primitives Two-Layer Contract** — `ui-primitives/spec.md`
- **Overlay Instance Identity & Toggle Ownership** — `ui-overlay/spec.md`
- **Form Control Binding & FormField Context Confinement** — `ui-form-controls/spec.md`
- **File Control Binding, User Activation & Dropzone Drag-Depth Contract** — `ui-file-controls/spec.md`, `ui-form-controls/spec.md`, `ui-primitives/spec.md`
- **Disclosure State & Panel Persistence** — `ui-disclosure/spec.md`, `ui-primitives/spec.md`
- **Transition Sequence Contract** — `transition/spec.md`
- **Composable Usage** — `composables/spec.md`
- **Realtime Connection Lifecycle** — `sse-composable/spec.md`, `websocket-composable/spec.md`, `sse-parser/spec.md`
- **FetchPort Streaming Contract** — `port-abstraction/spec.md`
- **Fetch/RPC Middleware Ordering and Delegation** — `fetch-middleware/spec.md`, `rpc-middleware/spec.md`
- **Realtime Type Allowlist Decoding** — `typed-realtime/spec.md`
- **Scoped CSS** — `scoped-css-incremental/spec.md`, `reactive-scoped-style/spec.md`
- **Head VDOM** — `head-vdom/spec.md`, `app-styles/spec.md`, `plugin-script/spec.md`
- **Loading Screen DOM Contract** — `loading-screen/spec.md`
- **Node Cache Strict is-None Check** — `async-rendering/spec.md`
- **Browser Test Tier Importability** — `browser-test-harness/spec.md`
- **Dual-Run Eligibility Classification** — `browser-dualrun/spec.md`
- **Probe Authority, Non-COI Worker Messaging & Hard Gate** — `browser-probes/spec.md`
- **PyExec Harness Confinement** — `inspect-pyexec/spec.md`
- **No Overview Gap List** — `overview/spec.md`
- **Docstring Coverage & OpenSpec Reference Ban** — `api-docstrings/spec.md`
- **PWA Worker Generation, Precache & Scope** — `pwa/spec.md`
- **I18n Cookie-Only Locale Parity** — `i18n/spec.md`
- **Theme & Design Token Contrast Parity** — `theme-system/spec.md`, `design-tokens/spec.md`, `demo-iframe-isolation/spec.md`, `app-styles/spec.md`
- **LLM Documentation Freshness** — `docs-llms-txt/spec.md`
- **Docs Cross-Links, Demo Isolation & Content-Based E2E Selectors** — `docs-site-documents/spec.md`, `demo-iframe-isolation/spec.md`, `docs-e2e/spec.md`
- **Emscripten, Main-Thread PyScript, and Worker Runtime Separation** — `browser-api/spec.md`, `render-context/spec.md`, `prebuild/spec.md`, `async-rendering/spec.md`
- **Web Workers Transport, Transferable Framing & Pooled Executor** — `web-workers/spec.md`, `transfer-codec/spec.md`, `di-scope/spec.md`, `di-injection/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `rpc-contracts/spec.md`, `testing-module/spec.md`, `cli/spec.md`, `prebuild/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `pwa/spec.md`
- **Prebuild O(1) Cold-Start & Asset Offload** — `prebuild/spec.md`, `config-separation/spec.md`
- **Lazy Top-Level Imports & On-Demand Browser Proxy/Ports** — `architecture/spec.md`, `browser-api/spec.md`, `port-provisioning/spec.md`
- **Zero-Micropip Archive, Worker Isolation & Preload Contracts** — `wheel-builder/spec.md`, `cli/spec.md`, `pyscript-bundle/spec.md`, `prebuild/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `demo-iframe-isolation/spec.md`
- **Per-Worker Dependency Isolation & Precache Gating** — `cli/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `prebuild/spec.md`, `pwa/spec.md`, `config-separation/spec.md`, `web-workers/spec.md`
- **External Worker Package Isolation & Static AST Validation** — `config-separation/spec.md`, `dependency-resolver/spec.md`, `lockfile/spec.md`, `cli/spec.md`, `web-workers/spec.md`
- **Remote DOM Protocol, Hybrid Worker Ports & Worker App Isolation** — `remote-dom-protocol/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `render-context-abc/spec.md`, `custom-element-components/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `teleport/spec.md`, `composables/spec.md`, `app-styles/spec.md`, `theme-system/spec.md`, `resource-port/spec.md`, `web-workers/spec.md`
- **MicroPython Main-Thread Subset, Approach 1A Gate & DOM Security Gatekeeper** — `micropython-renderer/spec.md`, `remote-dom-protocol/spec.md`, `custom-element-components/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `teleport/spec.md`, `error-handling/spec.md`, `loading-screen/spec.md`, `browser-probes/spec.md`
- **Hybrid Runtime Packaging, Preload & `wc-manifest` Isolation** — `app-config/spec.md`, `config-separation/spec.md`, `project-config/spec.md`, `cli/spec.md`, `pyscript-bundle/spec.md`, `wheel-builder/spec.md`, `prebuild/spec.md`, `ssg-via-ssr/spec.md`, `browser-test-harness/spec.md`, `browser-dualrun/spec.md`, `e2e-testing/spec.md`
- **Server RPC DI/Plugin Confinement & Self-Site SSR Forwarding** — `json-rpc/spec.md`, `rpc-middleware/spec.md`, `plugin-system/spec.md`, `di-injection/spec.md`, `server-fetch-asgi/spec.md`, `config-separation/spec.md`
- **Subscription Partition Fail-Closed Isolation** — `rpc-contracts/spec.md`, `rpc-websocket/spec.md`, `json-rpc/spec.md`, `rpc-middleware/spec.md`
- **CLI Secret File Fail-Closed Guard** — `cli/spec.md`, `wheel-builder/spec.md`, `config-separation/spec.md`
- **Release Intent Gate** — `release-process/spec.md`
- **File I/O & Blob URL Lifecycle** — `file-io/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `remote-dom-protocol/spec.md`
- **IndexedDB Binary Storage & Coalesced Persistence** — `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`
- **WCPB Content Negotiation, SSR Bake Exclusion, & Binary Stream Backpressure** — `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-websocket/spec.md`, `rpc-middleware/spec.md`, `hydration-data-transfer/spec.md`, `port-abstraction/spec.md`, `fetch-middleware/spec.md`, `web-workers/spec.md`
- **Data Contracts, Root `shared=True` Worker Pinning, Read-Only SQLite Guard, & Leaf-Worker DAG** — `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md`, `web-workers/spec.md`, `indexed-db-storage/spec.md`, `package-topology/spec.md`
- **Data Server Pure Glue, 3-Tier Config, `SecretValue`/Error Sanitization, Fail-Closed User Cache, PEP 249 Off-Loop Passthrough, & Browser-Bundle Exclusion** — `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `dependency-resolver/spec.md`, `package-topology/spec.md`, `meta-package-extras/spec.md`, `release-process/spec.md`

## File → Spec Mapping

When modifying code, read the relevant specs from `openspec/specs/`:

| Changed files | Specs to read |
|---|---|
| `webcompy/__init__.py` | `architecture/spec.md` |
| `webcompy/signal/` | `reactive/spec.md`, `effect/spec.md`, `signal-value-transfer/spec.md`, `error-handling/spec.md` |
| `webcompy/signal/_readonly.py` | `readonly-signal/spec.md`, `reactive/spec.md` |
| `webcompy/events/` | `readonly-signal/spec.md` |
| `webcompy/files/` | `file-io/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `readonly-signal/spec.md` |
| `webcompy/storage/` | `composables/spec.md`, `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md` |
| `webcompy/ui/_styles/` | `css-architecture/spec.md`, `design-tokens/spec.md`, `markdown-document/spec.md`, `ui-overlay/spec.md`, `code-block/spec.md` |
| `webcompy/ui/theme/` | `theme-system/spec.md`, `design-tokens/spec.md`, `app-styles/spec.md` |
| `webcompy/ui/headless/`, `webcompy/ui/components/` | `ui-primitives/spec.md` |
| `webcompy/ui/headless/_overlay_utils.py`, `webcompy/ui/headless/_modal.py`, `_drawer.py`, `_dropdown.py`, `_toast.py`, `webcompy/ui/components/_modal.py`, `_drawer.py`, `_dropdown.py`, `_toast.py`, `webcompy/ui/composables/_toast.py` | `ui-overlay/spec.md`, `ui-primitives/spec.md` |
| `webcompy/ui/headless/_input.py`, `_textarea.py`, `_select.py`, `_checkbox.py`, `_switch.py`, `_radio.py`, `_form_field.py`, `_form_field_context.py`, `_form_utils.py`, `webcompy/ui/components/_input.py`, `_textarea.py`, `_select.py`, `_checkbox.py`, `_switch.py`, `_radio.py`, `_form_field.py` | `ui-form-controls/spec.md`, `ui-primitives/spec.md`, `forms/spec.md`, `elements/spec.md` |
| `webcompy/ui/headless/_file_utils.py`, `_file_input.py`, `_file_dropzone.py`, `webcompy/ui/components/_file_input.py`, `_file_dropzone.py` | `ui-file-controls/spec.md`, `ui-form-controls/spec.md`, `ui-primitives/spec.md`, `file-io/spec.md`, `forms/spec.md` |
| `webcompy/ui/headless/_dom_id.py`, `_tabs.py`, `_collapse.py`, `_accordion.py`, `_alert.py`, `_progress.py`, `_badge.py`, `_skeleton.py`, `_card.py`, `webcompy/ui/components/_tabs.py`, `_collapse.py`, `_accordion.py`, `_alert.py`, `_progress.py`, `_badge.py`, `_skeleton.py`, `_card.py`, `webcompy/ui/_styles/primitives.css` | `ui-disclosure/spec.md`, `ui-primitives/spec.md`, `transition/spec.md` |
| `webcompy/ui/code_block/` | `code-block/spec.md`, `syntax-highlight-lexers/spec.md` |
| `webcompy/template/_css_parser.py`, `webcompy/template/_css_template.py` | `template-engine/spec.md` |
| `webcompy/template/`, `webcompy/template/_expression.py` | `template-engine/spec.md`, `markdown-document/spec.md` |
| `webcompy/template/_markdown_default.py` | `template-engine/spec.md`, `markdown-conformance/spec.md` |
| `webcompy/template/_markdown_for.py` | `template-engine/spec.md` |
| `tests/conformance/` | `markdown-conformance/spec.md`, `template-engine/spec.md`, `test-execution-paths/spec.md` |
| `webcompy/components/` | `components/spec.md`, `composables/spec.md`, `async-rendering/spec.md`, `reactive-scoped-style/spec.md`, `async-component-setup/spec.md`, `signal-value-transfer/spec.md`, `typed-api-client/spec.md`, `error-handling/spec.md`, `custom-element-components/spec.md` |
| `webcompy/components/_css_utils.py` | `components/spec.md`, `reactive-scoped-style/spec.md`, `custom-element-components/spec.md` |
| `webcompy/app/` | `app/spec.md`, `app-lifecycle/spec.md`, `app-config/spec.md`, `render-context/spec.md`, `render-context-abc/spec.md`, `port-provisioning/spec.md`, `remote-dom-protocol/spec.md`, `scoped-css-incremental/spec.md`, `async-rendering/spec.md`, `app-styles/spec.md`, `head-vdom/spec.md`, `plugin-script/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `loading-screen/spec.md`, `theme-system/spec.md` |
| `webcompy/app/_worker_context.py` | `render-context-abc/spec.md`, `remote-dom-protocol/spec.md`, `port-provisioning/spec.md`, `architecture/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `custom-element-components/spec.md`, `teleport/spec.md`, `resource-port/spec.md` |
| `webcompy/elements/` | `elements/spec.md`, `list-reconciliation/spec.md`, `nested-dynamic-element/spec.md`, `dict-repeat-overload/spec.md`, `head-vdom/spec.md`, `element-preserve-children/spec.md`, `async-rendering/spec.md`, `client-only/spec.md`, `suspense/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `app-styles/spec.md`, `plugin-script/spec.md`, `port-abstraction/spec.md` |
| `webcompy/elements/types/_refference.py` | `elements/spec.md`, `port-abstraction/spec.md`, `remote-dom-protocol/spec.md` |
| `webcompy/elements/types/_static.py` | `elements/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md` |
| `webcompy/elements/_bind.py` | `elements/spec.md` |
| `webcompy/elements/types/_error_boundary.py` | `error-handling/spec.md` |
| `webcompy/elements/types/_suspense.py` | `suspense/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md` |
| `webcompy/elements/types/_dynamic.py` | `async-scheduler/spec.md`, `async-rendering/spec.md`, `browser-api/spec.md`, `elements/spec.md` |
| `webcompy/elements/types/_fragment.py` | `elements/spec.md` |
| `webcompy/elements/types/_switch.py` | `elements/spec.md`, `async-rendering/spec.md` |
| `webcompy/elements/types/_teleport.py` | `teleport/spec.md`, `elements/spec.md`, `async-rendering/spec.md` |
| `webcompy/elements/types/_transition.py`, `webcompy/ports/_transition.py`, `webcompy/ports/_browser/_transition.py`, `webcompy/ports/_media_query.py`, `webcompy_server/ports/_transition.py` | `transition/spec.md`, `port-abstraction/spec.md` |
| `webcompy/forms/` | `forms/spec.md` |
| `webcompy/i18n/` | `i18n/spec.md`, `di-scope/spec.md`, `port-abstraction/spec.md`, `reactive/spec.md`, `template-engine/spec.md` |
| `webcompy/hydration/` | `hydration-data-transfer/spec.md`, `transfer-codec/spec.md`, `signal-value-transfer/spec.md`, `payload-compression/spec.md`, `typed-api-client/spec.md`, `typed-response/spec.md`, `async-rendering/spec.md` |
| `webcompy/router/` | `router/spec.md`, `router-hooks/spec.md`, `router-testing/spec.md`, `error-handling/spec.md`, `prebuild/spec.md` |
| `webcompy/router/_sub_router.py` | `router/spec.md`, `router-testing/spec.md`, `custom-element-components/spec.md`, `components/spec.md` |
| `webcompy/router/_scroll.py` | `scroll-restoration/spec.md` |
| `webcompy/rpc/` | `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `rpc-contracts/spec.md`, `rpc-middleware/spec.md` |
| `webcompy/rpc/_binary_codec.py` | `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-websocket/spec.md`, `web-workers/spec.md` |
| `webcompy/rpc/_context.py` | `json-rpc/spec.md`, `di-injection/spec.md` |
| `webcompy/rpc/_contracts.py` | `rpc-contracts/spec.md`, `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `web-workers/spec.md` |
| `webcompy/rpc/_envelope.py` | `json-rpc/spec.md`, `rpc-contracts/spec.md`, `rpc-websocket/spec.md` |
| `webcompy/rpc/_dispatch.py` | `json-rpc/spec.md`, `rpc-streaming/spec.md` |
| `webcompy/rpc/_ws_client.py` | `rpc-websocket/spec.md`, `websocket-composable/spec.md`, `typed-realtime/spec.md`, `typed-api-client/spec.md`, `typed-response/spec.md`, `json-rpc/spec.md`, `rpc-streaming/spec.md` |
| `webcompy/rpc/_client.py` | `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md` |
| `webcompy/rpc/_stream.py` | `rpc-streaming/spec.md` |
| `webcompy/worker/` | `web-workers/spec.md`, `di-scope/spec.md`, `di-injection/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `rpc-contracts/spec.md`, `browser-api/spec.md`, `async-scheduler/spec.md`, `transfer-codec/spec.md` |
| `webcompy/ports/_browser/` | `browser-api/spec.md`, `custom-element-components/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy/ports/_remote/` | `remote-dom-protocol/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `custom-element-components/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `teleport/spec.md`, `composables/spec.md`, `app-styles/spec.md`, `theme-system/spec.md`, `web-workers/spec.md`, `cli/spec.md` |
| `webcompy/_mpy_renderer/` | `micropython-renderer/spec.md`, `remote-dom-protocol/spec.md`, `custom-element-components/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `teleport/spec.md`, `loading-screen/spec.md`, `error-handling/spec.md` |
| `webcompy/ports/_event_source.py`, `webcompy/ports/_browser/_event_source.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `sse-composable/spec.md` |
| `webcompy/ports/_websocket.py`, `webcompy/ports/_browser/_websocket.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `websocket-composable/spec.md` |
| `webcompy/ports/_worker.py`, `webcompy/ports/_browser/_worker.py`, `webcompy_server/ports/_worker.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `web-workers/spec.md`, `browser-probes/spec.md` |
| `webcompy/ports/_storage.py`, `webcompy/ports/_browser/_storage.py`, `webcompy_server/ports/_storage.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `composables/spec.md`, `app-styles/spec.md` |
| `webcompy/ports/_indexed_db.py`, `webcompy/ports/_browser/_indexed_db.py`, `webcompy_server/ports/_indexed_db.py` | `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `browser-probes/spec.md` |
| `webcompy/ports/` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `remote-dom-protocol/spec.md`, `async-scheduler/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `custom-element-components/spec.md`, `fetch-middleware/spec.md`, `composables/spec.md`, `architecture/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy/ports/_markdown.py` | `port-abstraction/spec.md` |
| `webcompy/ports/_resource.py`, `webcompy/ports/_browser/_resource.py`, `webcompy_server/ports/_resource.py` | `resource-port/spec.md`, `browser-api/spec.md`, `port-provisioning/spec.md` |
| `webcompy_server/ports/` | `virtual-dom/spec.md`, `port-abstraction/spec.md`, `server-fetch-asgi/spec.md`, `asgi-embed/spec.md`, `async-scheduler/spec.md`, `custom-element-components/spec.md`, `port-provisioning/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy_server/__init__.py` | `asgi-embed/spec.md`, `server-fetch-asgi/spec.md`, `prebuild/spec.md`, `resource-port/spec.md`, `plugin-system/spec.md`, `rpc-middleware/spec.md` |
| `webcompy_server/_plugin.py` | `plugin-system/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/_static_route.py`, `webcompy_server/_prebuild.py`, `webcompy_server/_asgi.py` | `prebuild/spec.md`, `asgi-embed/spec.md`, `cli/spec.md`, `ssg-via-ssr/spec.md`, `server-fetch-asgi/spec.md`, `pwa/spec.md`, `config-separation/spec.md`, `web-workers/spec.md`, `plugin-system/spec.md` |
| `webcompy_server/_context.py`, `webcompy_server/_html.py`, `webcompy_server/_teleport_emission.py` | `teleport/spec.md`, `virtual-dom/spec.md`, `elements/spec.md`, `async-scheduler/spec.md`, `app-lifecycle/spec.md`, `loading-screen/spec.md`, `pwa/spec.md`, `cli/spec.md`, `prebuild/spec.md`, `resource-port/spec.md`, `css-architecture/spec.md`, `head-vdom/spec.md`, `plugin-script/spec.md`, `plugin-system/spec.md`, `pyscript-bundle/spec.md`, `web-workers/spec.md`, `server-fetch-asgi/spec.md` |
| `webcompy_server/contrib/` | `typed-response/spec.md`, `plugin-system/spec.md` |
| `webcompy_server/rpc/` | `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_dispatcher.py` | `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_streams.py` | `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_ws_endpoint.py`, `webcompy_server/rpc/_subscriptions.py` | `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy/plugin/` | `plugin-system/spec.md`, `plugin-script/spec.md`, `fetch-middleware/spec.md`, `rpc-middleware/spec.md` |
| `webcompy/di/` | `di-scope/spec.md`, `di-injection/spec.md`, `dependency-resolver/spec.md` |
| `webcompy/ajax/`, `webcompy/aio/` | `async/spec.md`, `async-rendering/spec.md`, `browser-api/spec.md`, `async-scheduler/spec.md`, `port-provisioning/spec.md`, `typed-api-client/spec.md`, `typed-response/spec.md`, `signal-stream/spec.md`, `fetch-middleware/spec.md` |
| `webcompy/realtime/` | `sse-composable/spec.md`, `websocket-composable/spec.md`, `signal-stream/spec.md`, `typed-realtime/spec.md`, `reactive/spec.md`, `di-scope/spec.md` |
| `webcompy/realtime/_typed.py` | `typed-realtime/spec.md`, `typed-response/spec.md`, `typed-api-client/spec.md` |
| `webcompy/ajax/_serde.py` | `typed-api-client/spec.md`, `typed-response/spec.md` |
| `webcompy/ajax/_sse.py` | `sse-parser/spec.md` |
| `webcompy/ports/_fetch.py`, `webcompy/ports/_browser/_fetch.py` | `port-abstraction/spec.md` |
| `webcompy_server/ports/_fetch.py` | `port-abstraction/spec.md`, `server-fetch-asgi/spec.md` |
| `webcompy_cli/` | `cli/spec.md`, `app-config/spec.md`, `pyscript-bundle/spec.md`, `wheel-builder/spec.md`, `prebuild/spec.md`, `project-config/spec.md`, `config-separation/spec.md`, `inspect-cli/spec.md`, `ssg-via-ssr/spec.md`, `asgi-embed/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `json-rpc/spec.md`, `loading-screen/spec.md`, `pwa/spec.md`, `web-workers/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md` |
| `webcompy_cli/_secret_guard.py` | `cli/spec.md`, `wheel-builder/spec.md`, `config-separation/spec.md` |
| `webcompy_cli/_wheel_builder.py` | `wheel-builder/spec.md` |
| `webcompy_cli/_lockfile_sync.py`, `webcompy_cli/_lock.py` | `lockfile/spec.md`, `dependency-resolver/spec.md`, `config-separation/spec.md`, `cli/spec.md`, `pyscript-bundle/spec.md` |
| `webcompy_cli/_workers.py` | `cli/spec.md`, `web-workers/spec.md`, `ssg-via-ssr/spec.md`, `config-separation/spec.md` |
| `webcompy_cli/_prebuild.py`, `webcompy_cli/_output.py` | `prebuild/spec.md`, `cli/spec.md`, `ssg-via-ssr/spec.md`, `asgi-embed/spec.md`, `config-separation/spec.md`, `project-config/spec.md`, `pwa/spec.md`, `web-workers/spec.md` |
| `webcompy_testing/`, `webcompy_testing/_worker.py`, `webcompy_testing/_rpc.py` | `testing-module/spec.md`, `web-workers/spec.md`, `async-scheduler/spec.md`, `custom-element-components/spec.md`, `json-rpc/spec.md` |
| `webcompy_data/` | `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md`, `web-workers/spec.md`, `indexed-db-storage/spec.md`, `package-topology/spec.md` |
| `webcompy_data_server/` | `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `package-topology/spec.md`, `meta-package-extras/spec.md`, `release-process/spec.md`, `plugin-system/spec.md`, `json-rpc/spec.md` |
| `tests/` (unit), `e2e/` (E2E) | `test-execution-paths/spec.md`, `e2e-testing/spec.md`, `markdown-document/spec.md` |
| `tests/browser/`, `webcompy_testing/browser_runner/` | `browser-test-harness/spec.md`, `test-execution-paths/spec.md` |
| `webcompy_cli/_browser_test_harness.py` | `browser-test-harness/spec.md`, `cli/spec.md`, `pyscript-bundle/spec.md`, `web-workers/spec.md` |
| `webcompy_cli/_browser_probes.py`, `webcompy_cli/_dualrun_pytest_plugin.py`, `tests/.dualrun/` | `browser-dualrun/spec.md`, `browser-probes/spec.md` |
| `webcompy_cli/_version_sweep.py`, `scripts/run-browser-version-sweep.sh` | `browser-probes/spec.md` |
| `webcompy_cli/_inspect_pyexec.py`, `webcompy_testing/browser_runner/` (evaluate) | `inspect-pyexec/spec.md`, `browser-test-harness/spec.md` |
| `tests/browser/probes/` | `browser-probes/spec.md`, `browser-test-harness/spec.md`, `micropython-renderer/spec.md` |
| `docs_app/` | `docs-site-home/spec.md`, `docs-site-documents/spec.md`, `docs-migration-guide/spec.md`, `docs-api-reference/spec.md`, `docs-llms-txt/spec.md`, `docs-e2e/spec.md`, `demo-iframe-isolation/spec.md`, `loading-screen/spec.md`, `release-process/spec.md` |
| `docs_app/static/_demos/` | `demo-iframe-isolation/spec.md`, `docs-site-documents/spec.md`, `theme-system/spec.md`, `design-tokens/spec.md`, `web-workers/spec.md`, `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md` |
| `templates/` | `docs-site-documents/spec.md`, `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `cli/spec.md` |
| `e2e/docs/` | `docs-e2e/spec.md`, `demo-iframe-isolation/spec.md`, `test-execution-paths/spec.md` |
| `.github/workflows/`, `scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`, `CHANGELOG.md` | `release-process/spec.md` |
| `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `[tool.pydoclint]` in `pyproject.toml` | `api-docstrings/spec.md`, `docs-api-reference/spec.md` |
| `scripts/generate_api_reference.py` | `docs-api-reference/spec.md` |
| `scripts/check_llms_docs.py` | `docs-llms-txt/spec.md` |
| other directories (`exception/`, `utils/`, `logging.py`) | `overview/spec.md`, `architecture/spec.md`, `browser-api/spec.md`, `prebuild/spec.md` |

Always start with `openspec/specs/overview/spec.md` and `openspec/specs/architecture/spec.md`.

## Current Specs

| Spec | Description |
|---|---|
| `overview` | Framework purpose, core promises, development lifecycle; Purpose-section governance (no gap lists) |
| `architecture` | Dual-environment model, PEP 562 lazy top-level imports, project structure, CLI workflows, `.zip` `files` / `.whl` `packages` delivery, hydration |
| `release-process` | Single permanent `main` + workflow-managed `release` pointer branch, lockstep PEP 440 versioning & internal pin tooling across all 6 published workspace distributions, strict changelog & Release Intent Gate, least-privilege DAG-ordered OIDC PyPI/tag pipeline, manual GitHub Releases, and dev docs banner + `noindex` variant |
| `reactive` | Reactive state primitives and change propagation |
| `effect` | Side-effecting functions with automatic reactive dependency tracking |
| `components` | Component definition styles, props, slots, scoped CSS, lifecycle |
| `custom-element-components` | Named Light DOM custom elements (`BrowserCustomElementPort` and `RemoteCustomElementPort`): wrapper boundaries, multiple roots, document-connection hooks, observed attributes, non-`eval` registration (`Reflect.construct`), synchronous boot-conflict detection, hydration ordering |
| `composables` | Reusable stateful logic functions (`use_state`, `use_local_storage`, `use_session_storage`, etc.) backed by injectable `StoragePort` (`STORAGE_PORT_KEY`) for browser and worker contexts |
| `indexed-db-storage` | Asynchronous binary key-value persistence (`IndexedDBPort`, `StorageQuotaError`, `get_indexed_db_port`, `use_indexed_db`, `FakeIndexedDBPort`) across main thread, App Worker, Compute Worker, SSR, and tests |
| `i18n` | Reactive internationalization core: DI-managed `I18nManager` with locale Signal and `use_i18n` controller, dot-path catalogs with `{param}` interpolation, CLDR plurals via a built-in table with pipe shorthand and opt-in Babel adapter, fallback chain, and cookie-only locale persistence with deterministic SSR/hydration parity |
| `template-engine` | HTML template parsing and variable interpolation that produces reactive WebComPy Element trees |
| `markdown-document` | Markdown frontmatter parsing, `load_markdown_document` (with scrollable table wrapping and opt-in heading permalinks), TOC extraction (excluding anchor glyphs), opt-in `prose.css` typography preset and overflow containment |
| `markdown-conformance` | Byte-exact cmark-gfm compatibility of `DefaultMarkdownParser` HTML output, strict-xfail suite |
| `elements` | DOM element creation, reactive updates, conditional/list rendering, and `DomNodeRef.get_bounding_client_rect()` (`BoundingClientRect`) layout measurement |
| `list-reconciliation` | Key-based reconciliation for efficient DOM reuse |
| `nested-dynamic-element` | Nesting of `repeat` and `switch` at arbitrary depth |
| `dict-repeat-overload` | Efficient DOM reconciliation for `ReactiveDict` with `repeat()` |
| `element-preserve-children` | `:preserve_children` attribute for externally-managed child DOM nodes |
| `error-handling` | `ErrorBoundary` element, error propagation walk, SSR-tolerant/SSG-fail-fast policy, RouterView implicit boundaries |
| `forms` | Field wrapper, built-in validators, Form aggregation, `:bind` integration |
| `head-vdom` | Declarative head element management via `HeadElement` VDOM |
| `router` | Client-side routing, hash/history modes, path params, dual dictionary-table and decorator/imperative registration (`@page`, `add_page`, `add_lazy_page`, `include_router`, `@not_found`), `SubRouter` modular grouping, lazy compilation, RouterLink active state, hover/focus chain & resource preloading |
| `router-hooks` | Navigation lifecycle callbacks and verb-named registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) |
| `router-testing` | Verification specification tracing `router` and `router-hooks` decorator/`SubRouter`/lazy-compilation requirements to concrete boundary classes and pass criteria |
| `scroll-restoration` | Window scroll management across navigations (`ScrollManager` and `RemoteScrollManager`): scroll-to-top on push, position restore on Back/Forward, `scrollRestoration="manual"`, config opt-out, post-render scheduling with bounded height-clamped retry |
| `app` | Application bootstrapping, hydration, head management |
| `app-lifecycle` | App start/run/shutdown across browser and server entry points |
| `app-config` | AppConfig, ServerConfig, GenerateConfig dataclasses, plus opt-in `WebComPyBuildConfig.runtime_mode` (`"pyodide"` or `"micropython-worker"`) and `--runtime-mode` CLI override |
| `config-separation` | Separation of browser-relevant config from server-only build config, `WorkerBuildConfig` per-worker dependencies and external `package_path` validation, and `runtime_mode` build-only confinement |
| `project-config` | Two-file project configuration (supporting single-line opt-in `runtime_mode="micropython-worker"` in `webcompy_config.py` and `--runtime-mode` overrides) |
| `cli` | Dev server (with external worker reload watching), SSG, project scaffolding, zero-`micropip` `.zip` `files` boot for zero-dep apps, hybrid `runtime_mode="micropython-worker"` packaging (`webcompy_mpy-*.zip`, `_wc_app_worker-*.py`, `wc-manifest`, `window.__wcp_js_gate`), `WorkerBuildConfig` / `WebComPyBuildConfig.workers` per-worker dependency and external package `.zip` isolation, static AST entrypoint validation, deterministic Web Worker bootstrap generation/serving (`/_webcompy-worker/`, unconditionally emitting `_wc_executor-{hash8}.py` for `"__webcompy_executor__"` across both runtime modes) and `<meta name="webcompy-worker-configs">` emission, union local WASM resolution, prod/SSG static and UI CSS cache busting (`?v=<hash>`), aggregate resource version metadata and immutable versioned resource headers, and immutable archive (`.whl`/`.zip`)/WASM cache headers |
| `browser-api` | Browser, worker, and ContextVar-scoped live-client runtime detection (`IS_EMSCRIPTEN`, `IS_WORKER`, `ENVIRONMENT`, `is_live_client()`), worker-safe console logging and `aio_run` scheduling (with `AsyncSchedulerPort` delegation in live-client workers), and lazy `_PyScriptBrowserModule` live `window` proxy abstraction |
| `render-context-abc` | Abstract `RenderContext` with `_register_ports()`, `BrowserRenderContext`, `ServerRenderContext` (`webcompy-server`), and `WorkerAppRenderContext` (`webcompy.app`, `is_live_client == True`) |
| `port-abstraction` | Typed, injectable port ABCs replacing monolithic `browser`, including `StoragePort`, `DOMPort.query_bounding_client_rect`, `TransitionPort.resolve_computed_style`, `HostPort.trigger_download`, static-subtree bulk element creation hooks, worker peer-brokering hooks (`PeerChannelRequest`, `bridge_peer`), worker-global network ports (`BrowserFetchPort` with single-pass `arrayBuffer()` & `ByteFetchStream`/`stream_bytes`; `BrowserWebSocketPort` with binary `bytes`/`Uint8Array` & `on_binary`; `BrowserEventSourcePort`), and remote/worker ports (`webcompy.ports._remote`) |
| `port-provisioning` | Subclass-polymorphic `_register_ports()` provisioning across `BrowserRenderContext`, `ServerRenderContext`, and `WorkerAppRenderContext` with lazy `DIScope` callable factories for optional ports |
| `remote-dom-protocol` | Versioned UI IR / JSONL v1 opcode and control-envelope protocol between App Workers (`WorkerAppRenderContext`) and main-thread DOM renderers (`RemoteDOMPort`, body-level snapshots with inert node guards, UTF-16 `splitText`, reflected form properties, listener bitflags incl. `EVENT_FLAG_AT_TARGET_ONLY`, cookie/storage/media/scroll/transition/custom-element/rect/clipboard sync, zero-copy `File` & `ArrayBuffer` download transfers, `popstate`, `dom_err`, `RemoteTransport`, `InMemoryRemoteTransport`) |
| `micropython-renderer` | MicroPython (`v1.28+`) main-thread hybrid renderer (`webcompy._mpy_renderer`): language/FFI subset enforcement, Approach 1A explicit `try/catch` JS gate (`JsError`), pure-Python DOM Security Gatekeeper (`SecurityPolicyError` / `dom_err`), inert host `<script>`/`<template>` protection, non-`eval` custom elements with microtask coalescing, scroll retry/supersession, `raf2`/`q_style`/`q_rect`/clipboard/zero-copy file & download bridges, Plan Beta DOM snapshot & `wc-manifest` Phase 1 local UI / Event Replay, Python `LoadingController` parity, JSONL v1 `PatchApplier`, and zero-relay `wc_peer_*` `MessageChannel` worker broker |
| `fetch-middleware` | Stackable `FetchMiddleware` chains around `FetchPort.fetch/stream/stream_bytes`: registries on DI, plugin hooks, `next(response=...)` interception (`Response`, `FetchStream`, `ByteFetchStream`) with hydration/blocked-path delegation, header-commit-time streaming resolution |
| `resource-port` | Async `ResourcePort` ABC + `ServerResourcePort`/`BrowserResourcePort` for app-package resource files, singleflight in-flight deduplication, and versioned `?v=<hash>` fetches (replaces legacy `load_asset`) |
| `virtual-dom` | Server-side virtual DOM tree for SSG and testing, CSS selector resolution over the virtual tree, and lazy static inner-HTML serialization/expansion |
| `async` | Async operations, HTTP client integration |
| `async-scheduler` | `AsyncSchedulerPort` task scheduling interface with render-task scoping (`schedule(coro, *, render=False)` / `await_pending(*, only_render=False)`); browser drain gates the hydration reveal while non-render tasks stay fire-and-forget |
| `typed-api-client` | Schema-driven typed deserialization (`from_json`) and `response_type` typed requests on `HttpClient`, including validation strictness and container/scalar coercion |
| `typed-response` | Metadata-augmented responses: framework-neutral `encode_with_meta`, JSON Pointer type-tag maps, header (`X-WebComPy-Transfer-Meta`) and body (`__webcompy_transfer_meta__`) wire modes, `TypedJSONResponse` FastAPI contrib, and client-side metadata consumption layered on schema-driven coercion |
| `async-component-setup` | Async component definition support via two-phase initialization during `_render()` |
| `async-rendering` | Async rendering pipeline, async lifecycle hooks, sequential sibling rendering |
| `client-only` | ClientOnly element for browser-only rendering with optional SSR fallback |
| `di-scope` | Resolution boundary, child detachment on `dispose()`, and lifecycle for DI values |
| `di-injection` | Provide/inject pattern for scoped dependency resolution across components and worker RPC calls (`WorkerServer.di_scope` and per-call `AsyncExitStack`) |
| `dependency-resolver` | Classification of main and per-worker app dependencies (including external worker `pyproject.toml` resolution, self/main/framework filtering, and fail-closed rejection of server-only workspace packages such as `webcompy-data-server`) for browser deployment |
| `e2e-testing` | Browser-based validation of WebComPy apps across serving modes (`prod`/`static`) and opt-in `runtime_mode` (`"pyodide"` and `"micropython-worker"` hybrid + data-layer dual-mode E2E suite) |
| `docs-e2e` | E2E testing for `docs_app` pages (`docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, `docs-data`, `docs-hybrid`), role/text/class selectors without `data-testid`, console/traceback guards, zero user-registered workers on docs shell (`"__webcompy_executor__"` only), and interactive demo iframe + live PyWorker showcase verification (including Matplotlib-in-Worker and Local SQLite & Parallel Analytics) |
| `docs-site-home` | docs_app Home landing page: four-band landing layout (hero, balanced feature-card grid without margin drift, quick-start teaser, footer), deduplication from installation guides, and symmetric CodeBlock vertical spacing via docs_app stylesheet |
| `docs-site-documents` | docs_app documentation section: category section model manifest (`Getting Started` / `Guides` / `Basic Usage` / `Advanced Usage` incl. Web Workers, `WorkerPoolExecutor`, & `"Data & Databases"` / `Server & Tooling` incl. `InProcessWorkerPort`, `/_webcompy-worker/`, `Database Connections`, & `Deployment Templates` / `Examples` incl. `Local SQLite & Parallel Analytics` / `Migration` / `API Reference`), manifest-driven routes and grouped scrollable dropdown, deduplicated layout CSS, inline `DocsRoot` skip-link styling, viewport-bounded sticky sidebar and TOC, Prev/Next paging, `resource_transfer="used"` payload minimization, Cloudflare Pages immutable `_headers`, client-side search, ARIA landmarks/controls/`404` recovery layout, copyable `CodeBlock` and heading permalinks, absolute-URL cross-link validation, current `@define_component()` example convention, and secret-guard-verified `templates/` blueprints |
| `docs-migration-guide` | Migration guides under `/documents/migration/`: FastAPI + Jinja2 architecture shift, ASGI strangler strategies, live mocked before/after comparison, conversion tables, exact template compatibility/error matrix, and phased exit-criteria checklist |
| `docs-api-reference` | Generated-plus-authored `/documents/api/` reference skeletons (`scripts/_api_surface.py`, `scripts/generate_api_reference.py`, `--check` CI drift gate, full public API coverage across all six workspace packages incl. `/documents/api/data-packages`, author-region preservation, and non-duplication with conceptual guides) |
| `docs-llms-txt` | LLM-readable documentation endpoints under `docs_app/` (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, URL-mirrored `.md` pages), discovery links across site/README/docstrings/metadata/CLI across all six workspace packages, CI sync validation (`scripts/check_llms_docs.py`), and `docs_app/llms_preamble.md` maintenance rules |
| `internal-naming` | Correct English spelling of internal/private API identifiers |
| `package-kind` | `PackageKind` enum for classifying browser dependencies |
| `lockfile` | Reproducible builds via `webcompy-lock.json` (`version = 2` with optional `"workers"` section, external worker `pyproject.toml` sync comparison, and bidirectional validation) |
| `pyscript-bundle` | Local serving of complete PyScript offline bundle (incl. worker CDN transitive wheels and conditional `micropython/` extraction/verification) and `<head>` `modulepreload`/`preload` hint injection across `pyodide` and `micropython-worker` modes |
| `wheel-builder` | Deterministic single-pass PEP 427 Python wheel, zero-`.dist-info` content-hashed `.zip` archives (main and per-worker `worker_{slug}_deps-*.zip`), and isolated `webcompy_mpy-*.zip` renderer archive |
| `project-local-cache` | Per-app `.webcompy_modules/` cache for runtime assets |
| `plugin-system` | Extension mechanism via `WebComPyPlugin` base class |
| `plugin-script` | Declarative loading of JavaScript resources, including synchronous pre-paint `<head>` scheduling before stylesheets |
| `reactive-dropdown` | Demonstration of reactive dropdown menus |
| `demo-iframe-isolation` | Isolated iframe PyScript contexts for demos (supporting `.zip` framework inheritance via `config.files`, isolated Pyodide `PyWorker` demos with only built-in `"__webcompy_executor__"` on the docs shell including Matplotlib-in-Worker, and the static-hostable Local SQLite & Parallel Analytics demo with `webcompy_data.zip` + `_wc_executor.py`), parent theme sync, design-token contrast parity, component-scoped style boundaries, and responsive auto-sizing |
| `inspect-cli` | CLI tool for browser inspection of WebComPy apps |
| `json-rpc` | JSON-RPC 2.0 dispatcher, shared `WCPB` v1 binary sidecar codec (`_binary_codec`), content-negotiated HTTP binary/JSON transport (`application/vnd.webcompy.rpc-frame+bin`), transport-neutral core envelope/dispatch/stream-runner helpers (`webcompy.rpc._envelope`, `_dispatch`), procedure registry, metadata extension, allowlist type decoding, typed browser client |
| `rpc-middleware` | Stackable `RpcMiddleware` chains over HTTP RPC: typed args/headers context with batch/streaming metadata, immutable `Content-Type` force-back (JSON or WCPB), validated `next(response=...|stream=...)` synthesis through `_resolve_single` (supporting `FetchStream` and `ByteFetchStream`), registries on DI and plugin hooks |
| `rpc-contracts` | Declarative RPC contracts (`Procedure`/`StreamingProcedure`/`Subscription`/`RpcCall`/`batch`/`notify`/`RpcTransport`/`RpcHttpClient`/`bind`) with registration validation and transport dispatch |
| `rpc-streaming` | Finite, call-scoped streaming RPC responses: generator-function procedure registration with element-schema extraction, `RpcStream` typed async iterator with state and close semantics, HTTP SSE (`text/event-stream`), length-prefixed `WCPB` v1 binary HTTP streams (`application/vnd.webcompy.rpc-stream+bin` via `WcpbStreamDecoder`/`ByteFetchStream`), WebSocket transport, mid-stream error propagation, client cancellation, and SSR degradation to an empty finished stream |
| `rpc-websocket` | JSON-RPC 2.0 over WebSocket: WS dispatcher endpoint with adaptive text JSON / `WCPB` v1 binary framing and bounded `StreamCallHub` backpressure, `RpcWsClient`, subscription streams with cursors, rejoin/catch-up/`resync_required`, application-level heartbeat, `force_close` |
| `scoped-css-incremental` | Per-component `<style data-webcompy-cid="...">` injection |
| `loading-screen` | Boot-time loading experience: presentation modes, interaction policies, staged progress, grace period and fade-out timing, dormant/wake-up treatment, stall watchdog, accessibility, custom-template toolkit contract |
| `reactive-scoped-style` | Per-component reactive scoped style via dedicated style element |
| `app-styles` | App-level reactive style injection via unlayered dynamic styles and declarative zero-JS pre-paint variants (`PrePaintStyle`, `pre_paint_vars`, `use_pre_paint_style`) |
| `css-architecture` | Fixed CSS `@layer` order (`reset, tokens, components, prose, webcompy-scope`), layered reset/components/code-block stylesheets, unlayered dynamic styles, and versioned `index.css` link placement before scoped styles |
| `design-tokens` | Light/dark CSS custom property token system (`tokens.css` / `_tokens.py`), WCAG 2.1 AA contrast, `:root` `color-scheme` and native form control defaults |
| `theme-system` | Reactive `ThemeManager`, explicit `color-scheme` declarations, `webcompy-theme` cookie persistence with synchronous pre-paint resolution, and static/SSG theme hydration parity |
| `testing-module` | TestRenderer, fake ports (`FakeFetchPort` `byte_streams`/`stream_bytes`, `FakeWebSocketPort` binary `emit_binary`/`sent_frames`), InProcessWorkerPort (multi-channel DI inheritance, shared Single-Writer pooling, P2P bridging, `resolve_entrypoints`, `register_entrypoint`, auto-resolution of `"__webcompy_executor__"`), and scope helpers for browserless testing |
| `server-fetch-asgi` | Self-site fetch via ASGI transport during SSR/SSG, page-route blocking |
| `asgi-embed` | Embedding a WebComPy serving app into a host ASGI application, including fetch-port wiring (`root_app`), `base_url`/prefix alignment, and blocked-path behavior |
| `suspense` | Declarative async boundary showing fallback while children load, with SSR awaiting and hydration integration |
| `teleport` | Teleport element relocating a subtree via a single anchor placeholder, with default-on SSR block emission, proxy-safe live DOM anchoring, marker-delimited consumption, and host-node preservation |
| `transition` | CSS-class-driven enter/leave animations for a single conditional child via the `Transition` element, with delayed removal, duration resolution, node accounting, and reduced-motion support |
| `hydration-data-transfer` | Server-to-browser data transfer for `AsyncResult` states, `FetchPort` response caches (excluding non-textual/binary/WCPB responses from baked SSR transfer), and `Signal` values via versioned payload injection |
| `signal-value-transfer` | Collection and restoration of `Signal`/`Computed`/`ReactiveList`/`ReactiveDict` values across the hydration boundary via `__signal_members__` |
| `signal-stream` | Bidirectional conversion between occurrence-based streams and signals: `to_signal`, `to_reactive_list`, `to_async_iter`, with AsyncResult-style error/completion signals, drop-oldest capping, and lifecycle cleanup |
| `sse-composable` | `use_event_source` composable sharing per-app SSE connections: reference-counted registry keyed by `(transport, url)`, per-subscriber pull-based queues, connection-handle async iterator with `.state` signal and `.close()`, `SSEvent` dataclass, SSR no-op fallback, and fetch-based POST support with EventSource-style reconnection |
| `sse-parser` | Framework-internal `text/event-stream` codec: incremental, boundary-safe parser (`event`/`data`/`id`, comments, CRLF, id persistence, trailing-partial discard) and a matching frame formatter, both pure Python |
| `websocket-composable` | `use_websocket` composable for bidirectional text messaging over a shared, reference-counted connection (with exclusive binary frame routing for internal binary-capable subscribers such as `RpcWsClient`): protocols-aware registry keying, client-side reconnection with exponential backoff and jitter, `.last_close` close introspection, disconnected send policy with opt-in buffering, and SSR no-op fallback |
| `web-workers` | Dedicated PyScript Web Workers runtime (`webcompy.worker`): `WebWorker` (`entrypoint="<module>:<attr>"`, `inherit_config=True`), reserved `"__webcompy_executor__"` worker (`executor_worker` + `_webcompy.exec_callable`), `WorkerRegistry`, `WorkerClient`, multi-channel `WorkerServer` (`di_scope`, per-call `AsyncExitStack`, `attach_channel`/`detach_channel`, `(channel_id, req_id)` streams), `run_worker`, pooled `use_worker`, `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, `as_completed`, `use_worker_executor`, main-brokered P2P `inject_worker_peer` (`wc_peer_*`), zero-copy `Transferable` binary framing shared via `webcompy.rpc._binary_codec` / `"pickle"` framing, 3-layer `BrowserWorkerPort` config merge (`<meta name="webcompy-worker-configs">` + `inherit_config=False`), `<meta name="webcompy-workers">` script auto-resolution, isolated worker dependency/external-package archives & WASM delivery, and `InProcessWorkerPort` |
| `typed-realtime` | Typed message send/receive for realtime composables: `message_type` dataclass contract, typed-response body wire envelope, strict-by-default reconstruction, skip-on-error `.last_error` surfacing, and app-scoped realtime type allowlist |
| `readonly-signal` | Read-only reactive values with an external-only update channel: `use_readonly_signal`, `use_window_event`, `use_document_event`, with lifecycle-bound listener cleanup and no hydration transfer |
| `transfer-codec` | Layered serialization engine (encode/decode) preserving Python type fidelity across the hydration boundary via `__webcompy_`-tagged JSON |
| `payload-compression` | Optional gzip compression of the hydration data transfer payload via stdlib `zlib`/`base64`, threshold-based activation, `__webcompy_compressed__` envelope flag |
| `ssg-via-ssr` | SSG via SSR: shared `BuildArtifacts` (including generated worker bootstrap payloads/mappings and hybrid `runtime_mode`/`mpy_wheel_filename`/`app_worker_script` parity), ASGITransport route fetching, prod/dev ASGI app modes |
| `prebuild` | Build-once prebuild pipeline (`prebuild_app`, `webcompy prebuild`, `--emit-python`), unified `prerender` depth (`"none"`, `"static"`, `"all"` + nested `RouterPage.prerender`), O(1) `PrebuildManifest` validation (incl. optional `worker_scripts`, `worker_packages`, `worker_dep_archives`, and backward-compatible hybrid `runtime_mode`/`mpy_wheel_filename`/`app_worker_script`), and `create_prebuilt_asgi_app()` for CPython FaaS and threadless Emscripten runtimes |
| `pwa` | Declarative Progressive Web App support: Web App Manifest generation/serving/injection, build-time framework-owned Service Worker template (no user JS, no third-party libraries), precache enumeration of build output with clean-URL index resolution and opt-in runtime precache (keeping lightweight `/_webcompy-worker/*.py` scripts precached while gating heavy worker archives/WASM on `precache_runtime`), same-origin runtime caching rules (cache-first/network-first/stale-while-revalidate) with isolated caches and eviction, immediate activation with old-cache cleanup, offline navigation fallback, base-URL-scoped registration injection, and dev-mode-off-by-default |
| `test-execution-paths` | Physical separation between unit (`tests/`), browser (`tests/browser/`), and E2E (`e2e/`) tiers; opt-in `WEBCOMPY_RUN_E2E=1` / `WEBCOMPY_RUN_BROWSER=1` gates; `scripts/run-e2e-tests.sh` and `scripts/run-browser-tests.sh` canonical entry points |
| `browser-dualrun` | Classification of `tests/` modules for PyScript dual-run eligibility (read-only AST pass with pragma overrides), in-page or hybrid `micropython-worker` execution of the eligible subset via the harness mount, and bucketed CPython-vs-PyScript divergence reporting (`artifacts/browser-dualrun.json` with `runtime_mode`, informational) |
| `browser-probes` | Environment probe battery under `tests/browser/probes/` codifying PyScript-only contracts (including non-COI `PyWorker` + `MessageChannel` + `Transferable` handshakes and P2P worker-to-worker `MessageChannel` zero-copy transfers) as a hard-gate suite, plus a manually-triggered version-bump sweep diffing probe outcomes across the pinned and a candidate PyScript version |
| `inspect-pyexec` | `webcompy inspect pyexec`: single-shot and REPL evaluation of Python code inside the harness PyScript interpreter with structured JSON output; confined to the harness session, independent from `inspect-cli` |
| `browser-test-harness` | PyScript-native in-browser unit testing: harness server (runtime assets, py-config, manifest, harness page, plus opt-in `micropython-worker` hybrid execution over `MessageChannel`), in-page runner with `app`/`dom_root` fixtures and per-test isolation, pytest dispatch over `window.__webcompy_test__.run_one`, wheel vs source-mount supply modes, crash containment, and console-error capture |
| `doc-spec-references` | Governance of how universal docs reference `openspec/specs/`; retired API-name blocklist; `scripts/check-doc-spec-refs.py` guardrail |
| `api-docstrings` | Docstring coverage and Google-style structure for public interfaces of all four packages; ban on OpenSpec artifact references in docstrings and comments; stdlib-only strict checker with migration baseline (`scripts/check-docstrings.py`); same-PR docstring-implementation sync with must-fix inconsistency blocking approval |
| `code-block` | `CodeBlock` component rendering syntax-highlighted code as framework-managed token spans (direct children of `<code>`, wrapper-free static token batching, and zero-signal `DomNodeRef` copy button updates), plus the `highlight()` HTML-string API with dual `tok-*`/Pygments classes |
| `ui-primitives` | Two-layer first-party UI components: headless contract (behavior-only with structural CSS, `data-state` vocabularies, `class_name` pass-through), themed composition with token-based defaults, three import paths, stylesheet delivery through `/_webcompy-ui/`, and the Spinner pair |
| `ui-form-controls` | First-party form controls (Input, Textarea, Select, Checkbox, Switch, Radio/RadioGroup, FormField) as headless/themed pairs: Field/raw binding via `:bind` (including select support), native elements in custom-element wrappers, Switch ARIA pattern, RadioGroup shared generated name, FormField DI-confined association ids with `aria-invalid`/`aria-describedby`/`data-state` touched-invalid gating, and themed defaults in the primitives stylesheet |
| `ui-file-controls` | First-party `FileInput` and `FileDropzone` headless/themed pairs: unified `list[LocalFile]` binding without `:bind`, native `<label for>` + `sr-only <input type="file">` Transient User Activation preservation across `pyodide` and `micropython-worker` modes, `drag_depth` flicker-free drag-and-drop tracking, `FilePort.has_file_payload` and `matches_accept` filtering with `on_reject`, orthogonal `data-state`/`data-dragging`/`data-has-files`/`data-disabled` attributes, and `<input>.value = ""` reset synchronization |
| `ui-overlay` | First-party overlay components (Modal, Drawer, Dropdown, Toast) as headless/themed pairs: dialog accessibility contract, dimmed dark backdrop scrim, tokenized panel surfaces/elevation (`--shadow-lg`), menu button keyboard model with propagation-owned toggle and capture-phase outside close, per-instance hydration-stable DOM ids, optional `render_closed` static menu mode, trigger-anchored menu positioning (`align`, `positioning` escape hatch) with scroll/resize re-measurement, and the toast queue with live region and auto-dismiss |
| `ui-disclosure` | Disclosure and feedback components (Tabs, Collapse/Accordion, Alert, Progress, Badge, Skeleton, Card) as headless/themed pairs: tablist contract with roving tabindex and hidden persistent panels, key-based `tabs`/`items` props, per-instance hydration-stable DOM ids, Collapse/expand animated through the Transition capability via a CSS natural-height technique, Accordion open policy, variant-to-role Alert mapping, determinate/indeterminate Progress ARIA, decorative Skeleton, structural Card |
| `syntax-highlight-lexers` | `Lexer` protocol, lexer registry (name/alias/file-extension lookup), built-in Python/Bash/TOML lexers, `LexerInfo` introspection, Pygments adapter skeleton |
| `file-io` | Public `webcompy.files` namespace (`LocalFile`, `BufferLike`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) backed by lazily-provisioned `BlobUrlPort`, `FilePort`, and `DownloadPort` across main-thread Pyodide, hybrid `micropython-worker`, SSR/SSG (`noop=True`), and `webcompy-testing` fakes |
| `webcompy-data-core` | Pure-Python `webcompy-data` package (`webcompy_data`): declarative `QueryContract`/`MutationContract`/`StreamingQueryContract`, zero-dependency `ArrowTableBytes`/`ParquetBytes`/`DatasetTicket`, transport-agnostic `DataSource` DI (`ServerDataSource`, `WorkerDataSource` with root `shared=True` pinning and worker P2P routing), per-`DIScope` SWR `ClientQueryCache` + L2 `IndexedDBCachePersistence`, reactive hooks (`use_query`, `use_mutation`, `use_streaming_query`), and Layer 3 `FakeQueryClient` |
| `webcompy-data-local-sync` | Single-Writer `SqliteWorkerConnection` (lazy `sqlite3`, raw-SQL isolation, `set_authorizer` + `PRAGMA query_only = ON` read-only guard, `leaf_worker_guard` DAG check, `_conn_lock` serialization, synchronous `COMMIT`-turn `serialize()`, `"immediate"`/`"debounced"` durability + `flush()` barrier, validated `.db` export/import), atomic `TableSyncSpec`/`SyncEngine`/`use_table_sync` (`replace` & watermark `upsert`), and Layer 4 `SqliteTestHarness` |
| `webcompy-data-server-core` | CPython `webcompy-data-server` Pure Glue core: optional 3-tier stdlib `tomllib` `connections.toml` loader and flat `WEBCOMPY_CONN_<NAME>__<FIELD>` overrides, safe `${ENV}`/`${ENV:-default}` expansion, unknown-key validation, `SecretValue` masking & POSIX `*_file` checks, `entry_points`-extensible `ConnectorRegistry` (`sqlite`, `dbapi`, `async_client`), `BaseConnection` + declarative import-time bindings, fail-closed multi-tenant `ServerCacheStore`, `DataServerPlugin` lifecycle & driver error sanitization, `build_dataset_ticket`, and Layer 1/2 `FakeConnection` / `InMemorySQLiteConnection` |
| `webcompy-data-connectors` | Zero-driver-dependency universal server adapters: PEP 249 `DBAPIConnection` (`DBAPIConnectionProto`/`DBAPICursorProto`, `factory` or pool `borrow`, bounded `ThreadPoolExecutor` off-loop execution, transparent SQL/param passthrough, commit/rollback, `fetchmany` streaming, duck-typed Arrow IPC `ArrowTableBytes` with lazy `pyarrow`), stdlib `SQLiteConnection` preset, and generic `AsyncClientConnection[TClient]` (`open_fn`, `close_fn`, `healthcheck_fn`, `request_scope_fn`) |
| `package-topology` | Six-package uv workspace layout (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, `webcompy-data-server`) with zero third-party DB driver dependencies and optional `arrow` extra on `webcompy-data-server` |
| `meta-package-extras` | Optional installation extras on `webcompy` (`server`, `cli`, `testing`, `data`, `data-server`, `full`) in lockstep with core |
