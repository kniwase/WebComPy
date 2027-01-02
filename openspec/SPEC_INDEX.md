# WebComPy Specification Index

`openspec/specs/` is the single source of truth for WebComPy requirements and API naming. Always start with `openspec/specs/architecture-invariants/spec.md`, then consult the tables below for subsystem specs and invariants.

## Framework Invariants

These are rules that apply across the entire codebase. Violations are 🔴 Must Fix.
The authoritative requirements live in the owning specs — see the File → Spec Mapping
table below and the `.agents/skills/webcompy-review/SKILL.md` invariant headings for
the per-area reference.

- **Dual Environment** — `architecture-invariants/spec.md`
- **No New Globals** — `architecture-invariants/spec.md`, `di-injection/spec.md`
- **RenderContext Isolation** — `render-context/spec.md`, `render-context-invariants/spec.md`
- **Reactive Contracts** — `reactive/spec.md`, `reactive-invariants/spec.md`, `effect/spec.md`
- **Element Signal Ownership** — `elements/spec.md`, `reactive/spec.md`
- **Event Handler Leaks** — `elements/spec.md`
- **Readonly Signal & Event Source Lifecycle** — `readonly-signal/spec.md`
- **Realtime Connection Lifecycle** — `sse-composable/spec.md`, `websocket-composable/spec.md`, `sse-parser/spec.md`
- **FetchPort Streaming Contract** — `port-abstraction/spec.md`
- **Fetch/RPC Middleware Ordering and Delegation** — `fetch-middleware/spec.md`, `rpc-middleware/spec.md`
- **Realtime Type Allowlist Decoding** — `typed-realtime/spec.md`
- **Error Handling** — `error-handling/spec.md`
- **Lifecycle Ordering** — `components/spec.md`, `async-rendering/spec.md`, `async-rendering-invariants/spec.md`
- **Async Rendering Pipeline** — `async-rendering/spec.md`
- **Async Signal Callback Execution** — `async-rendering/spec.md`
- **No Bare Asyncio Scheduling** — `async-scheduler/spec.md`, `async-scheduler-invariants/spec.md`
- **Async Dynamic Element Refresh** — `async-rendering/spec.md`
- **Hydration Guard** — `async-rendering/spec.md`, `hydration-data-transfer/spec.md`
- **Node Cache Strict is-None Check** — `async-rendering-invariants/spec.md`, `async-rendering/spec.md`
- **Browser Test Tier Importability** — `browser-test-harness/spec.md`
- **DI Scope Rules** — `di-injection/spec.md`, `render-context-invariants/spec.md`
- **Hydration** — `hydration-data-transfer/spec.md`, `elements/spec.md`, `async-rendering/spec.md`
- **Hydration Adopt & Render** — `elements/spec.md`, `async-rendering/spec.md`, `teleport/spec.md`
- **Hydration Mismatch Diagnostics** — `elements/spec.md`, `async-rendering/spec.md`
- **Scheduler Render-Task Scoping** — `async-scheduler/spec.md`
- **Hydration Text-Node Normalization** — `elements/spec.md`
- **Hybrid Static-Subtree Lazy Materialization & Patch Guard** — `elements/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md`, `virtual-dom/spec.md`, `code-block/spec.md`
- **Transfer Codec** — `transfer-codec/spec.md`
- **Metadata Type-Tag Decoding** — `typed-response/spec.md`, `typed-api-client/spec.md`
- **JSON-RPC Allowlist Decoding** — `json-rpc/spec.md`
- **RPC Contract Binding** — `rpc-contracts/spec.md`, `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`
- **RPC WebSocket Rejoin & Cursor Integrity** — `rpc-websocket/spec.md`, `json-rpc/spec.md`
- **Signal Value Transfer** — `signal-value-transfer/spec.md`
- **Payload Compression** — `payload-compression/spec.md`
- **ResourcePort** — `resource-port/spec.md`
- **RouterView Depth and Level Reuse** — `router/spec.md`
- **Router Dual API, Lazy Compilation & SubRouter** — `router/spec.md`, `router-hooks/spec.md`
- **Teleport Live DOM Anchoring, SSR Block Emission, Proxy-Safe Matching & Host Preservation** — `teleport/spec.md`
- **Custom Element Components** — `custom-element-components/spec.md`, `components/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`
- **UI Primitives Two-Layer Contract** — `ui-primitives/spec.md`
- **Overlay Instance Identity & Toggle Ownership** — `ui-overlay/spec.md`
- **Workbench & Data Exploration Components** — `ui-workbench-and-data/spec.md`, `ui-overlay/spec.md`, `webcompy-data-core/spec.md`, `file-io/spec.md`, `port-abstraction/spec.md`
- **Scientific & Rich-View Components** — `ui-science-and-rich-views/spec.md`, `ui-primitives/spec.md`, `file-io/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md`
- **Advanced Navigation & Input Controls** — `ui-advanced-controls/spec.md`, `ui-overlay/spec.md`, `ui-workbench-and-data/spec.md`, `ui-primitives/spec.md`, `port-abstraction/spec.md`
- **Streaming Chat UI Components** — `ui-chat-views/spec.md`, `ui-science-and-rich-views/spec.md`, `ui-primitives/spec.md`, `port-abstraction/spec.md`
- **Charts & Media Players** — `ui-charts-and-media/spec.md`, `port-abstraction/spec.md`, `elements/spec.md`, `ui-primitives/spec.md`, `file-io/spec.md`
- **Data Editor & Selection/Action Controls** — `ui-data-editor-and-selection/spec.md`, `ui-workbench-and-data/spec.md`, `ui-parameter-controls/spec.md`, `ui-overlay/spec.md`, `ui-primitives/spec.md`, `forms/spec.md`, `port-abstraction/spec.md`
- **Imperative UI Builder (`webcompy.flow`)** — `flow-ui/spec.md`, `flow-ui-invariants/spec.md`, `architecture-invariants/spec.md`
- **Form Control Binding & FormField Context Confinement** — `ui-form-controls/spec.md`
- **Parameter Controls & Clipboard Port** — `ui-parameter-controls/spec.md`, `ui-form-controls/spec.md`, `forms/spec.md`, `elements/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`
- **File Control Binding, User Activation & Dropzone Drag-Depth Contract** — `ui-file-controls/spec.md`, `ui-form-controls/spec.md`, `ui-primitives/spec.md`
- **Disclosure State & Panel Persistence** — `ui-disclosure/spec.md`, `ui-primitives/spec.md`
- **Standard Layout Stylesheet, Presets & Foundational UI Components** — `ui-design-system-layout/spec.md`, `design-tokens/spec.md`, `theme-system/spec.md`, `css-architecture-invariants/spec.md`, `app-config/spec.md`
- **Transition Sequence Contract** — `transition/spec.md`
- **FragmentElement** — `elements/spec.md`
- **Composable Usage** — `composables/spec.md`
- **Unified Component Styling & Critical CSS** — `component-styling/spec.md`, `component-styling-testing/spec.md`, `css-architecture-invariants/spec.md`, `ui-primitives/spec.md`, `code-block/spec.md`
- **Head VDOM** — `head-vdom/spec.md`, `app-styles/spec.md`, `plugin-script/spec.md`
- **Loading Screen DOM Contract** — `loading-screen/spec.md`
- **TypeScript Runtime Committed Bundles, Immutable Serving & Host Bridge** — `ts-runtime/spec.md`, `loading-screen/spec.md`, `prebuild/spec.md`, `release-process-invariants/spec.md`
- **PWA Worker Generation, Precache & Scope** — `pwa/spec.md`
- **I18n Cookie-Only Locale Parity** — `i18n/spec.md`
- **Theme & Design Token Contrast Parity** — `theme-system/spec.md`, `design-tokens/spec.md`, `demo-iframe-isolation/spec.md`, `app-styles/spec.md`
- **Testing Module** — `testing-module/spec.md`
- **Inspect CLI Independence** — `inspect-cli/spec.md`
- **Template Engine** — `template-engine/spec.md`
- **Markdown Port & Default Parser** — `template-engine/spec.md`, `markdown-conformance/spec.md`
- **GFM Conformance Harness** — `markdown-conformance/spec.md`
- **Markdown Pipeline (`render_markdown`)** — `template-engine/spec.md`, `markdown-document/spec.md`
- **MarkdownForElement** — `template-engine/spec.md`
- **Template Binder Control Flow** — `template-engine/spec.md`
- **Template Binder Component Tag Resolution** — `template-engine/spec.md`
- **Forms** — `forms/spec.md`
- **Dual-Run Eligibility Classification** — `browser-dualrun/spec.md`
- **Probe Authority, Non-COI Worker Messaging & Hard Gate** — `browser-probes/spec.md`
- **PyExec Harness Confinement** — `inspect-cli/spec.md`
- **Test Execution Paths & Protected-Test Governance** — `test-execution-paths-invariants/spec.md`
- **Docstring Coverage & OpenSpec Reference Ban** — `api-docstrings-invariants/spec.md`
- **LLM Documentation Freshness** — `docs-llms-txt/spec.md`
- **Docs Cross-Links, Demo Isolation & Content-Based E2E Selectors** — `docs-site-documents/spec.md`, `demo-iframe-isolation/spec.md`, `docs-e2e/spec.md`
- **Emscripten, Browser Main, Worker, and Server Runtime Separation** — `browser-api/spec.md`, `render-context/spec.md`, `prebuild/spec.md`, `async-rendering/spec.md`
- **Web Workers Transport, Transferable Framing & Pooled Executor** — `web-workers/spec.md`, `transfer-codec/spec.md`, `di-injection/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `rpc-contracts/spec.md`, `testing-module/spec.md`, `cli/spec.md`, `prebuild/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `pwa/spec.md`
- **Prebuild O(1) Cold-Start & Asset Offload** — `prebuild/spec.md`, `app-config/spec.md`
- **Lazy Top-Level Imports & On-Demand Browser Proxy/Ports** — `architecture-invariants/spec.md`, `browser-api/spec.md`, `port-provisioning/spec.md`
- **Zero-Micropip Archive, Worker Isolation & Preload Contracts** — `wheel-builder/spec.md`, `cli/spec.md`, `ts-runtime/spec.md`, `prebuild/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `demo-iframe-isolation/spec.md`
- **Per-Worker Dependency Isolation & Precache Gating** — `cli/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `prebuild/spec.md`, `pwa/spec.md`, `app-config/spec.md`, `web-workers/spec.md`
- **External Worker Package Isolation & Static AST Validation** — `app-config/spec.md`, `dependency-resolver/spec.md`, `lockfile/spec.md`, `cli/spec.md`, `web-workers/spec.md`
- **Server RPC DI/Plugin Confinement & Self-Site SSR Forwarding** — `json-rpc/spec.md`, `rpc-middleware/spec.md`, `plugin-system/spec.md`, `di-injection/spec.md`, `server-fetch-asgi/spec.md`, `app-config/spec.md`
- **Subscription Partition Fail-Closed Isolation** — `rpc-contracts/spec.md`, `rpc-websocket/spec.md`, `json-rpc/spec.md`, `rpc-middleware/spec.md`
- **CLI Secret File Fail-Closed Guard** — `cli/spec.md`, `wheel-builder/spec.md`, `app-config/spec.md`
- **Release Intent Gate** — `release-process-invariants/spec.md`
- **File I/O & Blob URL Lifecycle** — `file-io/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`
- **IndexedDB Binary Storage & Coalesced Persistence** — `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`
- **WCPB Content Negotiation, SSR Bake Exclusion, & Binary Stream Backpressure** — `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-websocket/spec.md`, `rpc-middleware/spec.md`, `hydration-data-transfer/spec.md`, `port-abstraction/spec.md`, `fetch-middleware/spec.md`, `web-workers/spec.md`
- **Data Contracts, Root `shared=True` Worker Pinning, Read-Only SQLite Guard, & Leaf-Worker DAG** — `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md`, `web-workers/spec.md`, `indexed-db-storage/spec.md`, `package-topology-invariants/spec.md`
- **Data Server Pure Glue, 3-Tier Config, `SecretValue`/Error Sanitization, Fail-Closed User Cache, PEP 249 Off-Loop Passthrough, & Browser-Bundle Exclusion** — `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `dependency-resolver/spec.md`, `package-topology-invariants/spec.md`, `release-process-invariants/spec.md`
- **Single-File HTML Isolation & Strict CSP Separation** — `single-file-html-output/spec.md`, `ts-runtime/spec.md`, `ssg-via-ssr/spec.md`
- **Reactive View Fast Path, Caching, Closure Reconstruction & Probe Ownership** — `reactive-view/spec.md`, `reactive-view-invariants/spec.md`

## File → Spec Mapping

When modifying code, read the relevant specs from `openspec/specs/`:

| Changed files | Specs to read |
|---|---|
| `webcompy/__init__.py` | `architecture-invariants/spec.md` |
| `webcompy/signal/` | `reactive/spec.md`, `effect/spec.md`, `signal-value-transfer/spec.md`, `error-handling/spec.md` |
| `webcompy/signal/_readonly.py` | `readonly-signal/spec.md`, `reactive/spec.md` |
| `webcompy/events/` | `readonly-signal/spec.md` |
| `webcompy/files/` | `file-io/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `readonly-signal/spec.md` |
| `webcompy/storage/` | `composables/spec.md`, `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md` |
| `webcompy/ui/_adapters.py` | `ui-workbench-and-data/spec.md`, `ui-charts-and-media/spec.md`, `ui-data-editor-and-selection/spec.md`, `ui-science-and-rich-views/spec.md`, `flow-ui/spec.md` |
| `webcompy/ui/_styles/` | `css-architecture-invariants/spec.md`, `component-styling/spec.md`, `design-tokens/spec.md`, `markdown-document/spec.md`, `ui-overlay/spec.md`, `code-block/spec.md`, `ui-design-system-layout/spec.md`, `ui-parameter-controls/spec.md`, `ui-science-and-rich-views/spec.md`, `ui-advanced-controls/spec.md`, `ui-chat-views/spec.md`, `ui-charts-and-media/spec.md`, `ui-data-editor-and-selection/spec.md` |
| `webcompy/css/` | `component-styling/spec.md`, `component-styling-testing/spec.md`, `css-architecture-invariants/spec.md` |
| `webcompy/ui/theme/` | `theme-system/spec.md`, `design-tokens/spec.md`, `app-styles/spec.md`, `app-config/spec.md` |
| `webcompy/ui/tokens/` | `design-tokens/spec.md`, `ui-design-system-layout/spec.md` |
| `webcompy/ui/headless/`, `webcompy/ui/components/` | `ui-primitives/spec.md`, `component-styling/spec.md` |
| `webcompy/ui/headless/_overlay_utils.py`, `webcompy/ui/headless/_modal.py`, `_drawer.py`, `_dropdown.py`, `_toast.py`, `_tooltip.py`, `_popover.py`, `webcompy/ui/components/_modal.py`, `_drawer.py`, `_dropdown.py`, `_toast.py`, `_tooltip.py`, `_popover.py`, `webcompy/ui/composables/_toast.py` | `ui-overlay/spec.md`, `ui-primitives/spec.md` |
| `webcompy/ui/headless/_split_pane.py`, `_data_table.py`, `_pagination.py`, `_stat.py`, `_key_value.py`, `_empty_state.py`, `_chip.py`, `webcompy/ui/components/_split_pane.py`, `_data_table.py`, `_pagination.py`, `_stat.py`, `_key_value.py`, `_empty_state.py`, `_chip.py` | `ui-workbench-and-data/spec.md`, `ui-primitives/spec.md`, `webcompy-data-core/spec.md`, `file-io/spec.md`, `port-abstraction/spec.md` |
| `webcompy/ui/math/`, `webcompy/ui/headless/_figure.py`, `_math.py`, `_markdown.py`, `_markdown_sanitize.py`, `_json_viewer.py`, `_status_box.py`, `webcompy/ui/components/_figure.py`, `_math.py`, `_markdown.py`, `_json_viewer.py`, `_status_box.py` | `ui-science-and-rich-views/spec.md`, `ui-primitives/spec.md`, `file-io/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md`, `di-injection/spec.md` |
| `webcompy/ui/headless/_url_utils.py`, `_combobox.py`, `_range_slider.py`, `_tree_view.py`, `_breadcrumb.py`, `_stepper.py`, `_code_input.py`, `webcompy/ui/components/_combobox.py`, `_range_slider.py`, `_tree_view.py`, `_breadcrumb.py`, `_stepper.py`, `_code_input.py` | `ui-advanced-controls/spec.md`, `ui-overlay/spec.md`, `ui-workbench-and-data/spec.md`, `ui-primitives/spec.md`, `port-abstraction/spec.md`, `ui-charts-and-media/spec.md`, `ui-data-editor-and-selection/spec.md` |
| `webcompy/ui/headless/_chat_message.py`, `_chat_input.py`, `_chat_thread.py`, `webcompy/ui/components/_chat_message.py`, `_chat_input.py`, `_chat_thread.py` | `ui-chat-views/spec.md`, `ui-science-and-rich-views/spec.md`, `ui-primitives/spec.md`, `port-abstraction/spec.md` |
| `webcompy/ui/headless/_chart_utils.py`, `_line_chart.py`, `_bar_chart.py`, `_area_chart.py`, `_scatter_chart.py`, `_media_utils.py`, `_audio_player.py`, `_video_player.py`, `webcompy/ui/components/_line_chart.py`, `_bar_chart.py`, `_area_chart.py`, `_scatter_chart.py`, `_audio_player.py`, `_video_player.py` | `ui-charts-and-media/spec.md`, `ui-primitives/spec.md`, `port-abstraction/spec.md`, `elements/spec.md`, `file-io/spec.md` |
| `webcompy/ui/headless/_input.py`, `_textarea.py`, `_select.py`, `_checkbox.py`, `_switch.py`, `_radio.py`, `_form_field.py`, `_form_field_context.py`, `_form_utils.py`, `webcompy/ui/components/_input.py`, `_textarea.py`, `_select.py`, `_checkbox.py`, `_switch.py`, `_radio.py`, `_form_field.py` | `ui-form-controls/spec.md`, `ui-primitives/spec.md`, `forms/spec.md`, `elements/spec.md` |
| `webcompy/ui/headless/_slider.py`, `_select_slider.py`, `_number_input.py`, `_segmented_control.py`, `_date_input.py`, `_date_range_input.py`, `_color_input.py`, `_parameter_form.py`, `_copy_button.py`, `_download_button.py`, `webcompy/ui/components/_slider.py`, `_select_slider.py`, `_number_input.py`, `_segmented_control.py`, `_date_input.py`, `_date_range_input.py`, `_color_input.py`, `_parameter_form.py`, `_copy_button.py`, `_download_button.py` | `ui-parameter-controls/spec.md`, `ui-form-controls/spec.md`, `ui-primitives/spec.md`, `forms/spec.md`, `elements/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md` |
| `webcompy/ui/headless/_data_editor.py`, `_pills.py`, `_temporal_utils.py`, `_time_input.py`, `_date_time_input.py`, `_feedback.py`, `_link_button.py`, `_menu_button.py`, `webcompy/ui/components/_data_editor.py`, `_pills.py`, `_time_input.py`, `_date_time_input.py`, `_feedback.py`, `_link_button.py`, `_menu_button.py` | `ui-data-editor-and-selection/spec.md`, `ui-workbench-and-data/spec.md`, `ui-parameter-controls/spec.md`, `ui-overlay/spec.md`, `ui-primitives/spec.md`, `forms/spec.md`, `port-abstraction/spec.md` |
| `webcompy/ui/composables/_id.py`, `_outside_click.py`, `_focus_trap.py`, `_media_query.py`, `_theme.py` | `ui-composables/spec.md`, `port-abstraction/spec.md`, `theme-system/spec.md` |
| `webcompy/ui/headless/_file_utils.py`, `_file_input.py`, `_file_dropzone.py`, `webcompy/ui/components/_file_input.py`, `_file_dropzone.py` | `ui-file-controls/spec.md`, `ui-form-controls/spec.md`, `ui-primitives/spec.md`, `file-io/spec.md`, `forms/spec.md` |
| `webcompy/ui/headless/_dom_id.py`, `_tabs.py`, `_collapse.py`, `_accordion.py`, `_alert.py`, `_progress.py`, `_badge.py`, `_skeleton.py`, `_card.py`, `webcompy/ui/components/_tabs.py`, `_collapse.py`, `_accordion.py`, `_alert.py`, `_progress.py`, `_badge.py`, `_skeleton.py`, `_card.py`, `webcompy/ui/_styles/primitives.css` | `ui-disclosure/spec.md`, `ui-primitives/spec.md`, `transition/spec.md` |
| `webcompy/ui/headless/_app_shell.py`, `_sidebar.py`, `_container.py`, `_stack.py`, `_grid.py`, `_divider.py`, `_heading.py`, `_text.py`, `_code.py`, `_kbd.py`, `_avatar.py`, `_button.py`, `_icon_button.py`, `_button_group.py`, `_theme_switch.py`, `webcompy/ui/components/_app_shell.py`, `_sidebar.py`, `_container.py`, `_stack.py`, `_grid.py`, `_divider.py`, `_heading.py`, `_text.py`, `_code.py`, `_kbd.py`, `_avatar.py`, `_button.py`, `_icon_button.py`, `_button_group.py`, `_theme_switch.py`, `webcompy/ui/_styles/layout.css` | `ui-design-system-layout/spec.md`, `ui-primitives/spec.md`, `css-architecture-invariants/spec.md`, `theme-system/spec.md` |
| `webcompy/ui/code_block/` | `code-block/spec.md`, `syntax-highlight-lexers/spec.md`, `component-styling/spec.md` |
| `webcompy/flow/` | `flow-ui/spec.md`, `flow-ui-invariants/spec.md`, `ui-parameter-controls/spec.md`, `ui-data-editor-and-selection/spec.md` |
| `webcompy/template/`, `webcompy/template/_expression.py` | `template-engine/spec.md`, `markdown-document/spec.md` |
| `webcompy/template/_markdown_default.py` | `template-engine/spec.md`, `markdown-conformance/spec.md` |
| `webcompy/template/_markdown_for.py` | `template-engine/spec.md` |
| `tests/conformance/` | `markdown-conformance/spec.md`, `template-engine/spec.md`, `test-execution-paths-invariants/spec.md` |
| `webcompy/components/` | `components/spec.md`, `composables/spec.md`, `async-rendering/spec.md`, `component-styling/spec.md`, `async-component-setup/spec.md`, `signal-value-transfer/spec.md`, `typed-api-client/spec.md`, `error-handling/spec.md`, `custom-element-components/spec.md` |
| `webcompy/app/` | `app/spec.md`, `app-lifecycle/spec.md`, `app-config/spec.md`, `render-context/spec.md`, `port-provisioning/spec.md`, `component-styling/spec.md`, `async-rendering/spec.md`, `app-styles/spec.md`, `head-vdom/spec.md`, `plugin-script/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `loading-screen/spec.md`, `theme-system/spec.md` |
| `webcompy/elements/` | `elements/spec.md`, `list-reconciliation/spec.md`, `head-vdom/spec.md`, `async-rendering/spec.md`, `client-only/spec.md`, `suspense/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `app-styles/spec.md`, `plugin-script/spec.md`, `port-abstraction/spec.md` |
| `webcompy/elements/_dsl.py` | `html-dsl/spec.md`, `elements/spec.md` |
| `webcompy/elements/_tags.py` | `html-dsl/spec.md`, `elements/spec.md` |
| `webcompy/elements/_tags.pyi` | `html-dsl/spec.md`, `elements/spec.md` |
| `webcompy/elements/raw/` | `elements/spec.md`, `html-dsl/spec.md` |
| `webcompy/reactive_view/` | `reactive-view/spec.md`, `reactive-view-invariants/spec.md`, `elements/spec.md`, `reactive/spec.md` |
| `webcompy/elements/types/_refference.py` | `elements/spec.md`, `port-abstraction/spec.md` |
| `webcompy/elements/types/_static.py` | `elements/spec.md`, `template-engine/spec.md`, `port-abstraction/spec.md` |
| `webcompy/elements/_bind.py` | `elements/spec.md` |
| `webcompy/elements/types/_error_boundary.py` | `error-handling/spec.md` |
| `webcompy/elements/types/_suspense.py` | `suspense/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md` |
| `webcompy/elements/types/_dynamic.py` | `async-scheduler/spec.md`, `async-rendering/spec.md`, `browser-api/spec.md`, `elements/spec.md` |
| `webcompy/elements/types/_fragment.py` | `elements/spec.md` |
| `webcompy/elements/types/_switch.py` | `elements/spec.md`, `async-rendering/spec.md` |
| `webcompy/elements/types/_teleport.py` | `teleport/spec.md`, `elements/spec.md`, `async-rendering/spec.md` |
| `webcompy/elements/types/_transition.py`, `webcompy/ports/_transition.py`, `webcompy/ports/_browser/_transition.py`, `webcompy/ports/_media_query.py`, `webcompy/ports/_browser/_media_query.py`, `webcompy_server/ports/_media_query.py`, `webcompy_server/ports/_transition.py` | `transition/spec.md`, `port-abstraction/spec.md`, `ui-composables/spec.md` |
| `webcompy/forms/` | `forms/spec.md` |
| `webcompy/i18n/` | `i18n/spec.md`, `di-injection/spec.md`, `port-abstraction/spec.md`, `reactive/spec.md`, `template-engine/spec.md` |
| `webcompy/hydration/` | `hydration-data-transfer/spec.md`, `transfer-codec/spec.md`, `signal-value-transfer/spec.md`, `payload-compression/spec.md`, `typed-api-client/spec.md`, `typed-response/spec.md`, `async-rendering/spec.md` |
| `webcompy/router/` | `router/spec.md`, `router-hooks/spec.md`, `router-testing/spec.md`, `component-styling/spec.md`, `error-handling/spec.md`, `prebuild/spec.md` |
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
| `webcompy/worker/` | `web-workers/spec.md`, `di-injection/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `rpc-contracts/spec.md`, `browser-api/spec.md`, `async-scheduler/spec.md`, `transfer-codec/spec.md` |
| `webcompy/ports/_browser/` | `browser-api/spec.md`, `custom-element-components/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy/ports/_event_source.py`, `webcompy/ports/_browser/_event_source.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `sse-composable/spec.md` |
| `webcompy/ports/_websocket.py`, `webcompy/ports/_browser/_websocket.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `websocket-composable/spec.md` |
| `webcompy/ports/_worker.py`, `webcompy/ports/_browser/_worker.py`, `webcompy_server/ports/_worker.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `web-workers/spec.md`, `browser-probes/spec.md` |
| `webcompy/ports/_storage.py`, `webcompy/ports/_browser/_storage.py`, `webcompy_server/ports/_storage.py` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `composables/spec.md`, `app-styles/spec.md`, `single-file-html-output/spec.md` |
| `webcompy/ports/_indexed_db.py`, `webcompy/ports/_browser/_indexed_db.py`, `webcompy_server/ports/_indexed_db.py` | `indexed-db-storage/spec.md`, `port-abstraction/spec.md`, `port-provisioning/spec.md`, `browser-probes/spec.md` |
| `webcompy/ports/` | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `async-scheduler/spec.md`, `scroll-restoration/spec.md`, `transition/spec.md`, `custom-element-components/spec.md`, `fetch-middleware/spec.md`, `composables/spec.md`, `architecture-invariants/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy/ports/_markdown.py` | `port-abstraction/spec.md` |
| `webcompy/ports/_resource.py`, `webcompy/ports/_browser/_resource.py`, `webcompy_server/ports/_resource.py` | `resource-port/spec.md`, `browser-api/spec.md`, `port-provisioning/spec.md` |
| `webcompy/ports/_clipboard.py`, `webcompy/ports/_browser/_clipboard.py`, `webcompy_server/ports/_clipboard.py`, `webcompy/ports/_keys.py` (`CLIPBOARD_PORT_KEY`) | `port-abstraction/spec.md`, `port-provisioning/spec.md`, `ui-parameter-controls/spec.md` |
| `webcompy_server/ports/` | `virtual-dom/spec.md`, `port-abstraction/spec.md`, `server-fetch-asgi/spec.md`, `asgi-embed/spec.md`, `async-scheduler/spec.md`, `custom-element-components/spec.md`, `port-provisioning/spec.md`, `indexed-db-storage/spec.md` |
| `webcompy_server/__init__.py` | `asgi-embed/spec.md`, `server-fetch-asgi/spec.md`, `prebuild/spec.md`, `resource-port/spec.md`, `plugin-system/spec.md`, `rpc-middleware/spec.md` |
| `webcompy_server/_plugin.py` | `plugin-system/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/_static_route.py`, `webcompy_server/_prebuild.py`, `webcompy_server/_asgi.py` | `prebuild/spec.md`, `asgi-embed/spec.md`, `cli/spec.md`, `ssg-via-ssr/spec.md`, `server-fetch-asgi/spec.md`, `pwa/spec.md`, `app-config/spec.md`, `web-workers/spec.md`, `plugin-system/spec.md`, `ts-runtime/spec.md` |
| `runtime/`, `webcompy_server/_runtime/` | `ts-runtime/spec.md`, `loading-screen/spec.md`, `release-process-invariants/spec.md`, `single-file-html-output/spec.md` |
| `webcompy_server/_runtime_assets.py` | `ts-runtime/spec.md`, `prebuild/spec.md`, `pwa/spec.md`, `cli/spec.md` |
| `webcompy_server/_context.py`, `webcompy_server/_html.py`, `webcompy_server/_teleport_emission.py` | `teleport/spec.md`, `virtual-dom/spec.md`, `elements/spec.md`, `async-scheduler/spec.md`, `app-lifecycle/spec.md`, `loading-screen/spec.md`, `pwa/spec.md`, `cli/spec.md`, `prebuild/spec.md`, `resource-port/spec.md`, `css-architecture-invariants/spec.md`, `component-styling/spec.md`, `head-vdom/spec.md`, `plugin-script/spec.md`, `plugin-system/spec.md`, `ts-runtime/spec.md`, `web-workers/spec.md`, `server-fetch-asgi/spec.md`, `single-file-html-output/spec.md` |
| `webcompy_server/contrib/` | `typed-response/spec.md`, `plugin-system/spec.md` |
| `webcompy_server/rpc/` | `json-rpc/spec.md`, `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_dispatcher.py` | `json-rpc/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_streams.py` | `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy_server/rpc/_ws_endpoint.py`, `webcompy_server/rpc/_subscriptions.py` | `rpc-websocket/spec.md`, `rpc-streaming/spec.md`, `rpc-middleware/spec.md`, `di-injection/spec.md` |
| `webcompy/plugin/` | `plugin-system/spec.md`, `plugin-script/spec.md`, `fetch-middleware/spec.md`, `rpc-middleware/spec.md` |
| `webcompy/di/` | `di-injection/spec.md`, `dependency-resolver/spec.md` |
| `webcompy/ajax/`, `webcompy/aio/` | `async/spec.md`, `async-rendering/spec.md`, `browser-api/spec.md`, `async-scheduler/spec.md`, `port-provisioning/spec.md`, `typed-api-client/spec.md`, `typed-response/spec.md`, `signal-stream/spec.md`, `fetch-middleware/spec.md` |
| `webcompy/realtime/` | `sse-composable/spec.md`, `websocket-composable/spec.md`, `signal-stream/spec.md`, `typed-realtime/spec.md`, `reactive/spec.md`, `di-injection/spec.md` |
| `webcompy/realtime/_typed.py` | `typed-realtime/spec.md`, `typed-response/spec.md`, `typed-api-client/spec.md` |
| `webcompy/ajax/_serde.py` | `typed-api-client/spec.md`, `typed-response/spec.md` |
| `webcompy/ajax/_sse.py` | `sse-parser/spec.md` |
| `webcompy/ports/_fetch.py`, `webcompy/ports/_browser/_fetch.py` | `port-abstraction/spec.md` |
| `webcompy_server/ports/_fetch.py` | `port-abstraction/spec.md`, `server-fetch-asgi/spec.md` |
| `webcompy_cli/` | `cli/spec.md`, `app-config/spec.md`, `ts-runtime/spec.md`, `wheel-builder/spec.md`, `prebuild/spec.md`, `project-config/spec.md`, `inspect-cli/spec.md`, `ssg-via-ssr/spec.md`, `asgi-embed/spec.md`, `async-scheduler/spec.md`, `error-handling/spec.md`, `json-rpc/spec.md`, `loading-screen/spec.md`, `pwa/spec.md`, `web-workers/spec.md`, `lockfile/spec.md`, `dependency-resolver/spec.md`, `single-file-html-output/spec.md` |
| `webcompy_cli/_init_project.py`, `webcompy_cli/_init_scaffold.py`, `webcompy_cli/_init_prompt.py` | `cli/spec.md` |
| `webcompy_cli/_script_runner.py` | `cli/spec.md`, `single-file-html-output/spec.md` |
| `webcompy_cli/_secret_guard.py` | `cli/spec.md`, `wheel-builder/spec.md`, `app-config/spec.md` |
| `webcompy_cli/_wheel_builder.py` | `wheel-builder/spec.md` |
| `webcompy_cli/_lockfile_sync.py`, `webcompy_cli/_lock.py` | `lockfile/spec.md`, `dependency-resolver/spec.md`, `app-config/spec.md`, `cli/spec.md`, `ts-runtime/spec.md` |
| `webcompy_cli/_workers.py` | `cli/spec.md`, `web-workers/spec.md`, `ssg-via-ssr/spec.md`, `app-config/spec.md` |
| `webcompy_cli/_prebuild.py`, `webcompy_cli/_output.py`, `webcompy_cli/_css_assets.py` | `prebuild/spec.md`, `cli/spec.md`, `ssg-via-ssr/spec.md`, `asgi-embed/spec.md`, `app-config/spec.md`, `project-config/spec.md`, `pwa/spec.md`, `web-workers/spec.md`, `ts-runtime/spec.md` |
| `webcompy_testing/`, `webcompy_testing/_worker.py`, `webcompy_testing/_rpc.py` | `testing-module/spec.md`, `testing-module-testing/spec.md`, `web-workers/spec.md`, `async-scheduler/spec.md`, `custom-element-components/spec.md`, `json-rpc/spec.md` |
| `webcompy/data/` | `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md`, `web-workers/spec.md`, `indexed-db-storage/spec.md`, `package-topology-invariants/spec.md` |
| `webcompy_server/data/` | `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `package-topology-invariants/spec.md`, `release-process-invariants/spec.md`, `plugin-system/spec.md`, `json-rpc/spec.md` |
| `tests/acceptance/`, `tests/invariants/`, `tests/unit/`, `tests/conformance/`, `e2e/` | `test-execution-paths-invariants/spec.md`, `e2e-testing/spec.md`, `markdown-document/spec.md` |
| `tests/browser/`, `webcompy_testing/browser_runner/` | `browser-test-harness/spec.md`, `test-execution-paths-invariants/spec.md` |
| `webcompy_cli/_browser_test_harness.py` | `browser-test-harness/spec.md`, `cli/spec.md`, `ts-runtime/spec.md`, `web-workers/spec.md` |
| `webcompy_cli/_browser_probes.py`, `webcompy_cli/_dualrun_pytest_plugin.py`, `tests/.dualrun/` | `browser-dualrun/spec.md`, `browser-probes/spec.md` |
| `webcompy_cli/_version_sweep.py`, `scripts/run-browser-version-sweep.sh` | `browser-probes/spec.md` |
| `webcompy_cli/_inspect_pyexec.py`, `webcompy_testing/browser_runner/` (evaluate) | `inspect-cli/spec.md`, `browser-test-harness/spec.md` |
| `tests/browser/probes/` | `browser-probes/spec.md`, `browser-test-harness/spec.md` |
| `docs_app/` | `docs-site-documents/spec.md`, `docs-api-reference/spec.md`, `docs-llms-txt/spec.md`, `docs-e2e/spec.md`, `demo-iframe-isolation/spec.md`, `loading-screen/spec.md`, `release-process-invariants/spec.md` |
| `docs_app/static/_demos/` | `demo-iframe-isolation/spec.md`, `docs-site-documents/spec.md`, `theme-system/spec.md`, `design-tokens/spec.md`, `web-workers/spec.md`, `webcompy-data-core/spec.md`, `webcompy-data-local-sync/spec.md` |
| `templates/` | `docs-site-documents/spec.md`, `webcompy-data-server-core/spec.md`, `webcompy-data-connectors/spec.md`, `cli/spec.md` |
| `e2e/docs/` | `docs-e2e/spec.md`, `demo-iframe-isolation/spec.md`, `test-execution-paths-invariants/spec.md` |
| `.github/workflows/`, `scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`, `CHANGELOG.md` | `release-process-invariants/spec.md` |
| `scripts/audit_specs.py`, `scripts/check_protected_tests.py`, `tests/.trace-baseline.json` | `test-execution-paths-invariants/spec.md` |
| `scripts/check_mutation_floors.py`, `scripts/run-mutmut.sh`, `scripts/mutation_floors.json`, `.github/workflows/mutation-nightly.yml` | `test-execution-paths-invariants/spec.md` |
| `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `[tool.pydoclint]` in `pyproject.toml` | `api-docstrings-invariants/spec.md`, `docs-api-reference/spec.md` |
| `scripts/generate_api_reference.py` | `docs-api-reference/spec.md` |
| `scripts/check_llms_docs.py` | `docs-llms-txt/spec.md` |
| other directories (`exception/`, `utils/`, `logging.py`) | `architecture-invariants/spec.md`, `browser-api/spec.md`, `prebuild/spec.md` |

