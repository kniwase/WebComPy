from __future__ import annotations

from typing import TypedDict


class DocsSearchMetadata(TypedDict):
    description: str
    headings: tuple[str, ...]


DOCS_SEARCH_METADATA: dict[str, DocsSearchMetadata] = {
    "/documents/getting-started/what-is-webcompy": {
        "description": "Framework positioning, the dual-environment "
        "model, core promises, and the relationship to "
        "FastAPI and Starlette.",
        "headings": (
            "The dual-environment model",
            "Core promises",
            "Two authoring styles, one reactive core",
            "Relationship to FastAPI and Starlette",
        ),
    },
    "/documents/getting-started/why-webcompy": {
        "description": "Why you might choose WebComPy — and an honest account of when you should not.",
        "headings": ("Why WebComPy", "How WebComPy compares by architecture", "Why not WebComPy", "The short version"),
    },
    "/documents/getting-started/installation": {
        "description": "How to install WebComPy and set up a project with uv or Poetry.",
        "headings": (
            "Prerequisites",
            "Install with uv (Recommended)",
            "Browser dependencies",
            "Project configuration",
            "Lock file & dev server",
            "Install with Poetry",
            "Standalone HTML with PyScript (no CLI)",
        ),
    },
    "/documents/getting-started/quickstart": {
        "description": "Create a WebComPy project, start the dev server, and "
        "render your first component using webcompy.elements.",
        "headings": (
            "Try a single script (zero config)",
            "Create a project",
            "Start the dev server",
            "Your first component",
            "Prefer top-down Python? Try Flow UI",
        ),
    },
    "/documents/getting-started/project-structure": {
        "description": "The layout of a WebComPy app package, build vs "
        "server configuration, static files, resources, "
        "and the lockfile.",
        "headings": ("The app package", "Configuration: build vs server", "Static files and resources", "The lockfile"),
    },
    "/documents/guides/overview": {
        "description": "Two tutorial tracks in WebComPy — a six-step ToDo web app with "
        "declarative components, or a four-step Experiment Metrics "
        "Dashboard data app with Flow UI, covering reactive state, tables, "
        "charts, forms, and deployment.",
        "headings": (
            "Prerequisites",
            "Track 1 — Web App Tutorial (Declarative)",
            "Tutorial roadmap",
            "Track 2 — Data App Tutorial (Flow UI)",
            "How each step builds on the last",
        ),
    },
    "/documents/guides/todo-app-shell": {
        "description": "Model tasks in a ReactiveList, track a filter signal with "
        "use_state, derive counts and filtered views with "
        "use_computed, and render keyed lists with webcompy.elements "
        "and reactive_view.",
        "headings": (
            "Defining task state with use_reactive_list() and Signal",
            "Deriving counts and filtered views with use_computed()",
            "Rendering keyed lists and filter buttons using with reactive_view:",
        ),
    },
    "/documents/guides/todo-components": {
        "description": "Extract TodoItem and TodoToolbar into reusable "
        "@define_component() components using props, subscript "
        "slots, webcompy.elements, and reactive_view.",
        "headings": (
            "Defining multi-word components with @define_component()",
            "Passing props and default slots into TodoToolbar",
        ),
    },
    "/documents/guides/todo-navigation": {
        "description": "Add client-side routes for All, Active, and Done views "
        "using flat Router definitions, RouterLink subscript "
        "children, and RouterView inside TodoApp.",
        "headings": ("Sharing tasks across routed views", "Wiring Router, RouterLink, and RouterView"),
    },
    "/documents/guides/todo-forms": {
        "description": "Add a validated task-creation form with use_field(), use_form(), "
        "FormField, and Input, and toggle task completion with Checkbox.",
        "headings": (
            "Validating input with use_field() and use_form()",
            "Rendering controls with FormField, Input, and bind=",
            "Toggling completion with Checkbox",
        ),
    },
    "/documents/guides/todo-remote-data": {
        "description": "Load and mutate tasks over HTTP using HttpClient, "
        "dataclass decoding, and use_async_result(), backed by a "
        "client-side FetchMiddleware mock.",
        "headings": (
            "Typed API payloads with @dataclass and HttpClient",
            "Rendering loading and error UI using with reactive_view() as content:",
            "Client-side API mocking with FetchMiddleware",
        ),
    },
    "/documents/guides/todo-deploy": {
        "description": "Wrap routed views in ErrorBoundary for runtime resilience, "
        "generate a static site bundle with webcompy generate, and "
        "understand hydration versus browser fetching.",
        "headings": (
            "Guarding runtime views with ErrorBoundary",
            "Building static output with webcompy generate",
            "What pre-rendering bakes vs what fetches at runtime",
        ),
    },
    "/documents/guides/flow-layout-and-metrics": {
        "description": "Define ExperimentStep1App with "
        "@define_flow_component(), hoist family and "
        "min_accuracy signals, derive filtered runs and KPIs "
        "with use_computed, and lay out select/slider "
        "filters and stat cards with columns.",
        "headings": (
            "Defining the Flow component and hoisting signals",
            "Deriving filtered runs and KPIs with use_computed()",
            "Laying out filters with columns and cards",
        ),
    },
    "/documents/guides/flow-tables-and-charts": {
        "description": "Add ui.tabs([...]) with top-level RunsTableTab and "
        "ChartsTab flow components receiving hoisted signals "
        "via ComponentContext props, a selectable DataTable, "
        "and native SVG line_chart and bar_chart bound to "
        "Signal data.",
        "headings": (
            "Defining top-level tab components",
            "Switching tabs with ui.tabs([...])",
            "Normalizing table selection",
            "Charting Signal data with native SVG charts",
        ),
    },
    "/documents/guides/flow-forms-and-editing": {
        "description": "Wrap filters and a DataEditor in "
        'ui.parameter_form(apply_label="Apply Parameters") so '
        "edits stage until applied, coerce edited numbers "
        "defensively, warn with ui.when(form.dirty, ...) "
        "while dirty, and list passing runs with a keyed "
        "ui.each(...).",
        "headings": (
            "Hoisting editable runs",
            "Staging edits with ui.parameter_form(...)",
            "Applying staged values defensively",
            "Warning about unapplied edits with ui.when(...)",
            "Listing passing runs with ui.each(...)",
        ),
    },
    "/documents/guides/flow-custom-components-and-deploy": {
        "description": "Mount a declarative @define_component() "
        "RunHealthBadge with ui.mount() and "
        "reactive theme-token styling, route the "
        "Flow app with double-decorator "
        "@router.page(...) outside "
        '@define_flow_component(display="block"), '
        "and build a static offline site with "
        "webcompy generate.",
        "headings": (
            "Mounting a declarative component with ui.mount(...)",
            "Routing with double decorators",
            "Building and deploying the static site",
        ),
    },
    "/documents/basic/components": {
        "description": "Define Light DOM components with @define_component(), "
        "zero-arg/keyword/positional props, slot() projection, lifecycle "
        "hooks, and cls/webcompy.css styling.",
        "headings": (
            "Defining components and tag names",
            "Returning multiple roots",
            "Calling components: props and slot() projection",
            "Lifecycle hooks",
            "Component styling and host display",
            "The display keyword argument and host wrappers",
        ),
    },
    "/documents/basic/template-html": {
        "description": "Render WebComPy Element trees from HTML strings with reactive "
        "{{ }} interpolation, safe expressions, filters, conditionals, "
        "loops, events, and component tags.",
        "headings": (
            "Interpolation and reactivity",
            "Safe expression subset and built-in filters",
            "Conditionals and loops",
            "Conditionals ({% if %})",
            "Loops ({% for %}) and loop metadata",
            "Comments and raw blocks",
            "Events, :ref, and :bind attributes",
            "Component tags in templates",
        ),
    },
    "/documents/basic/reactive-state": {
        "description": "Manage fine-grained UI state with Signal, Computed, "
        "ReactiveList, ReactiveDict, transfer-capable use_* "
        "composables, and effect().",
        "headings": (
            "Reactive primitives",
            "Transfer-capable use_* composables",
            "The equality contract",
            "Side effects with effect()",
        ),
    },
    "/documents/basic/elements-and-events": {
        "description": "Build reactive DOM trees in Python with "
        "webcompy.elements call-and-subscript factories, rich "
        "cls/style bindings, events, two-way bind, and "
        "DomNodeRef.",
        "headings": (
            "The webcompy.elements expression DSL",
            "Attributes, rich cls, and inline style",
            "Events, two-way bind, refs, and keys",
            "Specialized element helpers",
            "Choosing a view style",
        ),
    },
    "/documents/basic/reactive-view": {
        "description": "Write reactive conditionals, list and dict comprehensions, and "
        "derived text or attributes using standard Python syntax inside "
        "with reactive_view: blocks and @reactive_view helpers.",
        "headings": (
            "Return-mode blocks (with reactive_view:)",
            "Scoped partial subviews (with reactive_view() as handle:)",
            "Standalone view helpers (@reactive_view)",
            "Reactive comprehensions",
            "Decoration-time grammar and constraints",
        ),
    },
    "/documents/basic/flow-ui": {
        "description": "Build interactive apps top-to-bottom with webcompy.flow (FlowUI and "
        "@define_flow_component()), reactive inputs, layouts, staged "
        "parameter forms, control flow, and component interop.",
        "headings": (
            "Defining a Flow component",
            "Reactive inputs and layout",
            "Staged submissions with parameter_form",
            "Explicit control flow",
            "Mixing declarative and Flow components",
            "Live demo",
            "Run a single Flow UI script",
        ),
    },
    "/documents/basic/markdown-documents": {
        "description": "Render Markdown strings with render_markdown(), load "
        "frontmatter-backed documents with "
        "load_markdown_document(), extract TOC headings, and apply "
        "the bundled prose stylesheet.",
        "headings": (
            "Inline rendering vs document loading",
            "Frontmatter formats",
            "MarkdownDocument and table of contents (toc)",
            "Prose typography (enabled by default)",
            "Authoring docs pages for your own app",
        ),
    },
    "/documents/basic/routing": {
        "description": "Configure client-side routes with Router, RouterView, "
        "RouterLink[...], route parameters, query strings, hash vs history "
        "modes, and use_router().",
        "headings": (
            "Flat route table and RouterView",
            "Decorator-based route registration",
            "Routing modes: hash vs history",
            "Dynamic parameters, query strings, and navigation state",
            "RouterLink and active styling",
            "Reading the active match with use_router()",
        ),
    },
    "/documents/basic/forms": {
        "description": "Manage reactive form state and validation with use_field(), "
        "use_form(), two-way bind= attributes, and first-party UI form "
        "controls.",
        "headings": (
            "Reactive fields and validators",
            "Grouping fields with use_form()",
            "Native two-way bind= wiring",
            "First-party UI form controls",
            "File selection controls (FileInput and FileDropzone)",
        ),
    },
    "/documents/basic/http-and-async": {
        "description": "Fetch HTTP endpoints with HttpClient, decode responses into "
        "Python types with response_type, and render "
        "loading/success/error UI with use_async_result().",
        "headings": (
            "Making requests with HttpClient",
            "Typed decoding with response_type",
            "Managing UI states with use_async_result()",
        ),
    },
    "/documents/basic/styling-and-themes": {
        "description": "Style components with webcompy.css (css, StyleSheet, "
        "GlobalStyleSheet, keyframes), cls/ClassValue, the "
        "six-layer CSS cascade, app-level styles, and theme "
        "switching with use_theme().",
        "headings": (
            "Authoring CSS with webcompy.css",
            "css() — hashed utility classes",
            "css.raw() — verbatim rules in the app layer",
            "StyleSheet — declarative component styles",
            "GlobalStyleSheet — app-wide rules",
            "keyframes() — deterministic animations",
            "Host wrappers, display=, and critical CSS",
            "Reactive per-instance styling with CSS custom properties",
            "How the CSS @layer cascade works",
            "Switching light, dark, and system themes with use_theme()",
            "App-level stylesheets and head links",
        ),
    },
    "/documents/basic/storage": {
        "description": "Persist reactive state in browser localStorage, sessionStorage, and "
        "IndexedDB with use_local_storage(), use_session_storage(), and "
        "use_indexed_db().",
        "headings": (
            "Choosing a storage composable",
            "Asynchronous persistence with use_indexed_db()",
            "Binary persistence in Web Workers (IndexedDBPort)",
            "Server-side rendering and testing behavior",
        ),
    },
    "/documents/basic/files-and-blobs": {
        "description": "Render binary bytes via leak-free blob: Object URLs with "
        "use_blob_url(), read local files and chunks via LocalFile "
        "and extract_files(), and trigger browser-safe downloads with "
        "download_bytes() and download_text().",
        "headings": (
            "Zero-Base64 Object URLs with use_blob_url()",
            "Reading Local Files & Streaming Chunks",
            "Client Downloads (download_bytes() & download_text())",
            "Dual-Environment & Testing Ports",
        ),
    },
    "/documents/basic/error-handling": {
        "description": "Isolate subtree rendering and event errors with "
        "ErrorBoundary, render custom fallback UI, and allow users to "
        "retry via reset().",
        "headings": ("ErrorBoundary parameters", "Recovering with reset() and catch_events"),
    },
    "/documents/ui/primitives": {
        "description": "Headless cores and token-themed skins for WebComPy UI primitives "
        "such as Spinner, Button, Avatar, and Chip.",
        "headings": (
            "Three import paths",
            "Stylesheet delivery and cascade",
            "The headless contract",
            "The themed layer",
            "Live example",
        ),
    },
    "/documents/ui/layout": {
        "description": "AppShell, Sidebar, Container, Grid, Stack, SplitPane, and Card layout "
        "primitives with token-based responsive schemes.",
        "headings": (
            "Component overview",
            "AppShell and Sidebar",
            "Container, Grid, and Stack",
            "SplitPane",
            "Card",
            "Live example",
        ),
    },
    "/documents/ui/overlay": {
        "description": "Accessible Modal, Drawer, Dropdown, Toast, Tooltip, and Popover "
        "overlays with keyboard and focus management.",
        "headings": (
            "Component overview",
            "Modal",
            "Drawer",
            "Dropdown",
            "Toast",
            "Tooltip",
            "Popover",
            "Live example",
        ),
    },
    "/documents/ui/disclosure": {
        "description": "Tabs, Accordion, Collapse, Alert, Progress, Badge, Skeleton, Card, "
        "and Feedback for disclosure and status tasks.",
        "headings": (
            "Component overview",
            "Tabs",
            "Collapse and Accordion",
            "Alert and Progress",
            "Badge, Skeleton, and Card",
            "Feedback",
            "Headless variants",
            "Live example",
        ),
    },
    "/documents/ui/inputs": {
        "description": "Live showcase of 24 webcompy.ui inputs: text, sliders, selection, "
        "date/time, file, code, and staged ParameterForm.",
        "headings": ("Component overview", "Live example"),
    },
    "/documents/ui/navigation": {
        "description": "Navigate pages and hierarchies with Breadcrumb, Pagination, Stepper, and TreeView.",
        "headings": ("Component overview", "Live example"),
    },
    "/documents/ui/data": {
        "description": "Display, edit, and summarize data with DataTable, DataEditor, Stat, "
        "KeyValue, JsonViewer, StatusBox, and EmptyState.",
        "headings": ("Component overview", "Live example"),
    },
    "/documents/ui/charts-and-science": {
        "description": "SVG charts, figures, math, and Markdown from webcompy.ui for "
        "data-rich, offline-friendly pages.",
        "headings": ("Component overview", "Live example"),
    },
    "/documents/ui/media-and-chat": {
        "description": "Offline audio/video players and a streaming chat demo built from webcompy.ui components.",
        "headings": ("Component overview", "Live example"),
    },
    "/documents/advanced/readonly-signal": {
        "description": "Expose reactive state to consumers without letting them "
        "mutate it — use_readonly_signal, use_window_event, "
        "use_document_event, lifecycle chaining, and SSR behavior.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Track window events with use_window_event()",
            "Track document state with use_document_event()",
            "Share module-level external state without a component context",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/signal-stream": {
        "description": "Bridge occurrence-based async streams and reactive cell "
        "state — choose between cells and occurrences, convert feeds "
        "with to_signal and to_reactive_list, and stream signal "
        "updates with to_async_iter.",
        "headings": (
            "Choosing between cells and streams",
            "When to use",
            "Setup",
            "Recipes",
            "Accumulate an SSE or WebSocket feed with a bounded window",
            "Track the latest item and stream status with to_signal()",
            "React to signal writes sequentially with to_async_iter()",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/event-source": {
        "description": "Stream unidirectional server events into WebComPy components "
        "with use_event_source — shared registries, named event "
        "filtering, POST streaming, Last-Event-ID resumption, and SSR "
        "degradation.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Subscribe to named event types and track connection state",
            "Share one connection across components",
            "Stream POST SSE endpoints (e.g., AI prompts or filtered queries)",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/websocket": {
        "description": "Open bidirectional text connections with use_websocket — "
        "connection sharing, exponential backoff with jitter, close "
        "introspection, disconnected send buffering, and gap recovery.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Share connections by (url, protocols)",
            "Configure reconnection backoff and inspect CloseInfo",
            "Buffer sends while connecting or reconnecting",
            "The gap/refetch recipe",
            "Bridge WebSocket frames with signal streams",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/typed-realtime": {
        "description": "Send and receive dataclass-typed WebSocket messages with "
        "use_websocket(message_type=...) — metadata-typed fields, "
        "strict reconstruction, error signals, and custom "
        "allowlisted codecs.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Inspect decode failures via .last_error",
            "Allow extra server fields with strict=False",
            "Register custom types on both client and server",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/rpc-contracts": {
        "description": "Primary entry point for typed WebComPy RPC — transport "
        "routing guide, shared "
        "Procedure/StreamingProcedure/Subscription contracts, batch "
        "and notify helpers, server binding, and middleware.",
        "headings": (
            "Choosing the right transport",
            "When to use",
            "Setup",
            "Recipes",
            "Call a Procedure and handle RpcError",
            "Batch multiple calls and send notifications",
            "Add auth headers or test mocks with RpcMiddleware",
            "Register custom types on the RPC registry",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/rpc": {
        "description": "HTTP transport for WebComPy JSON-RPC — RpcHttpClient, Starlette "
        "dispatcher mounting, strict typed decoding, error handling, SSR "
        "baking, and manual transport appendix.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Mount on a custom path and compute base_url-aware endpoints",
            "Handle structured JSON-RPC errors with RpcError",
            "Inspect or decorate HTTP RPC calls with add_rpc_middleware",
            "Behavior notes",
            "Pitfalls",
            "Manual transport (rarely needed)",
        ),
    },
    "/documents/advanced/rpc-websocket": {
        "description": "Run typed RPC calls, batches, notifications, and "
        "cursor-replayed subscriptions over a single shared "
        "auto-reconnecting WebSocket with RpcWsClient.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Recover cleanly with cursor rejoin and RESYNC_REQUIRED",
            "Multiplex Procedure, batch, and notify over RpcWsClient",
            "Tune heartbeat and reconnection backoff",
            "Run finite StreamingProcedure calls over WebSocket",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/rpc-streaming": {
        "description": "Stream finite, call-scoped typed responses from server "
        "generators with StreamingProcedure and RpcStream over HTTP "
        "SSE or WebSocket, including lifecycle states, cancellation, "
        "and SSR fallback.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "Bridge stream chunks and lifecycle state with to_reactive_list",
            "Cancel a stream early and clean up server resources",
            "Switch transport to RpcWsClient with zero contract changes",
            "Mock or inspect HTTP streams in RpcMiddleware",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/ssr-and-ssg": {
        "description": "Understand WebComPy's dual-environment render pipeline, "
        "dev/prod/generate modes, per-request RenderContext isolation, "
        "and self-site fetch handling during pre-rendering.",
        "headings": (
            "The dual-environment pipeline",
            "Dev, prod, and static generation modes",
            "Per-request RenderContext isolation",
            "Build-once prebuild & unified prerender depth",
            "Self-site fetches and blocked paths",
            "Embedding into an existing ASGI host",
            "Behavior notes & pitfalls",
        ),
    },
    "/documents/advanced/hydration-and-transfer": {
        "description": "How WebComPy adopts server-rendered DOM nodes, "
        "scopes state transfer to the initial hydration "
        "window, encodes Python types, compresses payloads, "
        "and avoids navigation flicker.",
        "headings": (
            "What transfers across the boundary",
            "Payload lifecycle and initial-window gating",
            "Per-instance transfer IDs and stable keys",
            "Auto keys vs explicit keys",
            "Factory skip for signals and AsyncResult",
            "The 3-layer transfer codec",
            "Optional payload compression",
            "Flicker-free navigation with resources",
            "Hydration mismatch diagnostics",
            "Pitfalls",
        ),
    },
    "/documents/advanced/async-rendering-and-boundaries": {
        "description": "Author async components cleanly, "
        "coordinate Suspense and ClientOnly across "
        "SSR and hydration, and understand how "
        "AsyncSchedulerPort gates the initial page "
        "reveal.",
        "headings": (
            "Async component setup and lifecycle hooks",
            "Coordinating async trees with Suspense",
            "SSR and hydration behavior",
            "Skipping SSR with ClientOnly",
            "How AsyncSchedulerPort gates the reveal",
            "Behavior notes & pitfalls",
        ),
    },
    "/documents/advanced/transition": {
        "description": "Animate appearing and disappearing conditional elements using "
        "WebComPy's Vue-compatible Transition class protocol, duration "
        "resolution, and reduced-motion support.",
        "headings": (
            "Basic usage",
            "Enter and leave class protocol",
            "Props and configuration",
            "How durations are resolved",
            "Single-child rule and replacement behavior",
            "prefers-reduced-motion support",
            "Pitfalls",
        ),
    },
    "/documents/advanced/teleport": {
        "description": "Relocate modals, drawers, and overlays to external DOM "
        "containers like body with Teleport, preserving reactive "
        "bindings, SSR block emission, and hydration order.",
        "headings": (
            "How anchoring and relocation work",
            "Basic usage",
            "SSR block emission and hydration",
            "Target rules and rejection diagnostics",
            "Multiple Teleports sharing a target",
            "Pitfalls",
        ),
    },
    "/documents/advanced/loading-screen": {
        "description": "Configure the boot-time loading experience — presentation "
        "modes, interaction policies, staged progress, dormant "
        "wake-up timing, custom templates, and accessibility.",
        "headings": (
            "Presentation modes and configuration",
            "Mode resolution",
            "Grace period, interaction policies, and wake-up",
            "Dormant treatment and fade-out",
            "Staged progress and stall watchdog",
            "Custom templates and the toolkit contract",
            "Theme tokens, accessibility, and CSP",
            "Pitfalls",
        ),
    },
    "/documents/advanced/styling-deep-dive": {
        "description": "Master WebComPy's six-layer CSS cascade, webcompy.css "
        "authoring, reactive CSS custom properties, critical CSS "
        "collection, unlayered app.append_style(), "
        "GlobalStyleSheet, pre-paint styles, and component host "
        "styling.",
        "headings": (
            "The full CSS @layer cascade model",
            "Authoring styles with webcompy.css",
            "css() declarations",
            "css.raw() blocks",
            "StyleSheet subclasses",
            "GlobalStyleSheet app-wide rules",
            "keyframes() animations",
            "Reactive component styles via CSS custom properties",
            "Unlayered app styles: append_style, reactive_style, reactive_block",
            "Persisted zero-FOIT styles: pre_paint_vars, PrePaintStyle, use_pre_paint_style",
            "Incremental critical CSS & lazy routes",
            "Advanced host-wrapper styling patterns",
            "Pitfalls",
        ),
    },
    "/documents/advanced/pwa": {
        "description": "Enable installability and offline support declaratively with "
        "PWAConfig — build-time Web App Manifest and framework-owned Service "
        "Worker generation, precaching, runtime caching decision rules, and "
        "offline navigation fallback.",
        "headings": (
            "When to use",
            "Setup",
            "What gets generated",
            "Web App Manifest",
            "Framework-owned Service Worker",
            "Precache",
            "Service Worker registration",
            "What runs in the browser",
            "Runtime caching",
            "Activation, updates, and cache cleanup",
            "Offline fallback",
            "Recipes",
            "1. Fully offline cold start with local runtime precaching",
            "2. Prefixed deployment with a custom offline page",
            "3. Observing install, activation, and update rotation locally",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/web-workers": {
        "description": "Offload CPU-heavy Python to background Pyodide Web Workers "
        "with WebWorker, typed RPC contracts, use_worker(), zero-copy "
        "binary transfers, CLI-generated worker bootstrap scripts, and "
        "browserless testing with InProcessWorkerPort.",
        "headings": (
            "When to use",
            "Setup",
            "1. Define contracts and bind handlers",
            "2. Register the worker on the app",
            "3. Call the worker from a component",
            "4. Split contracts from a heavy worker implementation (optional)",
            "Recipes",
            "Stream progress and cancel early",
            "Batch calls and fire-and-forget notifications",
            "Send binary data without base64",
            "Use a dedicated worker per component",
            "Point at a hand-written worker script",
            "Isolate per-worker dependencies (WorkerBuildConfig)",
            "Use an external worker package (package_path & uv workspace)",
            "Customize or override worker Pyodide config",
            "Run ad-hoc functions in parallel (WorkerPoolExecutor)",
            "Behavior notes",
            "Testing",
            "Test split contract and implementation modules",
            "Test components using use_worker_executor()",
            "Pitfalls",
            "Worker DI scopes and P2P channels (inject_worker_peer)",
        ),
    },
    "/documents/advanced/dependency-injection-deep-dive": {
        "description": "Understand WebComPy's hierarchical DIScope "
        "tree, lazy component child scopes, "
        "per-render-context port isolation, and "
        "clean service/fake overrides in unit "
        "tests.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Swap services and ports cleanly in tests (service + fake)",
            "2. Shadow a provider inside a component subtree with reactive signals",
            "3. Enter standalone scopes with DIScope and RenderContext",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/middleware": {
        "description": "Intercept HTTP and JSON-RPC operations with stackable "
        "FetchMiddleware and RpcMiddleware chains, DI-scoped additive "
        "registries, streaming header resolution, and plugin hooks.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Inject authentication or tracing headers (FetchMiddleware & RpcMiddleware)",
            "2. Log timings and cache responses around await next(...)",
            "3. Build offline mocks without losing schema validation",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/routing-deep-dive": {
        "description": "Build multi-level layouts and guarded navigation with "
        "nested RouterPage children, RouterView depth reuse, "
        "lazy() preloading, async route guards, and automatic "
        "scroll restoration.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Guard an admin console with async checks, redirects, and error hooks",
            "1b. Modularize routes with SubRouter (prefix, @layout, defaults, and add_lazy_page)",
            "2. Defer bundle imports with lazy() and control preloading",
            "3. Configure RouterLink active styling and scroll restoration",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/plugins": {
        "description": "Extend WebComPy applications with WebComPyPlugin subclasses — "
        "lifecycle hooks, DI providers, fetch and RPC middleware "
        "aggregation, and conditional PluginScript tags.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Bundle middlewares, providers, and router hooks in one plugin",
            "2. Inject static or runtime-conditional <script> tags with PluginScript",
            "3. Provide fresh per-request values in on_render_context_init()",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/typed-api-deep-dive": {
        "description": "Decode plain JSON endpoints with from_json strictness "
        "modes, preserve non-JSON Python types via "
        "encode_with_meta and FastAPI TypedJSONResponse, and "
        "submit multipart forms through FetchPort.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Validate external APIs with from_json strictness and coercion",
            "2. Choose header mode vs. body mode with TypedJSONResponse",
            "3. Apply encode_with_meta() in non-FastAPI servers",
            "4. Submit multipart forms through HttpClient across SSR and tests",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/ui-headless-contract": {
        "description": "Understand WebComPy's two-layer UI architecture — "
        "zero-style webcompy.ui.headless behavior primitives, "
        "data-state vocabularies, cls pass-through, DI-scoped "
        "FormField wiring, and custom theme authoring.",
        "headings": (
            "When to use",
            "Setup",
            "Data-state vocabulary and part-class hooks",
            "Recipes",
            "1. Author a custom themed component pair over a headless core",
            "2. Wire accessible labels and touched-invalid styling via FormField",
            "3. Override themed primitives cleanly via cls and part hooks",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/custom-elements": {
        "description": "Author Light DOM custom-element components with "
        "@define_component() — multi-root wrappers, document "
        "connection hooks, observed attributes, registry reuse, "
        "hydration upgrade order, and host cls styling.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Return multiple roots with a single parent-facing DOM node",
            "2. Run DOM integration code with on_mounted and on_unmounted",
            "3. Bridge external JavaScript attributes with observed_attributes",
            "4. Control wrapper layout boxes and host cls cascade precedence",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/persistence-patterns": {
        "description": "Share state safely across browser tabs and page "
        "reloads — compare localStorage, sessionStorage, "
        "hydration transfer, cookies, and URL state, and "
        "understand sync_tabs=True event coalescing and SSR "
        "semantics.",
        "headings": (
            "Choosing a persistence mechanism",
            "When to use",
            "Setup",
            "Recipes",
            "1. Synchronize structured preferences with factory defaults and remote resets",
            "2. Share one setting inside the same tab via DI",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/advanced/programmatic-elements": {
        "description": "Build dynamic element trees with "
        "webcompy.elements.raw, explicit reactive control "
        "flow, custom DOM event bindings, and programmatic "
        "slot forwarding for plugins, libraries, and non-.py "
        "environments.",
        "headings": (
            "When to use webcompy.elements.raw and low-level primitives",
            "Dictionary-based construction with webcompy.elements.raw",
            "Explicit reactive control flow",
            "Conditional branching with switch()",
            "Reactive collections with repeat()",
            "Programmatic slot forwarding",
            "Custom hyphenated and namespaced DOM events",
        ),
    },
    "/documents/advanced/i18n": {
        "description": "Add multi-language support with webcompy.i18n — DI-managed "
        "I18nManager, dot-path catalogs with interpolation and CLDR plurals, "
        "fallback chains, cookie-only persistence, and deterministic "
        "SSR/hydration parity.",
        "headings": (
            "When to use",
            "Setup",
            "Deterministic SSR and hydration parity",
            "Cookie persistence and normalization rules",
            "Recipes",
            "1. Nested catalogs, dot paths, and {param} interpolation",
            "2. Pluralization with CLDR categories and pipe shorthand",
            "3. Opt-in full CLDR plural rules with Babel",
            "4. Regional overrides and the fallback chain",
            "5. Locale switcher component and explicit server seeding",
            "Behavior notes",
            "Pitfalls",
            "Late client-side locale mutation breaks parity",
            "Providing a pre-built instance instead of a factory",
            "Evaluating t() directly in webcompy.elements children without reactive tracking",
            'Missing "other" key or duplicate rule registration',
        ),
    },
    "/documents/advanced/data-contracts-and-cache": {
        "description": "Declare typed QueryContract, MutationContract, "
        "and StreamingQueryContract schemas, transport "
        "Arrow/Parquet bytes over WCPB v1, decouple "
        "transports with DataSource DI, and enable L1/L2 "
        "SWR caching with IndexedDB persistence.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Subscribe with use_query() and mutate with use_mutation()",
            '2. Multi-source screens (source="server" and source="local")',
            "3. Stream columnar ArrowTableBytes, ParquetBytes, and DatasetTicket",
            "Behavior notes",
            "Testing",
            "Pitfalls",
        ),
    },
    "/documents/advanced/local-sqlite-and-sync": {
        "description": "Run a browser-resident Single-Writer SQLite "
        "database via SqliteWorkerConnection with read-only "
        "authorizer guards, IndexedDB durability and flush "
        "barriers, WorkerPoolExecutor P2P pinning, "
        "TableSyncSpec delta sync, and SqliteTestHarness "
        "resets.",
        "headings": (
            "When to use",
            "Setup",
            "Recipes",
            "1. Three-layer SQLite read-only & DAG isolation",
            "2. Root shared=True Pinning & WorkerPoolExecutor P2P aggregation",
            "3. Two-tier durability (immediate / debounced), COMMIT-turn snapshots & flush()",
            "4. Atomic TableSyncSpec (replace & watermark upsert)",
            "5. Export and import .db snapshots with webcompy.files",
            "Testing",
            "Behavior notes",
            "Pitfalls",
        ),
    },
    "/documents/server/cli-reference": {
        "description": "Complete command and flag reference for webcompy (and python "
        "-m webcompy), exit behavior, lockfile workflows, and browser "
        "inspection via webcompy inspect.",
        "headings": (
            "Subcommands at a glance",
            "Server and build commands",
            "run",
            "start",
            "generate",
            "init",
            "prebuild",
            "lock",
            "Inspect subcommands",
            "Server lifecycle: serve and stop",
            "DOM, console, and interaction checks",
            "In-browser Python evaluation: pyexec",
            "Exit codes and automation contracts",
            "Worked examples",
            "Local development server on a custom port",
            "Static production build with local runtime assets",
            "Build-once prebuild and read-only serving",
            "Lock, audit against pyproject.toml, and export pinned requirements",
            "Headless browser inspection workflow with inspect",
        ),
    },
    "/documents/server/project-configuration": {
        "description": "Structure browser and server settings across "
        "pyproject.toml and webcompy_config.py, configure "
        "resource allow-lists, and manage webcompy-lock.json.",
        "headings": (
            "The two-file configuration model",
            "Config discovery rules",
            "WebComPyBuildConfig field reference",
            "WorkerBuildConfig",
            "WebComPyServerConfig and LockfileSyncConfig",
            "WebComPyServerConfig",
            "LockfileSyncConfig",
            "Runtime vs build configuration boundary",
            "Resource allow-list and static files",
            "Lockfile lifecycle (webcompy-lock.json)",
        ),
    },
    "/documents/server/asgi-integration": {
        "description": "Embed WebComPy inside an existing FastAPI or Starlette "
        "host ASGI application with base_url alignment, or mount "
        "child ASGI apps under WebComPy.",
        "headings": (
            "Embedding WebComPy in a FastAPI or Starlette host",
            "URL prefixing, base_url, and blocked paths",
            "Mounting ASGI apps under WebComPy",
            "Mount validation and routing behavior",
            "Interaction with static site generation (webcompy generate)",
            "Prebuilt FaaS & Edge Hosting (create_prebuilt_asgi_app)",
            "CPython FaaS & read-only containers (AWS Lambda, Cloud Run, Fastly)",
            "Cloudflare Workers Python & zero-filesystem edge runtimes",
        ),
    },
    "/documents/server/serving-modes": {
        "description": "Understand dependency classification, CDN vs local "
        "runtime/WASM serving, standalone builds, bundled vs split "
        "wheel modes, and offline deployments.",
        "headings": (
            "Dependency classification",
            "Runtime, WASM, and dependency serving matrix",
            "Package delivery: zero-micropip .zip files mode vs .whl wheels",
            "Web Worker bootstrap scripts",
            "Per-worker dependency archives",
            "Prebuilt deployment & edge asset offload",
            "Cache integrity and .webcompy_modules/",
            "Offline and firewall deployment checklist",
        ),
    },
    "/documents/server/testing": {
        "description": "Test WebComPy components, signals, HTTP clients, and SSR/ASGI apps "
        "without a browser using webcompy_testing, TestRenderer, and fake "
        "ports.",
        "headings": (
            "Application testing tiers",
            "Rendering components with TestRenderer",
            "TestRendererResult methods and properties",
            "Fake ports inventory",
            "App, SSR, and ASGI test helpers",
            "Recipe: testing a component that fetches data",
            "Recipe: testing Web Worker handlers and components",
            "Behavior notes and pitfalls",
        ),
    },
    "/documents/server/database-connections": {
        "description": "Wire CPython database drivers and async clients on the "
        "server with webcompy-server — optional 3-tier "
        "connections.toml, SecretValue, DataServerPlugin, "
        "fail-closed ServerCacheStore, ConnectorRegistry "
        "entry_points, PEP 249 DBAPIConnection, and "
        "AsyncClientConnection.",
        "headings": (
            "Architecture & Pure Glue core",
            "Optional connections.toml & 3-tier precedence",
            "SecretValue, *_file loading, and CLI secret guard",
            "DataServerPlugin, fail-closed ServerCacheStore, and ConnectorRegistry",
            "Driver recipes",
            "1. SQLite (SQLiteConnection) and DuckDB (DBAPIConnection + Arrow fast path)",
            "2. PostgreSQL / AWS Aurora (psycopg pool or SQLAlchemy AsyncEngine)",
            "3. Cloudflare D1 (AsyncClientConnection + httpx.AsyncClient)",
            '4. Snowflake / SPCS Caller\'s Rights (DBAPIConnection + scope="request")',
            "Testing",
        ),
    },
    "/documents/server/deployment-templates": {
        "description": "Production blueprints under templates/ for FastAPI + "
        "PostgreSQL/Aurora, Cloudflare D1 Edge + local SQLite "
        "sync, and Closed-Network Snowpark Container Services "
        "(SPCS) with CLI secret-guard verification.",
        "headings": (
            "Template comparison",
            "1. FastAPI + PostgreSQL / AWS Aurora (templates/fastapi-aurora-pg/)",
            "2. Cloudflare D1 + Edge Proxy (templates/cloudflare-d1-edge/)",
            "3. Closed-Network / Snowpark Container Services (templates/closed-network-spcs/)",
            "Security, streaming & CSP checklist",
        ),
    },
    "/documents/examples/hello-world": {
        "description": "Minimal WebComPy application demonstrating @define_component, "
        "ComponentContext, webcompy.elements tag factories, and "
        "WebComPyApp bootstrapping.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/todo": {
        "description": "Reactive list filtering, empty states, rich cls/style dictionaries, "
        "slot() projection, and handle-mode reactive_view blocks in a browser "
        "ToDo app.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/forms": {
        "description": "Complete form built with use_field, use_form, validators, and "
        "accessible first-party WebComPy UI form controls (Input, Select, "
        "Textarea, Checkbox, Switch, RadioGroup, FileDropzone, FormField).",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/routing": {
        "description": "Nested child routes with preserved parent layout state, dynamic "
        "path parameters, and a before_route_change redirect guard running "
        "in an isolated hash-mode router.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/storage-sync": {
        "description": "Live cross-tab and cross-window state synchronization using "
        "use_local_storage(sync_tabs=True) demonstrated with two "
        "same-origin demo windows.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/transition": {
        "description": "CSS-driven enter and leave animations for conditional elements "
        "using WebComPy's Transition wrapper, timed cleanup, and "
        "reduced-motion support.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/teleport": {
        "description": "Relocate modals and floating dropdowns into document.body using "
        "Teleport while preserving component signals, event handlers, and "
        "webcompy.css classes.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/i18n-playground": {
        "description": "Reactive internationalization demo showing webcompy.i18n "
        "factory provisioning, use_i18n() catalogs, parameter "
        "interpolation, and CLDR pluralization.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/matplotlib": {
        "description": "Running WASM scientific libraries (NumPy and Matplotlib) "
        "inside an isolated Pyodide iframe and rendering reactive "
        "base64 charts.",
        "headings": (
            "What this demonstrates",
            "Key mechanisms and how to adapt",
            "When to move Matplotlib into a Web Worker",
        ),
    },
    "/documents/examples/http-fetch": {
        "description": "Fetching JSON endpoints with HttpClient and decoding objects, "
        "lists, scalars, and raw responses using dataclass "
        "response_type annotations.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/fetch-middleware": {
        "description": "Stackable FetchMiddleware chains adding trace headers "
        "and mocking a /api/notes REST endpoint inside a "
        "serverless static app.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt", "Real server wiring"),
    },
    "/documents/examples/rpc-middleware": {
        "description": "Contract-first typed Procedure and batch() RPC calls "
        "answered in-browser by RpcMiddleware response synthesis, "
        "plus server registration reference.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt", "Real server wiring"),
    },
    "/documents/examples/web-workers": {
        "description": "Live demo running Python in a background Pyodide Web Worker — "
        "typed Unary RPC offloading, streaming progress with "
        "cancellation, zero-copy binary transfer, and a responsive "
        "main thread — plus production CLI entrypoint wiring.",
        "headings": ("What this demonstrates", "How it works", "Production CLI entrypoint wiring"),
    },
    "/documents/examples/worker-matplotlib": {
        "description": "Live demo that loads NumPy and Matplotlib only inside a "
        "background Pyodide Web Worker, keeping the main thread "
        "free of micropip and scientific packages, with "
        "zero-copy PNG transfer and production CLI wiring for "
        "per-worker dependencies.",
        "headings": (
            "What this demonstrates",
            "How it works",
            "Production CLI wiring",
            "Split modules inside the application package",
            "External worker package in a uv workspace",
        ),
    },
    "/documents/examples/local-sqlite-analytics": {
        "description": "Live browser showcase executing "
        "SqliteWorkerConnection with IndexedDB persistence, "
        "simulated TableSyncSpec replace and watermark "
        "upsert sync, WorkerPoolExecutor P2P aggregation, "
        "and .db snapshot export/import on static hosting.",
        "headings": ("What this demonstrates", "How it works", "Production CLI & WorkerBuildConfig wiring"),
    },
    "/documents/examples/analytics-workbench": {
        "description": "Offline KPI workbench with staged ParameterForm "
        "filters, reactive Stat cards and charts, and inline "
        "DataEditor editing.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/examples/streaming-chat": {
        "description": "Offline chat demo with StatusBox progress, token "
        "streaming, Stop cancellation, copyable code, and thumbs "
        "feedback.",
        "headings": ("What this demonstrates", "Key mechanisms and how to adapt"),
    },
    "/documents/migration/from-jinja2-fastapi": {
        "description": "Architecture guide, ASGI strangler integration, live "
        "before/after comparison, and phase-by-phase "
        "checklist for teams migrating from Jinja2 templates "
        "and FastAPI.",
        "headings": (
            "Architecture shift",
            "Choosing an integration strategy",
            "Strategy 1: Standalone WebComPy",
            "Strategy 2: Mount FastAPI under WebComPy (mounts)",
            "Strategy 3: Host mounts WebComPy (Strangler pattern)",
            "Live before/after: user-list search",
            "Before: Jinja2 templates + FastAPI route",
            "Why each line changed",
            "Directive-by-directive conversion table",
            "Concern-by-concern migration",
            "1. Routing split: pages vs data routes",
            "2. Context dicts → HttpClient, typed RPC, and hydration baking",
            "3. Forms: POST-Redirect-GET → use_field / use_form + :bind",
            "4. Global CSS → webcompy.css and cascade layers",
            "5. Auth and sessions via cookies + middleware headers",
            "6. Reusing FastAPI SSE and WebSocket endpoints",
            "Phased strangler checklist",
            "Gotchas and what stays server-side",
            "Common migration gotchas",
            "What stays server-side (honest scope note)",
        ),
    },
    "/documents/migration/from-streamlit": {
        "description": "Side-by-side Streamlit to webcompy.flow mapping, "
        "fine-grained signal reactivity instead of full-script "
        "reruns, double-decorator routing, and staged "
        "ParameterForm patterns with a live imperative demo.",
        "headings": (
            "A minimal Streamlit script, ported",
            "Live demo: imperative dashboard",
            "Streamlit to webcompy.flow mapping",
            "Fine-grained reactivity instead of full-script reruns",
            "Routing with the double decorator",
            "Forms and staged parameters",
            "Columns, sidebar, and layout containers",
            "Displaying data and files",
        ),
    },
    "/documents/migration/compatibility-notes": {
        "description": "Complete matrix mapping Jinja2 directives, filters, "
        "expressions, tests, and HTML behavior to WebComPy's "
        "reactive template compiler with exact exception "
        "messages.",
        "headings": (
            "Supported constructs",
            "Rejected directives and exact errors",
            "Built-in filters and filter differences",
            "Missing and custom Jinja2 filters (| safe, | escape, | sort, ...)",
            "Expressions, tests, and template differences",
            "Jinja2 is tests (is defined, is odd, is none)",
            "String concatenation with ~",
            "Missing variables (strict KeyError, not silent Undefined)",
            "Disallowed Python AST syntax inside {{ ... }}",
            "Unsupported loop.* methods",
            "HTML container, tag, and binding restrictions",
            "Runtime environment detection (is_live_client())",
        ),
    },
    "/documents/api/app-and-components": {
        "description": "API reference for webcompy.app, webcompy.components, "
        "webcompy.css, webcompy.plugin, webcompy.exception, and "
        "webcompy.utils.",
        "headings": (
            "Application & Configuration",
            "PluginScript",
            "pre_paint_vars",
            "PrePaintStorage",
            "PrePaintStyle",
            "reactive_block",
            "reactive_style",
            "RenderContext",
            "use_pre_paint_style",
            "WebComPyApp",
            "WebComPyAppConfig",
            "Components & Lifecycle",
            "Component",
            "component_context",
            "ComponentContext",
            "ComponentDisplay",
            "ComponentGenerator",
            "ComponentProperty",
            "ComponentRenderState",
            "ComponentStore",
            "define_component",
            "on_after_rendering",
            "on_before_destroy",
            "on_before_rendering",
            "on_error_captured",
            "on_mounted",
            "on_unmounted",
            "use_async",
            "use_async_result",
            "WebComPyComponentException",
            "Component Styling (webcompy.css)",
            "css",
            "CssClass",
            "GlobalStyleSheet",
            "keyframes",
            "StyleSheet",
            "Plugins",
            "PluginManager",
            "WebComPyPlugin",
            "WebComPyPluginException",
            "Exceptions & Utilities",
            "ENVIRONMENT",
            "IS_BROWSER",
            "IS_BROWSER_MAIN",
            "IS_EMSCRIPTEN",
            "is_json_seriarizable",
            "is_live_client",
            "IS_SERVER",
            "IS_WORKER",
            "kebab_to_pascal",
            "kebab_to_snake",
            "pascal_to_kebab",
            "strip_multiline_text",
            "WebComPyException",
        ),
    },
    "/documents/api/template-and-markdown": {
        "description": "API reference for webcompy.template including HTML "
        "template rendering, AST nodes, and Markdown parsing.",
        "headings": (
            "Template Rendering & AST",
            "AttrSpec",
            "bind_children",
            "format_value",
            "get_or_compile",
            "Hole",
            "LiteralText",
            "render_markdown",
            "render_template",
            "resolve_holes",
            "resolve_tag",
            "resolve_var",
            "split_text",
            "TagResolution",
            "TemplateElement",
            "TemplateNode",
            "TemplateText",
            "Markdown Documents",
            "HeadingInfo",
            "load_markdown_document",
            "MarkdownDocument",
        ),
    },
    "/documents/api/reactivity": {
        "description": "API reference for webcompy.signal reactive containers, computed "
        "signals, effects, collections, and composables.",
        "headings": (
            "Signals, Computed & Collections",
            "Computed",
            "computed_property",
            "DictMutation",
            "ListMutation",
            "ReactiveDict",
            "ReactiveList",
            "readonly",
            "ReadonlySignal",
            "Signal",
            "SignalBase",
            "use_computed",
            "use_readonly_signal",
            "Effects & Composables",
            "effect",
            "EffectHandle",
            "EffectScope",
            "use_reactive_dict",
            "use_reactive_list",
            "use_state",
            "Internal Reactivity Graph",
            "SignalNode",
        ),
    },
    "/documents/api/elements-and-routing": {
        "description": "API reference for webcompy.elements, "
        "webcompy.elements.raw, webcompy.reactive_view, "
        "webcompy.router, and webcompy.di.",
        "headings": (
            "Elements, Control Flow & Head",
            "AttrValue",
            "ClassValue",
            "client_only",
            "ClientOnlyElement",
            "DomNodeRef",
            "Element",
            "ElementAbstract",
            "ElementBase",
            "ElementChildren",
            "ElementFactory",
            "ErrorBoundaryElement",
            "EventHandler",
            "FragmentElement",
            "HeadElement",
            "HtmlTags",
            "MultiLineTextElement",
            "NewLine",
            "raw_html",
            "repeat",
            "RepeatElement",
            "slot",
            "SlotEntry",
            "suspense",
            "SuspenseElement",
            "switch",
            "SwitchCases",
            "SwitchElement",
            "TeleportElement",
            "text",
            "TextElement",
            "TransitionElement",
            "Reactive View",
            "reactive_view",
            "ReactiveViewSlot",
            "Router & Navigation",
            "create_typed_route",
            "lazy",
            "LazyComponentGenerator",
            "RoutedComponent",
            "Router",
            "RouterContext",
            "RouterKey",
            "RouterLink",
            "RouterView",
            "SubRouter",
            "use_router",
            "Dependency Injection",
            "DIScope",
            "HYDRATION_DATA_KEY",
            "HYDRATION_SIGNAL_DATA_KEY",
            "inject",
            "InjectionError",
            "InjectKey",
            "provide",
            "RESOURCE_DATA_KEY",
            "RPC_MIDDLEWARE_KEY",
            "SUSPENSE_RESOLVING_KEY",
            "HTML Tag Factories",
            "Raw Element Helpers",
            "break_line",
            "create_element",
            "DomNodeRefKey",
            "event",
            "EventKey",
            "noderef",
            "preserve_children_key",
            "PreserveChildrenKey",
            "Raw HTML Tag Factories",
        ),
    },
    "/documents/api/data": {
        "description": "API reference for webcompy.ajax, webcompy.aio, webcompy.forms, "
        "webcompy.storage, webcompy.events, webcompy.resources, webcompy.realtime, "
        "and webcompy.i18n.",
        "headings": (
            "HTTP, Async & Resources",
            "AsyncResult",
            "AsyncState",
            "AsyncWrapper",
            "from_json",
            "HttpClient",
            "load_bytes",
            "load_text",
            "resolve_async",
            "resolve_static_asset_url",
            "Response",
            "sleep",
            "StreamAsyncIterator",
            "StreamListResult",
            "StreamResult",
            "to_async_iter",
            "to_reactive_list",
            "to_signal",
            "TypedResponseError",
            "WebComPyHttpClientException",
            "Forms & Validation",
            "email",
            "Field",
            "Form",
            "max_length",
            "max_value",
            "min_length",
            "min_value",
            "pattern",
            "required",
            "use_field",
            "use_form",
            "Validator",
            "Files, Blobs & Downloads",
            "BufferLike",
            "download_bytes",
            "download_text",
            "extract_files",
            "LocalFile",
            "matches_accept",
            "use_blob_url",
            "Storage & Browser Events",
            "get_indexed_db_port",
            "IndexedDBState",
            "use_document_event",
            "use_indexed_db",
            "use_local_storage",
            "use_session_storage",
            "use_window_event",
            "Realtime (SSE & WebSocket)",
            "CloseInfo",
            "ConnectionState",
            "EventSourceHandle",
            "register_realtime_type_handler",
            "SSEvent",
            "TypedWebSocketHandle",
            "use_event_source",
            "use_websocket",
            "WebSocketHandle",
            "Web Workers",
            "as_completed",
            "inject_worker_peer",
            "leaf_worker_guard",
            "run_worker",
            "use_worker",
            "use_worker_executor",
            "WebWorker",
            "WorkerClient",
            "WorkerExecutionError",
            "WorkerFuture",
            "WorkerPoolExecutor",
            "WorkerRegistry",
            "WorkerServer",
            "Internationalization (i18n)",
            "I18N_KEY",
            "I18nController",
            "I18nManager",
            "read_locale_from_cookie",
            "register_plural_rule",
            "resolve_locale",
            "use_i18n",
        ),
    },
    "/documents/api/ui": {
        "description": "API reference for webcompy.ui components, headless primitives, theme "
        "management, styles, and code blocks.",
        "headings": (
            "Themed Components",
            "components.Accordion",
            "components.Alert",
            "components.AppShell",
            "components.AreaChart",
            "components.AudioPlayer",
            "components.Avatar",
            "components.Badge",
            "components.BarChart",
            "components.Breadcrumb",
            "components.BreadcrumbItem",
            "components.Button",
            "components.ButtonGroup",
            "components.Card",
            "components.ChatInput",
            "components.ChatMessage",
            "components.ChatThread",
            "components.Checkbox",
            "components.Chip",
            "components.Code",
            "components.CodeInput",
            "components.Collapse",
            "components.ColorInput",
            "components.Combobox",
            "components.ComboboxOption",
            "components.Container",
            "components.CopyButton",
            "components.DataEditor",
            "components.DataTable",
            "components.DateInput",
            "components.DateRangeInput",
            "components.DateTimeInput",
            "components.Divider",
            "components.DownloadButton",
            "components.Drawer",
            "components.Dropdown",
            "components.EmptyState",
            "components.Feedback",
            "components.Figure",
            "components.FileDropzone",
            "components.FileDropzoneProps",
            "components.FileInput",
            "components.FileInputProps",
            "components.FormField",
            "components.Grid",
            "components.Heading",
            "components.IconButton",
            "components.Input",
            "components.JsonViewer",
            "components.Kbd",
            "components.KeyValue",
            "components.LineChart",
            "components.LinkButton",
            "components.Markdown",
            "components.Math",
            "components.MenuButton",
            "components.Modal",
            "components.NumberInput",
            "components.Pagination",
            "components.ParameterForm",
            "components.Pills",
            "components.Popover",
            "components.PopoverProps",
            "components.Progress",
            "components.Radio",
            "components.RadioGroup",
            "components.RangeSlider",
            "components.ScatterChart",
            "components.SegmentedControl",
            "components.Select",
            "components.SelectSlider",
            "components.Sidebar",
            "components.Skeleton",
            "components.Slider",
            "components.Spinner",
            "components.SplitPane",
            "components.Stack",
            "components.Stat",
            "components.StatusBox",
            "components.Stepper",
            "components.StepperStep",
            "components.Switch",
            "components.Tabs",
            "components.Text",
            "components.Textarea",
            "ThemedAreaChartProps",
            "ThemedAudioPlayerProps",
            "ThemedBarChartProps",
            "ThemedBreadcrumbProps",
            "ThemedChatInputProps",
            "ThemedChatMessageProps",
            "ThemedChatThreadProps",
            "ThemedChipProps",
            "ThemedCodeInputProps",
            "ThemedColorInputProps",
            "ThemedComboboxProps",
            "ThemedCopyButtonProps",
            "ThemedDataEditorProps",
            "ThemedDataTableProps",
            "ThemedDateInputProps",
            "ThemedDateRangeInputProps",
            "ThemedDateTimeInputProps",
            "ThemedDownloadButtonProps",
            "ThemedEmptyStateProps",
            "ThemedFeedbackProps",
            "ThemedFigureProps",
            "ThemedJsonViewerProps",
            "ThemedKeyValueProps",
            "ThemedLineChartProps",
            "ThemedLinkButtonProps",
            "ThemedMarkdownProps",
            "ThemedMathProps",
            "ThemedMenuButtonProps",
            "ThemedNumberInputProps",
            "ThemedPaginationProps",
            "ThemedParameterFormProps",
            "ThemedPillsProps",
            "ThemedRangeSliderProps",
            "ThemedScatterChartProps",
            "ThemedSegmentedControlProps",
            "ThemedSelectSliderProps",
            "ThemedSliderProps",
            "ThemedSplitPaneProps",
            "ThemedStatProps",
            "ThemedStatusBoxProps",
            "ThemedStepperProps",
            "ThemedTimeInputProps",
            "ThemedTreeViewProps",
            "ThemedVideoPlayerProps",
            "components.ThemeSwitch",
            "components.TimeInput",
            "components.ToastHost",
            "components.Tooltip",
            "components.TooltipProps",
            "components.TreeNode",
            "components.TreeView",
            "components.VideoPlayer",
            "Headless Primitives",
            "headless.Accordion",
            "headless.Alert",
            "headless.AppShell",
            "headless.AreaChart",
            "AreaChartProps",
            "headless.AudioPlayer",
            "AudioPlayerProps",
            "headless.Avatar",
            "headless.Badge",
            "headless.BarChart",
            "BarChartProps",
            "headless.Breadcrumb",
            "headless.BreadcrumbItem",
            "BreadcrumbProps",
            "headless.Button",
            "headless.ButtonGroup",
            "headless.Card",
            "headless.ChatInput",
            "ChatInputProps",
            "headless.ChatMessage",
            "ChatMessageProps",
            "headless.ChatThread",
            "ChatThreadProps",
            "headless.Checkbox",
            "headless.Chip",
            "ChipProps",
            "headless.Code",
            "headless.CodeInput",
            "CodeInputProps",
            "headless.Collapse",
            "headless.ColorInput",
            "ColorInputProps",
            "ColumnConfig",
            "headless.Combobox",
            "headless.ComboboxOption",
            "ComboboxProps",
            "headless.Container",
            "headless.CopyButton",
            "CopyButtonProps",
            "headless.DataEditor",
            "DataEditorProps",
            "headless.DataTable",
            "DataTableProps",
            "headless.DateInput",
            "DateInputProps",
            "headless.DateRangeInput",
            "DateRangeInputProps",
            "headless.DateTimeInput",
            "DateTimeInputProps",
            "headless.Divider",
            "headless.DownloadButton",
            "DownloadButtonProps",
            "headless.Drawer",
            "headless.Dropdown",
            "EditorColumnConfig",
            "headless.EmptyState",
            "EmptyStateProps",
            "headless.Feedback",
            "FeedbackProps",
            "headless.Figure",
            "FigureProps",
            "headless.FileDropzone",
            "headless.FileDropzoneProps",
            "headless.FileInput",
            "headless.FileInputProps",
            "headless.FormField",
            "headless.Grid",
            "headless.Heading",
            "headless.IconButton",
            "headless.Input",
            "headless.JsonViewer",
            "JsonViewerProps",
            "headless.Kbd",
            "headless.KeyValue",
            "KeyValueProps",
            "headless.LineChart",
            "LineChartProps",
            "headless.LinkButton",
            "LinkButtonProps",
            "headless.Markdown",
            "MarkdownProps",
            "headless.Math",
            "MathProps",
            "MediaTrack",
            "headless.MenuButton",
            "MenuButtonProps",
            "MenuItem",
            "headless.Modal",
            "headless.NumberInput",
            "NumberInputProps",
            "headless.Pagination",
            "PaginationProps",
            "headless.ParameterForm",
            "ParameterFormController",
            "ParameterFormProps",
            "PillOption",
            "headless.Pills",
            "PillsProps",
            "headless.Popover",
            "headless.PopoverProps",
            "headless.Progress",
            "headless.Radio",
            "headless.RadioGroup",
            "headless.RangeSlider",
            "RangeSliderProps",
            "headless.ScatterChart",
            "ScatterChartProps",
            "headless.SegmentedControl",
            "SegmentedControlProps",
            "headless.Select",
            "headless.SelectSlider",
            "SelectSliderProps",
            "headless.Sidebar",
            "headless.Skeleton",
            "headless.Slider",
            "SliderProps",
            "headless.Spinner",
            "headless.SplitPane",
            "SplitPaneProps",
            "headless.Stack",
            "headless.Stat",
            "StatProps",
            "headless.StatusBox",
            "StatusBoxProps",
            "headless.Stepper",
            "StepperProps",
            "headless.StepperStep",
            "headless.Switch",
            "headless.Tabs",
            "headless.Text",
            "headless.Textarea",
            "headless.ThemeSwitch",
            "headless.TimeInput",
            "TimeInputProps",
            "headless.ToastHost",
            "headless.Tooltip",
            "headless.TooltipProps",
            "headless.TreeNode",
            "headless.TreeView",
            "TreeViewProps",
            "headless.VideoPlayer",
            "VideoPlayerProps",
            "Math Rendering",
            "MATH_RENDERER_KEY",
            "MathRenderer",
            "Theme, Tokens, Composables & Styles",
            "build_ui_style_bundles",
            "Density",
            "get_bundled_index_css",
            "get_bundled_prose_css",
            "get_styles_dir",
            "get_styles_file",
            "get_styles_files",
            "load_ui_styles_manifest",
            "read_theme_from_cookie",
            "read_ui_style_file",
            "Theme",
            "THEME_KEY",
            "ThemeManager",
            "ThemePreset",
            "ToastRecord",
            "ToastState",
            "Tokens",
            "ui_style_asset_url",
            "ui_style_file_names",
            "use_focus_trap",
            "use_id",
            "use_media_query",
            "use_outside_click",
            "use_theme",
            "use_toast",
            "Code Block & Syntax Highlighting",
            "BashLexer",
            "CodeBlock",
            "get_lexer",
            "highlight",
            "Lexer",
            "LexerInfo",
            "LexerNotFoundError",
            "list_lexers",
            "PYGMENTS_SHORT_CLASS",
            "PythonLexer",
            "register_builtin_lexers",
            "register_lexer",
            "Token",
            "TokenType",
            "TomlLexer",
        ),
    },
    "/documents/api/server-and-cli": {
        "description": "API reference for webcompy_server, webcompy_cli, webcompy.rpc, "
        "webcompy.hydration, and webcompy.ports.",
        "headings": (
            "Server & CLI Configuration",
            "compose_server_lifespan",
            "configure_server_context",
            "create_asgi_app",
            "create_prebuilt_asgi_app",
            "discover_config",
            "generate_html",
            "generate_static_site",
            "load_prebuild_manifest",
            "LockfileSyncConfig",
            "ManifestConfig",
            "ManifestIcon",
            "NextServerRpcCall",
            "prebuild_app",
            "PREBUILD_MANIFEST_FILENAME",
            "PREBUILD_SCHEMA_VERSION",
            "PrebuildManifest",
            "PrebuildStaticRouteMeta",
            "PWAConfig",
            "run_inspect",
            "run_server",
            "RuntimeCachingRule",
            "RuntimeCachingStrategy",
            "ServerPlugin",
            "ServerRenderContext",
            "ServerRpcCall",
            "ServerRpcCallKind",
            "ServerRpcMiddleware",
            "StaticRoute",
            "WEBCOMPY_PREBUILT_DIR_ENV",
            "WebComPyBuildConfig",
            "WebComPyServerConfig",
            "WorkerBuildConfig",
            "Typed RPC (Client & Server)",
            "add_rpc_middleware",
            "batch",
            "create_dispatcher_app",
            "create_rpc_ws_endpoint",
            "decode_wcpb",
            "dispatch_payload",
            "encode_wcpb",
            "notify",
            "Procedure",
            "ProcedureRegistry",
            "RpcBatchEntry",
            "RpcCall",
            "RpcContext",
            "RpcError",
            "RpcHttpClient",
            "RpcMiddleware",
            "RpcMiddlewareRegistry",
            "RpcRequestContext",
            "RpcResponseMeta",
            "RpcResponseMetaError",
            "RpcStream",
            "RpcStreamState",
            "RpcSubscription",
            "RpcSubscriptionState",
            "RpcTransport",
            "RpcTransportKind",
            "RpcWsClient",
            "StreamingProcedure",
            "Subscription",
            "WCPB_FRAME_MEDIA_TYPE",
            "WCPB_STREAM_MEDIA_TYPE",
            "WcpbDecodeError",
            "Hydration & State Transfer",
            "apply_transfer_meta",
            "decode",
            "encode",
            "encode_with_meta",
            "has_resolved_data",
            "HydrationMismatchRecord",
            "merge_meta_into_body",
            "META_BODY_KEY",
            "META_HEADER_NAME",
            "record_mismatch",
            "register_type_handler",
            "Port Interfaces & Server Implementations",
            "add_fetch_middleware",
            "ASYNC_SCHEDULER_PORT_KEY",
            "AsyncSchedulerPort",
            "BLOB_URL_PORT_KEY",
            "BlobUrlPort",
            "BoundingClientRect",
            "ByteFetchStream",
            "CLIPBOARD_PORT_KEY",
            "ClipboardPort",
            "COOKIE_PORT_KEY",
            "CookiePort",
            "CUSTOM_ELEMENT_PORT_KEY",
            "CustomElementPort",
            "DOM_PORT_KEY",
            "DOMEvent",
            "DOMNode",
            "DOMNodeList",
            "DOMPort",
            "DOWNLOAD_PORT_KEY",
            "DownloadPort",
            "EVENT_SOURCE_PORT_KEY",
            "EventSourcePort",
            "FETCH_MIDDLEWARE_KEY",
            "FETCH_PORT_KEY",
            "FetchMiddleware",
            "FetchMiddlewareRegistry",
            "FetchNext",
            "FetchPort",
            "FetchRequest",
            "FetchStream",
            "FFI_PORT_KEY",
            "FFIPort",
            "FILE_PORT_KEY",
            "FilePort",
            "HISTORY_PORT_KEY",
            "HistoryPort",
            "HOST_PORT_KEY",
            "HostPort",
            "INDEXED_DB_PORT_KEY",
            "IndexedDBPort",
            "InMemoryServerResourcePort",
            "MARKDOWN_PORT_KEY",
            "MarkdownPort",
            "MEDIA_QUERY_PORT_KEY",
            "MediaQueryPort",
            "PeerChannelRequest",
            "RESOURCE_PORT_KEY",
            "ResourceNotFoundError",
            "ResourcePort",
            "Response",
            "ServerAsyncSchedulerPort",
            "ServerBlobUrlPort",
            "ServerClipboardPort",
            "ServerCookiePort",
            "ServerCustomElementPort",
            "ServerDOMPort",
            "ServerDownloadPort",
            "ServerEventSourcePort",
            "ServerFetchPort",
            "ServerFFIPort",
            "ServerFilePort",
            "ServerHistoryPort",
            "ServerHostPort",
            "ServerIndexedDBPort",
            "ServerMediaQueryPort",
            "ServerResourcePort",
            "ServerStoragePort",
            "ServerTransitionPort",
            "ServerWebSocketPort",
            "ServerWorkerPort",
            "STORAGE_PORT_KEY",
            "StorageArea",
            "StoragePort",
            "StorageQuotaError",
            "TRANSITION_PORT_KEY",
            "TransitionPort",
            "VirtualDOMEvent",
            "VirtualDOMNode",
            "WEBSOCKET_PORT_KEY",
            "WebSocketConnection",
            "WebSocketPort",
            "WORKER_PORT_KEY",
            "WorkerConnection",
            "WorkerDescriptor",
            "WorkerPort",
        ),
    },
    "/documents/api/data-packages": {
        "description": "API reference for webcompy.data client contracts, DataSource DI, "
        "SWR cache, local SQLite sync, and webcompy_server.data Pure Glue "
        "configuration, caching, DataServerPlugin, PEP 249 "
        "DBAPIConnection, and AsyncClientConnection.",
        "headings": (
            "Contracts, DataSource DI, SWR Cache & Local SQLite Sync",
            "ArrowTableBytes",
            "CacheKey",
            "canonical_params_key",
            "ClientQueryCache",
            "DatasetFormat",
            "DatasetTicket",
            "DataSource",
            "DurabilityMode",
            "get_cache_persistence",
            "get_query_cache",
            "IndexedDBCachePersistence",
            "inject_data_source",
            "INTERNAL_CONTROL_PREFIX",
            "MutationContract",
            "MutationResult",
            "ParquetBytes",
            "provide_cache_persistence",
            "provide_data_source",
            "QueryContract",
            "QueryResult",
            "ServerDataSource",
            "SQLITE_HEADER_MAGIC",
            "SqliteWorkerConnection",
            "StreamingQueryContract",
            "StreamingQueryResult",
            "SYNC_META_TABLE_SQL",
            "SyncEngine",
            "SyncMode",
            "SyncRunResult",
            "TableSyncResult",
            "TableSyncSpec",
            "use_mutation",
            "use_query",
            "use_streaming_query",
            "use_table_sync",
            "WorkerDataSource",
            "Server Config, Secrets, Registry, Cache & DataServerPlugin",
            "BaseConnection",
            "bind_mutation",
            "bind_query",
            "bind_streaming_query",
            "build_dataset_ticket",
            "CacheEntry",
            "CacheScope",
            "CONN_ENV_PREFIX",
            "ConnectionConfigError",
            "ConnectionEntryConfig",
            "CONNECTIONS_FILE_ENV",
            "ConnectionsConfig",
            "ConnectionScope",
            "ConnectionsDefaults",
            "CONNECTOR_ENTRY_POINT_GROUP",
            "ConnectorRegistry",
            "DATA_CONNECTIONS_KEY",
            "DataServerPlugin",
            "DeclarativeBinding",
            "get_default_registry",
            "get_registry_bindings",
            "get_server_cache_store",
            "GLOBAL_PRINCIPAL_KEY",
            "inject_connection",
            "InMemoryServerCacheBackend",
            "is_secret_field",
            "load_connections_config",
            "load_secret_file",
            "PresignedUrlProvider",
            "PrincipalResolver",
            "redact_dsn",
            "register_connector",
            "sanitize_error_message",
            "SecretValue",
            "SecurityWarning",
            "SERVER_CACHE_STORE_KEY",
            "ServerCacheBackend",
            "ServerCacheKey",
            "ServerCacheStore",
            "PEP 249 DBAPIConnection & AsyncClientConnection Adapters",
            "AsyncClientConnection",
            "AsyncCloseFn",
            "AsyncHealthcheckFn",
            "AsyncOpenFn",
            "AsyncRequestScopeFn",
            "DBAPIBorrow",
            "DBAPIConnection",
            "DBAPIConnectionProto",
            "DBAPICursorProto",
            "DBAPIFactory",
            "SQLiteConnection",
            "Data Testing Harnesses & Server Doubles",
            "build_seed_bytes",
            "create_test_data_plugin",
            "FakeConnection",
            "FakeQueryClient",
            "InMemorySQLiteConnection",
            "testing.RecordedCall",
            "SqliteTestHarness",
        ),
    },
    "/documents/api/flow": {
        "description": "API reference for webcompy.flow imperative UI builder (FlowUI and define_flow_component).",
        "headings": ("Imperative UI Builder (webcompy.flow)", "define_flow_component", "FlowUI"),
    },
    "/documents/api/testing": {
        "description": "API reference for webcompy_testing component rendering, ASGI helpers, "
        "fake ports, and browser test runner.",
        "headings": (
            "Test Renderer, ASGI Client & Fake Ports",
            "create_test_app",
            "create_test_asgi_app",
            "DownloadRecord",
            "FakeAsyncSchedulerPort",
            "FakeBlobUrlPort",
            "FakeBrowserDOMPort",
            "FakeBrowserFFIPort",
            "FakeBrowserHostPort",
            "FakeClipboardPort",
            "FakeCustomElementPort",
            "FakeDOMNode",
            "FakeDownloadPort",
            "FakeEventSourcePort",
            "FakeFetchPort",
            "FakeFilePort",
            "FakeHistoryPort",
            "FakeIndexedDBPort",
            "FakeMediaQueryPort",
            "FakeStoragePort",
            "FakeTransitionPort",
            "FakeWebSocketPort",
            "format_html",
            "InProcessWorkerConnection",
            "InProcessWorkerPort",
            "mock_app_run",
            "RecordedRequest",
            "render_app_html_sync",
            "restore_signal_values",
            "RpcTestContextHandle",
            "run_sync",
            "test_rpc_context",
            "TestRenderer",
            "TestRendererResult",
            "Browser Test Runner",
            "bootstrap",
            "evaluate",
            "normalize_traceback",
            "parse_test_id",
            "resolve_parametrize_payload",
            "resolve_qualname_target",
            "run_one",
            "skip",
            "UnknownFixtureError",
        ),
    },
}