Always start with `openspec/specs/architecture-invariants/spec.md`.

## Current Specs

| Spec | Description |
|---|---|
| `architecture-invariants` | Permanent dual-environment invariants: dual-environment model, PEP 562 lazy top-level imports (incl. `webcompy.flow`), project structure, CLI workflows, `.zip` `files` / `.whl` `packages` delivery, hydration |
| `release-process-invariants` | Single permanent `main` + workflow-managed `release` pointer branch, lockstep PEP 440 versioning & internal pin tooling across all 6 published workspace distributions, strict changelog & Release Intent Gate, least-privilege DAG-ordered OIDC PyPI/tag pipeline, manual GitHub Releases, and dev docs banner + `noindex` variant |
| `reactive` | Reactive state primitives and change propagation |
| `reactive-testing` | Verification specification tracing every requirement in `reactive` to deterministic tier-3 pass criteria |
| `reactive-invariants` | Permanent epoch/dirty discipline and edge-active snapshot invariants |
| `effect` | Side-effecting functions with automatic reactive dependency tracking |
| `effect-testing` | Verification specification tracing every requirement in `effect` to deterministic tier-3 pass criteria |
| `components` | Component definition styles, props, slots, `cls` / `display=` styling hooks, critical CSS integration, lifecycle |
| `components-testing` | Verification specification tracing every requirement in `components` to deterministic tier-1/tier-2 pass criteria |
| `custom-element-components` | Named Light DOM custom elements (`BrowserCustomElementPort`): wrapper boundaries, multiple roots, document-connection hooks, observed attributes, non-`eval` registration (`Reflect.construct`), synchronous boot-conflict detection, hydration ordering |
| `custom-element-components-testing` | Verification specification tracing every requirement in `custom-element-components` to deterministic tier-1/tier-2 pass criteria |
| `composables` | Reusable stateful logic functions (`use_state`, `use_local_storage`, `use_session_storage`, etc.) backed by injectable `StoragePort` (`STORAGE_PORT_KEY`) for browser and worker contexts |
| `composables-testing` | Verification specification tracing every requirement in `composables` to deterministic tier-1/tier-2 pass criteria |
| `indexed-db-storage` | Asynchronous binary key-value persistence (`IndexedDBPort`, `StorageQuotaError`, `get_indexed_db_port`, `use_indexed_db`, `FakeIndexedDBPort`) across main thread, Compute Worker, SSR, and tests |
| `indexed-db-storage-testing` | Verification specification tracing every requirement in `indexed-db-storage` to deterministic pass criteria |
| `i18n` | Reactive internationalization core: DI-managed `I18nManager` with locale Signal and `use_i18n` controller, dot-path catalogs with `{param}` interpolation, CLDR plurals via a built-in table with pipe shorthand and opt-in Babel adapter, fallback chain, and cookie-only locale persistence with deterministic SSR/hydration parity |
| `i18n-testing` | Verification specification tracing every requirement in `i18n` to deterministic pass criteria |
| `template-engine` | HTML template parsing and variable interpolation that produces reactive WebComPy Element trees |
| `template-engine-testing` | Verification specification tracing every requirement in `template-engine` to deterministic tier-3 pass criteria |
| `markdown-document` | Markdown frontmatter parsing, `load_markdown_document` (with scrollable table wrapping and opt-in heading permalinks), TOC extraction (excluding anchor glyphs), opt-in `prose.css` typography preset and overflow containment |
| `markdown-document-testing` | Verification specification tracing every requirement in `markdown-document` to deterministic pass criteria |
| `markdown-conformance` | Byte-exact cmark-gfm compatibility of `DefaultMarkdownParser` HTML output, strict-xfail suite |
| `markdown-conformance-testing` | Verification specification tracing every requirement in `markdown-conformance` to deterministic pass criteria |
| `elements` | DOM element creation, reactive updates, conditional/list rendering, and `DomNodeRef.get_bounding_client_rect()` (`BoundingClientRect`) layout measurement |
| `elements-testing` | Verification specification tracing every requirement in `elements` to deterministic tier-1/tier-2 pass criteria |
| `html-dsl` | Expression-based Python HTML DSL (lowercase `webcompy.elements` factories), immutable call-and-subscript construction, void factories, rich reactive `cls`/`style`, directive keywords, child flattening, `slot()` helper, eager re-derivation, and static `.pyi` stubs (with dict-based factories isolated in lazy `webcompy.elements.raw`) |
| `html-dsl-testing` | Verification specification tracing every requirement in `html-dsl` to deterministic tier-1/tier-2 pass criteria |
| `reactive-view` | Opt-in block-scoped AST desugaring (`with reactive_view:`, `with reactive_view() as h:`, `@reactive_view`) compiling Python conditionals, comprehensions, and expressions into `SwitchElement`, `RepeatElement`, and owned `Computed` nodes |
| `reactive-view-testing` | Verification specification tracing every requirement in `reactive-view` to deterministic tier-1/tier-2/tier-3 pass criteria |
| `reactive-view-invariants` | Permanent zero-parse fast path, per-code-object cache with line tables, closure-cell reconstruction without globals writes, zero-dependency probe disposal, and single-owner computed invariants |
| `list-reconciliation` | Key-based reconciliation for efficient DOM reuse |
| `list-reconciliation-testing` | Verification specification tracing every requirement in `list-reconciliation` to deterministic tier-3 pass criteria |
| `error-handling` | `ErrorBoundary` element, error propagation walk, SSR-tolerant/SSG-fail-fast policy, RouterView implicit boundaries |
| `error-handling-testing` | Verification specification tracing every requirement in `error-handling` to deterministic tier-1 pass criteria |
| `forms` | Field wrapper, built-in validators, Form aggregation, `:bind` integration |
| `forms-testing` | Verification specification tracing every requirement in `forms` to deterministic pass criteria |
| `head-vdom` | Declarative head element management via `HeadElement` VDOM |
| `head-vdom-testing` | Verification specification tracing every requirement in `head-vdom` to deterministic pass criteria |
| `router` | Client-side routing, hash/history modes, path params, dual dictionary-table and decorator/imperative registration (`@page`, `add_page`, `add_lazy_page`, `include_router`, `@not_found`), `SubRouter` modular grouping, lazy compilation, RouterLink active state, hover/focus chain & resource preloading |
| `router-hooks` | Navigation lifecycle callbacks and verb-named registration methods (`add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`) |
| `router-hooks-testing` | Verification specification tracing every requirement in `router-hooks` to deterministic pass criteria |
| `router-testing` | Verification specification tracing `router` requirements (incl. decorator/`SubRouter`/lazy-compilation) to concrete boundary classes and pass criteria |
| `scroll-restoration` | Window scroll management across navigations (`BrowserScrollManager`): scroll-to-top on push, position restore on Back/Forward, `scrollRestoration="manual"`, config opt-out, post-render scheduling with bounded height-clamped retry |
| `scroll-restoration-testing` | Verification specification tracing every requirement in `scroll-restoration` to deterministic pass criteria |
| `app` | Application bootstrapping, hydration, head management |
| `app-testing` | Verification specification tracing every requirement in `app` to deterministic tier-1 pass criteria |
| `app-lifecycle` | App start/run/shutdown across browser and server entry points |
| `app-lifecycle-testing` | Verification specification tracing every requirement in `app-lifecycle` to deterministic tier-1 pass criteria |
| `app-config` | `WebComPyAppConfig`, `WebComPyBuildConfig`, `WebComPyServerConfig`, and `WorkerBuildConfig` dataclasses (browser vs server config separation) |
| `app-config-testing` | Verification specification tracing every requirement in `app-config` to deterministic tier-1 pass criteria |
| `project-config` | Single-file project configuration (`webcompy_config.py` with `WebComPyBuildConfig` and app module) |
| `project-config-testing` | Verification specification tracing every requirement in `project-config` to deterministic tier-1 pass criteria |
| `cli` | Dev server (with external worker reload watching), SSG, project scaffolding (emitting standard `webcompy.elements` / `RouterLink[...]` / `with reactive_view:` starter components), zero-`micropip` `.zip` `files` boot for zero-dep apps, `WorkerBuildConfig` / `WebComPyBuildConfig.workers` per-worker dependency and external package `.zip` isolation, static AST entrypoint validation, deterministic user Web Worker bootstrap generation/serving (`/_webcompy-worker/`, with built-in `"__webcompy_executor__"` handled directly by `worker-entry.js` `role="executor"`), `#wc-manifest` v2 emission, union local WASM resolution, prod/SSG static and UI CSS cache busting (`?v=<hash>`), aggregate resource version metadata and immutable versioned resource headers, and immutable archive (`.whl`/`.zip`)/WASM cache headers |
| `cli-testing` | Verification specification tracing every requirement in `cli` to deterministic pass criteria |
| `browser-api` | Browser, worker, and ContextVar-scoped live-client runtime detection (`IS_EMSCRIPTEN`, `IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, `IS_SERVER`, 3-value `ENVIRONMENT`, `is_live_client()`), worker-safe console logging and `aio_run` scheduling (with `AsyncSchedulerPort` delegation in live-client workers), and lazy `_PyodideBrowserModule` live `window` proxy abstraction |
| `browser-api-testing` | Verification specification tracing every requirement in `browser-api` to deterministic pass criteria |
| `render-context` | Request-scoped rendering state isolation (`RenderContext`, `BrowserRenderContext`, `ServerRenderContext`), per-context live-client state binding, disposal, and ContextVar signal graph fallbacks |
| `render-context-testing` | Verification specification tracing every requirement in `render-context` to deterministic tier-1 pass criteria |
| `render-context-invariants` | Permanent ContextVar unwind, module-level fallback save/restore, and per-context isolation invariants |
| `port-abstraction` | Typed, injectable port ABCs replacing monolithic `browser`, including `StoragePort`, `DOMPort.query_bounding_client_rect`, `TransitionPort` (`resolve_computed_style`), `MediaQueryPort` (`matches`/`subscribe` arbitrary queries), `ClipboardPort` (`CLIPBOARD_PORT_KEY`), `DownloadPort.trigger_download`, static-subtree bulk element creation hooks, worker peer-brokering hooks (`PeerChannelRequest`, `bridge_peer`), and worker-global network ports (`BrowserFetchPort` with single-pass `arrayBuffer()` & `ByteFetchStream`/`stream_bytes`; `BrowserWebSocketPort` with binary `bytes`/`Uint8Array` & `on_binary`; `BrowserEventSourcePort`) |
| `port-abstraction-testing` | Verification specification tracing every requirement in `port-abstraction` to deterministic pass criteria |
| `port-provisioning` | Subclass-polymorphic `_register_ports()` provisioning across `BrowserRenderContext` and `ServerRenderContext` with lazy `DIScope` callable factories for optional ports |
| `port-provisioning-testing` | Verification specification tracing every requirement in `port-provisioning` to deterministic pass criteria |
| `fetch-middleware` | Stackable `FetchMiddleware` chains around `FetchPort.fetch/stream/stream_bytes`: registries on DI, plugin hooks, `next(response=...)` interception (`Response`, `FetchStream`, `ByteFetchStream`) with hydration/blocked-path delegation, header-commit-time streaming resolution |
| `fetch-middleware-testing` | Verification specification tracing every requirement in `fetch-middleware` to deterministic pass criteria |
| `resource-port` | Async `ResourcePort` ABC + `ServerResourcePort`/`BrowserResourcePort` for app-package resource files, singleflight in-flight deduplication, and versioned `?v=<hash>` fetches (replaces legacy `load_asset`) |
| `resource-port-testing` | Verification specification tracing every requirement in `resource-port` to deterministic pass criteria |
| `virtual-dom` | Server-side virtual DOM tree for SSG and testing, CSS selector resolution over the virtual tree, and lazy static inner-HTML serialization/expansion |
| `virtual-dom-testing` | Verification specification tracing every requirement in `virtual-dom` to deterministic tier-1/tier-2 pass criteria |
| `async` | Async operations, HTTP client integration |
| `async-testing` | Verification specification tracing every requirement in `async` to deterministic pass criteria |
| `async-scheduler` | `AsyncSchedulerPort` task scheduling interface with render-task scoping (`schedule(coro, *, render=False)` / `await_pending(*, only_render=False)`); browser drain gates the hydration reveal while non-render tasks stay fire-and-forget |
| `async-scheduler-testing` | Verification specification tracing every requirement in `async-scheduler` to deterministic pass criteria |
| `async-scheduler-invariants` | Permanent no-bare-asyncio guardrail, allowlisted direct-creation sites, and render-flag recording invariants |
| `typed-api-client` | Schema-driven typed deserialization (`from_json`) and `response_type` typed requests on `HttpClient`, including validation strictness and container/scalar coercion |
| `typed-api-client-testing` | Verification specification tracing every requirement in `typed-api-client` to deterministic pass criteria |
| `typed-response` | Metadata-augmented responses: framework-neutral `encode_with_meta`, JSON Pointer type-tag maps, header (`X-WebComPy-Transfer-Meta`) and body (`__webcompy_transfer_meta__`) wire modes, `TypedJSONResponse` FastAPI contrib, and client-side metadata consumption layered on schema-driven coercion |
| `typed-response-testing` | Verification specification tracing every requirement in `typed-response` to deterministic pass criteria |
| `async-component-setup` | Async component definition support via two-phase initialization during `_render()` |
| `async-component-setup-testing` | Verification specification tracing every requirement in `async-component-setup` to deterministic pass criteria |
| `async-rendering` | Async rendering pipeline, async lifecycle hooks, sequential sibling rendering |
| `async-rendering-testing` | Verification specification tracing every requirement in `async-rendering` to deterministic pass criteria |
| `async-rendering-invariants` | Permanent strict identity node-cache guard invariant |
| `client-only` | ClientOnly element for browser-only rendering with optional SSR fallback |
| `client-only-testing` | Verification specification tracing every requirement in `client-only` to deterministic pass criteria |
| `di-injection` | Provide/inject pattern for scoped dependency resolution across components and worker RPC calls (`WorkerServer.di_scope` and per-call `AsyncExitStack`) |
| `di-injection-testing` | Verification specification tracing every requirement in `di-injection` to deterministic tier-1 pass criteria |
| `dependency-resolver` | Classification of main and per-worker app dependencies (including external worker `pyproject.toml` resolution, self/main/framework filtering, fail-closed rejection of server-only workspace packages `webcompy-server`, `webcompy-cli`, `webcompy-testing`, and AST-based worker `.zip` pruning of unreferenced `webcompy.ui`/`webcompy.flow`) for browser deployment |
| `dependency-resolver-testing` | Verification specification tracing every requirement in `dependency-resolver` to deterministic pass criteria |
| `e2e-testing` | Browser-based validation of WebComPy apps across serving modes (`prod`/`static`) |
| `docs-e2e` | E2E testing for `docs_app` pages (`docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, `docs-data`), role/text/class selectors without `data-testid`, console/traceback guards, zero user-registered workers on docs shell (`"__webcompy_executor__"` only), and interactive demo iframe + live Pyodide Web Worker showcase verification (including Matplotlib-in-Worker and Local SQLite & Parallel Analytics) |
| `docs-site-documents` | docs_app documentation section: category section model manifest (`Getting Started` / `Guides` two-track hub incl. `Web App Tutorial (Declarative)` & `Data App Tutorial (Flow UI)` / `Basic Usage` incl. `Reactive View` & `Flow UI` / `Advanced Usage` incl. Web Workers, `WorkerPoolExecutor`, `Programmatic & Low-Level Elements`, & `"Data & Databases"` / `Server & Tooling` incl. `InProcessWorkerPort`, `/_webcompy-worker/`, `Database Connections`, & `Deployment Templates` / `Examples` incl. `Local SQLite & Parallel Analytics` / `Migration` incl. Streamlit migration guide with interactive `webcompy.flow` demo / `API Reference`), standard `webcompy.elements` + `slot()` + `with reactive_view:` guide/demo conventions with Advanced `webcompy.elements.raw` split, manifest-driven routes and grouped scrollable dropdown, deduplicated layout CSS, inline `DocsRoot` skip-link styling, viewport-bounded sticky sidebar and TOC, Prev/Next paging, `resource_transfer="used"` payload minimization, Cloudflare Pages immutable `_headers`, client-side search, ARIA landmarks/controls/`404` recovery layout, copyable `CodeBlock` and heading permalinks, absolute-URL cross-link validation, current `@define_component()` example convention, and secret-guard-verified `templates/` blueprints |
| `docs-api-reference` | Generated-plus-authored `/documents/api/` reference skeletons (`scripts/_api_surface.py`, `scripts/generate_api_reference.py`, `--check` CI drift gate incl. `__all__` completeness checks for `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view`, full public API coverage across all four workspace packages incl. `/documents/api/data-packages` and `/documents/api/flow` (`webcompy.flow`), author-region preservation, and non-duplication with conceptual guides) |
| `docs-llms-txt` | LLM-readable documentation endpoints under `docs_app/` (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, URL-mirrored `.md` pages), canonical `webcompy.elements`/`webcompy.elements.raw`/`slot()`/`with reactive_view:` plus `webcompy.flow` idioms preamble coverage within byte budgets, discovery links across site/README/docstrings/metadata/CLI across all four workspace packages, CI sync validation (`scripts/check_llms_docs.py`), and `docs_app/llms_preamble.md` maintenance rules |
| `package-kind` | `PackageKind` enum for classifying browser dependencies |
| `package-kind-testing` | Verification specification tracing every requirement in `package-kind` to deterministic pass criteria |
| `lockfile` | Reproducible builds via `webcompy-lock.json` (`version = 3`, `pyodide_version` only, explicit migration error on `version = 2`, auto-regeneration on `version = 1`/legacy, 5 Pyodide core files in `runtime_assets`, optional `"workers"` section, external worker `pyproject.toml` sync comparison, and bidirectional validation) |
| `lockfile-testing` | Verification specification tracing every requirement in `lockfile` to deterministic pass criteria |
| `wheel-builder` | Deterministic single-pass PEP 427 Python wheel and zero-`.dist-info` content-hashed `.zip` archives (main and per-worker `worker_{slug}_deps-*.zip`) |
| `wheel-builder-testing` | Verification specification tracing every requirement in `wheel-builder` to deterministic pass criteria |
| `project-local-cache` | Per-app `.webcompy_modules/` cache for runtime assets |
| `project-local-cache-testing` | Verification specification tracing every requirement in `project-local-cache` to deterministic pass criteria |
| `plugin-system` | Extension mechanism via `WebComPyPlugin` base class |
| `plugin-system-testing` | Verification specification tracing every requirement in `plugin-system` to deterministic tier-1 pass criteria |
| `plugin-script` | Declarative loading of JavaScript resources, including synchronous pre-paint `<head>` scheduling before stylesheets |
| `plugin-script-testing` | Verification specification tracing every requirement in `plugin-script` to deterministic tier-1 pass criteria |
| `demo-iframe-isolation` | Isolated iframe Pyodide contexts for demos (supporting `.zip` framework inheritance via `config.files`, offline `basic_flow_ui` and `flow_tutorial/step{1..4}` Flow UI demos, isolated Pyodide Web Worker demos with only built-in `"__webcompy_executor__"` on the docs shell including Matplotlib-in-Worker, and the static-hostable Local SQLite & Parallel Analytics demo using `webcompy.data` from the inherited core `webcompy` archive + `_wc_executor.py`), parent theme sync, design-token contrast parity, component-scoped style boundaries, and responsive auto-sizing |
| `inspect-cli` | CLI tool for browser inspection of WebComPy apps |
| `inspect-cli-testing` | Verification specification tracing every requirement in `inspect-cli` to deterministic pass criteria |
| `json-rpc` | JSON-RPC 2.0 dispatcher, shared `WCPB` v1 binary sidecar codec (`_binary_codec`), content-negotiated HTTP binary/JSON transport (`application/vnd.webcompy.rpc-frame+bin`), transport-neutral core envelope/dispatch/stream-runner helpers (`webcompy.rpc._envelope`, `_dispatch`), procedure registry, metadata extension, allowlist type decoding, typed browser client |
| `json-rpc-testing` | Verification specification tracing every requirement in `json-rpc` to deterministic pass criteria |
| `rpc-middleware` | Stackable `RpcMiddleware` chains over HTTP RPC: typed args/headers context with batch/streaming metadata, immutable `Content-Type` force-back (JSON or WCPB), validated `next(response=...|stream=...)` synthesis through `_resolve_single` (supporting `FetchStream` and `ByteFetchStream`), registries on DI and plugin hooks |
| `rpc-middleware-testing` | Verification specification tracing every requirement in `rpc-middleware` to deterministic pass criteria |
| `rpc-contracts` | Declarative RPC contracts (`Procedure`/`StreamingProcedure`/`Subscription`/`RpcCall`/`batch`/`notify`/`RpcTransport`/`RpcHttpClient`/`bind`) with registration validation and transport dispatch |
| `rpc-contracts-testing` | Verification specification tracing every requirement in `rpc-contracts` to deterministic pass criteria |
| `rpc-streaming` | Finite, call-scoped streaming RPC responses: generator-function procedure registration with element-schema extraction, `RpcStream` typed async iterator with state and close semantics, HTTP SSE (`text/event-stream`), length-prefixed `WCPB` v1 binary HTTP streams (`application/vnd.webcompy.rpc-stream+bin` via `WcpbStreamDecoder`/`ByteFetchStream`), WebSocket transport, mid-stream error propagation, client cancellation, and SSR degradation to an empty finished stream |
| `rpc-streaming-testing` | Verification specification tracing every requirement in `rpc-streaming` to deterministic pass criteria |
| `rpc-websocket` | JSON-RPC 2.0 over WebSocket: WS dispatcher endpoint with adaptive text JSON / `WCPB` v1 binary framing and bounded `StreamCallHub` backpressure, `RpcWsClient`, subscription streams with cursors, rejoin/catch-up/`resync_required`, application-level heartbeat, `force_close` |
| `rpc-websocket-testing` | Verification specification tracing every requirement in `rpc-websocket` to deterministic pass criteria |
| `loading-screen` | Boot-time loading experience: presentation modes, interaction policies, staged progress, grace period and fade-out timing, dormant/wake-up treatment, stall watchdog, accessibility, custom-template toolkit contract |
| `loading-screen-testing` | Verification specification tracing every requirement in `loading-screen` to deterministic pass criteria |
| `ts-runtime` | TypeScript runtime (`runtime/`): 3-pass Vite single-file bundles committed under `webcompy_server/_runtime/` with SHA-256 manifest, immutable `/_webcompy-runtime/` serving, Pyodide loader with parallel `loadAsset`, `#wc-pre-paint` manifest + synchronous `pre-paint.<hash>.js`, eval-free `defineCustomElement` host bridge, `WorkerHost` + `worker-entry.<hash>.js` with built-in `"executor"` role and `runtime: "js"` extension hook, and Strict CSP compatibility |
| `ts-runtime-testing` | Verification specification tracing every requirement in `ts-runtime` to deterministic pass criteria |
| `component-styling` | Unified pure-Python CSS authoring (`webcompy.css`: `css`, `css.raw`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), recursive `ClassValue`/`cls` hooks, per-`RenderContext` critical CSS, reactive CSS custom properties, and `display=` host rules |
| `component-styling-testing` | Verification specification tracing every requirement in `component-styling` to deterministic tier-1 pass criteria |
| `app-styles` | App-level reactive style injection via unlayered dynamic styles and declarative zero-JS pre-paint variants (`PrePaintStyle`, `pre_paint_vars`, `use_pre_paint_style`) rendered via `#wc-pre-paint` JSON + synchronous `pre-paint.<hash>.js` |
| `app-styles-testing` | Verification specification tracing every requirement in `app-styles` to deterministic pass criteria |
| `css-architecture-invariants` | Fixed six-layer CSS order (`reset, tokens, layout, components, prose, app`), layered reset/components/code-block stylesheets, `webcompy.css` rules wrapped in `app`, unlayered dynamic styles, and layer-declaration placement before layered rules (external `index.css` link or single-file inline `<style data-webcompy-index-css>`) |
| `design-tokens` | Light/dark CSS custom property token system (`tokens.css` / `_tokens.py`), WCAG 2.1 AA contrast, `:root` `color-scheme` and native form control defaults |
| `design-tokens-testing` | Verification specification tracing every requirement in `design-tokens` to deterministic pass criteria |
| `theme-system` | Reactive `ThemeManager`, explicit `color-scheme` declarations, `webcompy-theme` cookie persistence with synchronous pre-paint resolution, and static/SSG theme hydration parity |
| `theme-system-testing` | Verification specification tracing every requirement in `theme-system` to deterministic pass criteria |
| `testing-module` | TestRenderer, fake ports (`FakeFetchPort` `byte_streams`/`stream_bytes`, `FakeWebSocketPort` binary `emit_binary`/`sent_frames`, `FakeMediaQueryPort` (`set_query`), `FakeClipboardPort`), InProcessWorkerPort (multi-channel DI inheritance, shared Single-Writer pooling, P2P bridging, `resolve_entrypoints`, `register_entrypoint`, auto-resolution of `"__webcompy_executor__"`), and scope helpers for browserless testing |
| `testing-module-testing` | Verification specification tracing every `REQ-TESTMOD-*` testing-package requirement to deterministic tier-1 pass criteria |
| `server-fetch-asgi` | Self-site fetch via ASGI transport during SSR/SSG, page-route blocking |
| `server-fetch-asgi-testing` | Verification specification tracing every requirement in `server-fetch-asgi` to deterministic pass criteria |
| `asgi-embed` | Embedding a WebComPy serving app into a host ASGI application, including fetch-port wiring (`root_app`), `base_url`/prefix alignment, and blocked-path behavior |
| `asgi-embed-testing` | Verification specification tracing every requirement in `asgi-embed` to deterministic pass criteria |
| `suspense` | Declarative async boundary showing fallback while children load, with SSR awaiting and hydration integration |
| `suspense-testing` | Verification specification tracing every requirement in `suspense` to deterministic pass criteria |
| `teleport` | Teleport element relocating a subtree via a single anchor placeholder, with default-on SSR block emission, proxy-safe live DOM anchoring, marker-delimited consumption, and host-node preservation |
| `teleport-testing` | Verification specification tracing every requirement in `teleport` to deterministic pass criteria |
| `transition` | CSS-class-driven enter/leave animations for a single conditional child via the `Transition` element, with delayed removal, duration resolution, node accounting, and reduced-motion support |
| `transition-testing` | Verification specification tracing every requirement in `transition` to deterministic pass criteria |
| `hydration-data-transfer` | Server-to-browser data transfer for `AsyncResult` states, `FetchPort` response caches (excluding non-textual/binary/WCPB responses from baked SSR transfer), and `Signal` values via versioned payload injection |
| `hydration-data-transfer-testing` | Verification specification tracing every requirement in `hydration-data-transfer` to deterministic pass criteria |
| `signal-value-transfer` | Collection and restoration of `Signal`/`Computed`/`ReactiveList`/`ReactiveDict` values across the hydration boundary via `__signal_members__` |
| `signal-value-transfer-testing` | Verification specification tracing every requirement in `signal-value-transfer` to deterministic tier-1 pass criteria |
| `signal-stream` | Bidirectional conversion between occurrence-based streams and signals: `to_signal`, `to_reactive_list`, `to_async_iter`, with AsyncResult-style error/completion signals, drop-oldest capping, and lifecycle cleanup |
| `signal-stream-testing` | Verification specification tracing every requirement in `signal-stream` to deterministic tier-1 pass criteria |
| `sse-composable` | `use_event_source` composable sharing per-app SSE connections: reference-counted registry keyed by `(transport, url)`, per-subscriber pull-based queues, connection-handle async iterator with `.state` signal and `.close()`, `SSEvent` dataclass, SSR no-op fallback, and fetch-based POST support with EventSource-style reconnection |
| `sse-composable-testing` | Verification specification tracing every requirement in `sse-composable` to deterministic pass criteria |
| `sse-parser` | Framework-internal `text/event-stream` codec: incremental, boundary-safe parser (`event`/`data`/`id`, comments, CRLF, id persistence, trailing-partial discard) and a matching frame formatter, both pure Python |
| `sse-parser-testing` | Verification specification tracing every requirement in `sse-parser` to deterministic pass criteria |
| `websocket-composable` | `use_websocket` composable for bidirectional text messaging over a shared, reference-counted connection (with exclusive binary frame routing for internal binary-capable subscribers such as `RpcWsClient`): protocols-aware registry keying, client-side reconnection with exponential backoff and jitter, `.last_close` close introspection, disconnected send policy with opt-in buffering, and SSR no-op fallback |
| `websocket-composable-testing` | Verification specification tracing every requirement in `websocket-composable` to deterministic pass criteria |
| `web-workers` | Dedicated Pyodide Web Workers runtime (`webcompy.worker`): `WebWorker` (`entrypoint="<module>:<attr>"`, `inherit_config=True`), reserved `"__webcompy_executor__"` worker (`executor_worker` + `_webcompy.exec_callable` via `role="executor"` in `worker-entry.js`), `WorkerRegistry`, `WorkerClient`, multi-channel `WorkerServer` (`di_scope`, per-call `AsyncExitStack`, `attach_channel`/`detach_channel`, `(channel_id, req_id)` streams), `run_worker`, pooled `use_worker`, `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, `as_completed`, `use_worker_executor`, main-brokered P2P `inject_worker_peer` (`wc_peer_*`), zero-copy `Transferable` binary framing shared via `webcompy.rpc._binary_codec` / `"pickle"` framing, `BrowserWorkerPort` spawning via `globalThis.__webcompy_host__.workerHost` with `#wc-manifest.workers` config & `inherit_config=False` isolation, isolated worker dependency/external-package archives & WASM delivery, and `InProcessWorkerPort` |
| `web-workers-testing` | Verification specification tracing every requirement in `web-workers` to deterministic pass criteria |
| `typed-realtime` | Typed message send/receive for realtime composables: `message_type` dataclass contract, typed-response body wire envelope, strict-by-default reconstruction, skip-on-error `.last_error` surfacing, and app-scoped realtime type allowlist |
| `typed-realtime-testing` | Verification specification tracing every requirement in `typed-realtime` to deterministic pass criteria |
| `readonly-signal` | Read-only reactive values with an external-only update channel: `use_readonly_signal`, `use_window_event`, `use_document_event`, with lifecycle-bound listener cleanup and no hydration transfer |
| `readonly-signal-testing` | Verification specification tracing every requirement in `readonly-signal` to deterministic tier-1 pass criteria |
| `transfer-codec` | Layered serialization engine (encode/decode) preserving Python type fidelity across the hydration boundary via `__webcompy_`-tagged JSON |
| `transfer-codec-testing` | Verification specification tracing every requirement in `transfer-codec` to deterministic pass criteria |
| `payload-compression` | Optional zlib compression of the hydration data transfer payload via stdlib `zlib`/`base64`, threshold-based activation, `__webcompy_compressed__` envelope flag |
| `payload-compression-testing` | Verification specification tracing every requirement in `payload-compression` to deterministic pass criteria |
| `ssg-via-ssr` | SSG via SSR: shared `BuildArtifacts` (including generated worker bootstrap payloads/mappings), ASGITransport route fetching, prod/dev ASGI app modes |
| `ssg-via-ssr-testing` | Verification specification tracing every requirement in `ssg-via-ssr` to deterministic pass criteria |
| `prebuild` | Build-once prebuild pipeline (`prebuild_app`, `webcompy prebuild`, `--emit-python`), `schema_version = 2` with `pyodide_version`, unified `prerender` depth (`"none"`, `"static"`, `"all"` + nested `RouterPage.prerender`), O(1) `PrebuildManifest` validation (incl. optional `worker_scripts`, `worker_packages`, `worker_dep_archives`, `js_runtime_files`), and `create_prebuilt_asgi_app()` for CPython FaaS and threadless Emscripten runtimes |
| `prebuild-testing` | Verification specification tracing every requirement in `prebuild` to deterministic pass criteria |
| `pwa` | Declarative Progressive Web App support: Web App Manifest generation/serving/injection, build-time framework-owned Service Worker template (no user JS, no third-party libraries), precache enumeration of build output with clean-URL index resolution, scope-relative `_webcompy-runtime/<name>.<hash>.js` precaching under `precache="auto"` in both SSG and dynamic modes, and opt-in runtime precache (5 Pyodide CDN core files or local assets + heavy worker archives/WASM), same-origin runtime caching rules with isolated caches and eviction, immediate activation with old-cache cleanup, offline navigation fallback, manifest-driven registration, and dev-mode-off-by-default |
| `pwa-testing` | Verification specification tracing every requirement in `pwa` to deterministic pass criteria |
| `test-execution-paths-invariants` | Four non-browser `tests/` layers (`acceptance`, `invariants`, `unit`, `conformance`) as default discovery target; separate opt-in `tests/browser/` (`WEBCOMPY_RUN_BROWSER=1`) and `e2e/` (`WEBCOMPY_RUN_E2E=1`) tiers with canonical runner scripts; `pytest-asyncio` strict mode; protected-layer isolation, spec tagging, Hypothesis/mutation suites, and `scripts/check_protected_tests.py` CI gates |
| `browser-dualrun` | Classification of `tests/` modules for Pyodide dual-run eligibility (read-only AST pass with pragma overrides), in-page execution of the eligible subset via the harness mount, and bucketed CPython-vs-Pyodide divergence reporting (`artifacts/browser-dualrun.json`, informational) |
| `browser-probes` | Environment probe battery under `tests/browser/probes/` codifying Pyodide browser contracts (including non-COI Web Workers + `MessageChannel` + `Transferable` handshakes and P2P worker-to-worker `MessageChannel` zero-copy transfers) as a hard-gate suite, plus a manually-triggered version-bump sweep diffing probe outcomes across the pinned and a candidate Pyodide version (`WEBCOMPY_PYODIDE_CANDIDATE`) |
| `browser-test-harness` | Direct-Pyodide in-browser unit testing: harness server (local Pyodide assets, `/_webcompy-runtime/` bundles, `#wc-manifest` v2, manifest, harness page), in-page runner with `app`/`dom_root` fixtures and per-test isolation, pytest dispatch over `window.__webcompy_test__.run_one`, wheel vs source-mount supply modes (excluding `_runtime/`), crash containment, and console-error capture |
| `doc-spec-references-invariants` | Governance of how universal docs reference `openspec/specs/`; retired API-name blocklist; `scripts/check-doc-spec-refs.py` guardrail |
| `api-docstrings-invariants` | Docstring coverage and Google-style structure for public interfaces of all six published packages; ban on OpenSpec artifact references in docstrings and comments; stdlib-only strict checker with migration baseline (`scripts/check-docstrings.py`); same-PR docstring-implementation sync with must-fix inconsistency blocking approval |
| `code-block` | `CodeBlock` component rendering syntax-highlighted code as framework-managed token spans (direct children of `<code>`, wrapper-free static token batching, and zero-signal `DomNodeRef` copy button updates), plus the `highlight()` HTML-string API with dual `tok-*`/Pygments classes |
| `code-block-testing` | Verification specification tracing every requirement in `code-block` to deterministic pass criteria |
| `ui-primitives` | Two-layer first-party UI components: headless contract (behavior-only with structural CSS, `data-state` vocabularies, `cls` / `cls_*` `ClassValue` pass-through rejecting legacy class-name props), themed composition with token-based defaults, three import paths, stylesheet delivery through `/_webcompy-ui/`, and the Spinner pair |
| `ui-primitives-testing` | Verification specification tracing every requirement in `ui-primitives` to deterministic pass criteria |
| `ui-composables` | UI composables under `webcompy.ui.composables`: theme composable (`use_theme()` returning `(Signal[Theme], ThemeController)`) plus lifecycle-safe `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` (SSR fallbacks, outside-setup warnings, async-setup cleanup) |
| `ui-composables-testing` | Verification specification tracing every requirement in `ui-composables` to deterministic pass criteria |
| `ui-form-controls` | First-party form controls (Input, Textarea, Select, Checkbox, Switch, Radio/RadioGroup, FormField) as headless/themed pairs: Field/raw binding via `:bind` (including select support), native elements in custom-element wrappers, Switch ARIA pattern, RadioGroup shared generated name, FormField DI-confined association ids with `aria-invalid`/`aria-describedby`/`data-state` touched-invalid gating, and themed defaults in the primitives stylesheet |
| `ui-form-controls-testing` | Verification specification tracing every requirement in `ui-form-controls` to deterministic pass criteria |
| `ui-parameter-controls` | Interactive parameter & action controls (`Slider`, `SelectSlider`, `NumberInput` with internal `Decimal` stepping, `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`, `CopyButton` via `ClipboardPort`/`CLIPBOARD_PORT_KEY`, `DownloadButton` via `DownloadPort`) as three-namespace headless/themed pairs with canonical `touched and invalid` gating, plus optional external `ParameterFormController` injection |
| `ui-parameter-controls-testing` | Verification specification tracing every requirement in `ui-parameter-controls` to deterministic tier-1 pass criteria |
| `ui-file-controls` | First-party `FileInput` and `FileDropzone` headless/themed pairs: unified `list[LocalFile]` binding without `:bind`, native `<label for>` + `sr-only <input type="file">` Transient User Activation preservation, `drag_depth` flicker-free drag-and-drop tracking, `FilePort.has_file_payload` and `matches_accept` filtering with `on_reject`, orthogonal `data-state`/`data-dragging`/`data-has-files`/`data-disabled` attributes, and `<input>.value = ""` reset synchronization |
| `ui-file-controls-testing` | Verification specification tracing every requirement in `ui-file-controls` to deterministic pass criteria |
| `ui-overlay` | First-party overlay components (Modal, Drawer, Dropdown, Toast, Tooltip, Popover) as headless/themed pairs: dialog accessibility contract, dimmed dark backdrop scrim, tokenized panel surfaces/elevation (`--shadow-lg`), menu button keyboard model with propagation-owned toggle and capture-phase outside close, per-instance hydration-stable DOM ids, optional `render_closed` static menu mode, trigger-anchored menu positioning (`align`, `positioning` escape hatch) with scroll/resize re-measurement, the toast queue with live region and auto-dismiss, Tooltip hover/focus lifecycle, Popover toggle/outside-click lifecycle, and the shared trigger-anchoring helper |
| `ui-overlay-testing` | Verification specification tracing every requirement in `ui-overlay` to deterministic pass criteria |
| `ui-workbench-and-data` | Resizable workbench layout (`SplitPane`) and data exploration UI components (`DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`) as headless/themed pairs: keyboard/pointer-resizable separator with clamped ratios, `DataTable` row normalization (`Mapping`/dataclass/`to_dict`/`QueryResult[R]`) with filter-sort-paginate pipeline, selection, and CSV export, bounded `Pagination`, neutral/inverse `Stat` delta with pure-SVG sparkline, definition-list `KeyValue` with clipboard copy, `EmptyState` slots, and removable `Chip` |
| `ui-workbench-and-data-testing` | Verification specification tracing every requirement in `ui-workbench-and-data` to deterministic tier-1 pass criteria |
| `ui-science-and-rich-views` | Scientific and rich-content UI components (`Figure`, `Math` with pure-Python MathML Core and DI `MathRenderer`, pre-sanitized reactive `Markdown`, `JsonViewer`, `StatusBox`) as headless/themed pairs across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` |
| `ui-science-and-rich-views-testing` | Verification specification tracing every requirement in `ui-science-and-rich-views` to deterministic tier-1 pass criteria |
| `ui-advanced-controls` | Advanced navigation and input controls (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`) as headless/themed pairs across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` |
| `ui-advanced-controls-testing` | Verification specification tracing every requirement in `ui-advanced-controls` to deterministic tier-1 tests plus tier-2 capture-phase `Combobox` verification |
| `ui-chat-views` | Streaming conversational UI components (`ChatMessage`, `ChatInput`, `ChatThread`) with XSS-safe rendering, IME composition safety, and smart streaming auto-scroll across all three namespaces |
| `ui-chat-views-testing` | Verification specification tracing every requirement in `ui-chat-views` to deterministic tier-1 pass criteria |
| `ui-charts-and-media` | Zero-dependency responsive SVG charting components (`LineChart`, `BarChart`, `AreaChart`, `ScatterChart`) and native media players (`AudioPlayer`, `VideoPlayer`) across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` |
| `ui-charts-and-media-testing` | Verification specification tracing every requirement in `ui-charts-and-media` to deterministic tier-1 pass criteria plus tier-2 real-browser SVG verification |
| `ui-data-editor-and-selection` | Editable tabular data grid (`DataEditor`, `EditorColumnConfig`) and compact selection, temporal input, feedback, and action UI components (`Pills`, `PillOption`, `TimeInput`, `DateTimeInput`, `Feedback`, `LinkButton`, `MenuButton`, `MenuItem`) across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` |
| `ui-data-editor-and-selection-testing` | Verification specification tracing every requirement in `ui-data-editor-and-selection` (`REQ-UIEDIT-001`..`017`) to deterministic tier-1 pass criteria plus `TEST-UIEDIT-FLOW-001` (`tier-2`) real-browser `MenuButton` verification |
| `ui-disclosure` | Disclosure and feedback components (Tabs, Collapse/Accordion, Alert, Progress, Badge, Skeleton, Card) as headless/themed pairs: tablist contract with roving tabindex and hidden persistent panels, key-based `tabs`/`items` props, per-instance hydration-stable DOM ids, Collapse/expand animated through the Transition capability via a CSS natural-height technique, Accordion open policy, variant-to-role Alert mapping, determinate/indeterminate Progress ARIA, decorative Skeleton, structural Card |
| `ui-disclosure-testing` | Verification specification tracing every requirement in `ui-disclosure` to deterministic pass criteria |
| `ui-design-system-layout` | Standard `layout.css` in `@layer layout` and 15 three-namespace headless/themed UI components (`AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`, `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, `ThemeSwitch`) |
| `ui-design-system-layout-testing` | Verification specification tracing every requirement in `ui-design-system-layout` to deterministic tier-1 pass criteria |
| `flow-ui` | Core-built-in PEP 562 lazy imperative UI builder (`webcompy.flow`): `FlowUI` and `@define_flow_component()` delegating to `webcompy.ui`, double-decorator routing, `ui.mount`/`ui.slot` interop, fine-grained control flows, committed `ParameterForm` signals, `write`/`write_stream`, and strict `ty` typing |
| `flow-ui-testing` | Verification specification tracing every requirement in `flow-ui` (`REQ-FLOW-001`..`010`) to deterministic tier-1 pass criteria |
| `flow-ui-invariants` | Permanent invariants: `webcompy.flow` delegates strictly to `webcompy.ui` with zero custom DOM/CSS and lives inside core `webcompy` without a fifth package or meta-framework |
| `syntax-highlight-lexers` | `Lexer` protocol, lexer registry (name/alias/file-extension lookup), built-in Python/Bash/TOML lexers, `LexerInfo` introspection, Pygments adapter skeleton |
| `syntax-highlight-lexers-testing` | Verification specification tracing every requirement in `syntax-highlight-lexers` to deterministic pass criteria |
| `file-io` | Public `webcompy.files` namespace (`LocalFile`, `BufferLike`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) backed by lazily-provisioned `BlobUrlPort`, `FilePort`, and `DownloadPort` across browser Pyodide, SSR/SSG (`noop=True`), and `webcompy-testing` fakes |
| `file-io-testing` | Verification specification tracing every requirement in `file-io` to deterministic pass criteria |
| `webcompy-data-core` | Lazy PEP 562 `webcompy.data` submodule of `webcompy`: declarative `QueryContract`/`MutationContract`/`StreamingQueryContract`, zero-dependency `ArrowTableBytes`/`ParquetBytes`/`DatasetTicket`, transport-agnostic `DataSource` DI (`ServerDataSource`, `WorkerDataSource` with root `shared=True` pinning and worker P2P routing), per-`DIScope` SWR `ClientQueryCache` + L2 `IndexedDBCachePersistence`, reactive hooks (`use_query`, `use_mutation`, `use_streaming_query`), and Layer 3 `FakeQueryClient` |
| `webcompy-data-core-testing` | Verification specification tracing every requirement in `webcompy-data-core` to deterministic pass criteria |
| `webcompy-data-local-sync` | Single-Writer `SqliteWorkerConnection` (lazy `sqlite3`, raw-SQL isolation, `set_authorizer` + `PRAGMA query_only = ON` read-only guard, `leaf_worker_guard` DAG check, `_conn_lock` serialization, synchronous `COMMIT`-turn `serialize()`, `"immediate"`/`"debounced"` durability + `flush()` barrier, validated `.db` export/import), atomic `TableSyncSpec`/`SyncEngine`/`use_table_sync` (`replace` & watermark `upsert`), and Layer 4 `SqliteTestHarness` |
| `webcompy-data-local-sync-testing` | Verification specification tracing every requirement in `webcompy-data-local-sync` to deterministic pass criteria |
| `webcompy-data-server-core` | CPython `webcompy_server.data` Pure Glue submodule (inside `webcompy-server`): optional 3-tier stdlib `tomllib` `connections.toml` loader and flat `WEBCOMPY_CONN_<NAME>__<FIELD>` overrides, safe `${ENV}`/`${ENV:-default}` expansion, unknown-key validation, `SecretValue` masking & POSIX `*_file` checks, `entry_points`-extensible `ConnectorRegistry` (`sqlite`, `dbapi`, `async_client`), `BaseConnection` + declarative import-time bindings, fail-closed multi-tenant `ServerCacheStore`, `DataServerPlugin` lifecycle & driver error sanitization, `build_dataset_ticket`, and Layer 1/2 `FakeConnection` / `InMemorySQLiteConnection` |
| `webcompy-data-server-core-testing` | Verification specification tracing every requirement in `webcompy-data-server-core` to deterministic pass criteria |
| `webcompy-data-connectors` | Zero-driver-dependency universal server adapters: PEP 249 `DBAPIConnection` (`DBAPIConnectionProto`/`DBAPICursorProto`, `factory` or pool `borrow`, bounded `ThreadPoolExecutor` off-loop execution, transparent SQL/param passthrough, commit/rollback, `fetchmany` streaming, duck-typed Arrow IPC `ArrowTableBytes` with lazy `pyarrow`), stdlib `SQLiteConnection` preset, and generic `AsyncClientConnection[TClient]` (`open_fn`, `close_fn`, `healthcheck_fn`, `request_scope_fn`) |
| `webcompy-data-connectors-testing` | Verification specification tracing every requirement in `webcompy-data-connectors` to deterministic pass criteria |
| `package-topology-invariants` | Four-package uv workspace layout (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) with zero third-party DB driver dependencies, lazy `webcompy.data` inside `webcompy`, `webcompy_server.data` inside `webcompy-server`, lockstep installation extras (`server`, `cli`, `testing`, `arrow`, `all`), and optional `arrow` extra on `webcompy-server` |
| `single-file-html-output` | Opt-in self-contained single `index.html` SSG output (`single_file=True` / `--single-file`): inline JS/CSS/`@import`-expanded `index.css`/`#wc-manifest`/Base64 `inline:` archives, context-specific escaping, `file://` `storage_unavailable` fallback, `single_file`-scoped Blob Workers, mutual-exclusion config validation, and `static/`/relative-`resources` warnings |
| `single-file-html-output-testing` | Verification specification tracing every requirement in `single-file-html-output` to deterministic pass criteria |

## Domain ID Prefix Registry

Authoritative registry of `<DOMAIN>` prefixes used in `[REQ|TEST|INV-<DOMAIN>-<NNN>]` requirement IDs (uppercase alphanumeric, max 12 chars, no collisions; see `openspec/config.yaml`):

| Wave | Scope | Registered Prefixes (`<DOMAIN>`) |
| :--- | :--- | :--- |
| W1 | Invariants, Test Harness & Docs/Demo | `ARCH`, `PKGTOP`, `CSSARCH`, `DOCSTR`, `RELEASE`, `DOCREF`, `TESTPATH`, `TESTMOD`, `E2ETEST`, `BHARNESS`, `BDUALRUN`, `BPROBES`, `DOCSSITE`, `DOCSAPI`, `DOCSLLMS`, `DOCSE2E`, `DEMOISO` |
| W2 | Core, Ports & TS Runtime | `APP`, `CONFIG`, `PROJCFG`, `LIFECYCLE`, `CTX`, `DI`, `PORT`, `PORTPROV`, `RESPORT`, `BAPI`, `ERR`, `PLUGIN`, `PLGSCR`, `ASYNC`, `ASCHED`, `WORKER`, `TSRT` |
| W3 | DOM & Rendering | `ELEM`, `HTMLDSL`, `RVIEW`, `VDOM`, `LIST`, `TMPL`, `COMP`, `COMPOSABLE`, `CE`, `ASYNCR`, `ASETUP`, `SUSPENSE`, `CLIENTONLY`, `TELEPORT`, `TRANS`, `HEAD`, `APPSTYLE`, `SCOPEDCSS`, `CSSSTYLE` |
| W4 | State & Router | `REACT`, `ROSIG`, `EFFECT`, `SIGSTR`, `SIGXFER`, `ROUTER`, `RHOOKS`, `SCROLL`, `I18N`, `FORMS`, `THEME`, `TOKENS` |
| W5 | Server, RPC & Data | `SSG`, `HYDRATE`, `CODEC`, `COMPRESS`, `ASGI`, `SFETCH`, `FETCHMW`, `JRPC`, `RPCCON`, `RPCMW`, `RPCSTR`, `RPCWS`, `SSE`, `SSEPARSE`, `WS`, `TAPI`, `TREAL`, `TRESP`, `DATA`, `DATACTR`, `DATASYNC`, `DATASRV`, `IDB`, `FILEIO` |
| W6 | UI & Markdown | `UIPRIM`, `UICOMP`, `UIDISC`, `UIFORM`, `UIFILE`, `UIOVERLAY`, `UILAYOUT`, `UIPARAM`, `MDCONF`, `MDDOC`, `CODEBLK`, `LEXER`, `UIDATA`, `UISCI`, `UIADV`, `UICHAT`, `UICHART`, `UIEDIT`, `FLOW` |
| W7 | CLI, Build & SingleHTML | `CLI`, `INSPECT`, `PREBUILD`, `LOCK`, `DEPRES`, `PKGKIND`, `CACHE`, `WHEEL`, `PWA`, `SINGLEHTML`, `LOADING` |
