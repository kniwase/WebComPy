---
title: What is WebComPy
description: Framework positioning, the dual-environment model, core promises, and the relationship to FastAPI and Starlette.
---

# What is WebComPy

WebComPy is a local-first Python frontend framework. You write components, routing, state, and data layers in Python, and ship the same codebase as an interactive browser app on Pyodide with isolated Web Workers, a pre-rendered SSR/SSG site on standard Python, or a CDN-backed single-file HTML page.

## The dual-environment model

Every WebComPy app runs in two Python runtimes:

- **Browser (Pyodide/Emscripten)**: reactive components render into the DOM, handle events, and offload heavy work or SQLite queries to isolated Web Workers.
- **Server (standard Python)**: the same components render to HTML for server-side rendering (SSR), `prebuild`, and static site generation (SSG), giving fast first loads and crawlable markup.

```text
Python components (webcompy.elements / webcompy.flow)
     |-- browser --> interactive DOM (Pyodide + isolated Web Workers)
     |-- server  --> pre-rendered HTML (SSR / SSG / prebuild)
     |-- file    --> single-file HTML via CDN Pyodide (generate --single-file)
```

The framework detects the runtime (`ENVIRONMENT` and `is_live_client()` in `webcompy.utils`) and wires up matching port implementations (DOM, fetch, storage, scheduler) through dependency injection. Application code stays the same on both sides.

## Core promises

- **Components and styling**: `@define_component()` renders Light DOM custom elements with props, slots, `webcompy.css.StyleSheet`, and a first-party UI toolkit (data tables, inline editor, SVG charts, forms, chat views, `Figure`/MathML, and overlays) with light and dark theme tokens.
- **Reactivity**: `Signal`, `Computed`, and reactive collections update only the bound DOM nodes when state changes.
- **Isolated Web Workers and local-first data**: `WebWorker`, `WorkerPoolExecutor`, and peer-to-peer `MessageChannel` messaging pair with in-browser SQLite (`SqliteWorkerConnection`), IndexedDB (`use_indexed_db`), and the File API (`webcompy.files`).
- **Routing**: client-side routing with history and hash modes, `SubRouter`, path parameters, navigation hooks, and lazy loading.
- **CLI and flexible output**: dev server with hot reload, SSR and `prebuild` ASGI serving, SSG, `--standalone` self-hosted assets, and `--single-file` CDN-backed HTML export.
- **Typed data flow**: data contracts (`QueryContract`, `MutationContract`, `StreamingQueryContract`), schema-driven HTTP clients, JSON-RPC (HTTP, streaming, WebSocket), and SSR-to-browser hydration transfer.

## Two authoring styles, one reactive core

WebComPy offers two peer authoring styles over the same reactive core:

- **Declarative**: build element trees with `webcompy.elements` and `with reactive_view:` blocks (`@define_component()`) for full HTML and layout control — see [Components](/documents/basic/components).
- **Imperative**: build UI top-down with `webcompy.flow` (`@define_flow_component()` and the `FlowUI` facade) for data apps and internal tools — see [Flow UI](/documents/basic/flow-ui).

Both styles compile to the same `Signal`, `ComponentGenerator`, and `Router` core, and they interoperate freely.

## Relationship to FastAPI and Starlette

WebComPy complements your backend framework rather than replacing it:

- **Dev server and SSR endpoints are ASGI apps.** You can embed a WebComPy app inside a host ASGI application (for example, alongside FastAPI routes) and share the same process.
- **Data fetching during SSR** goes through the same ASGI transport, so server-rendered pages can call your own API routes without leaving the process.
- **Typed JSON-RPC** (HTTP, streaming, and WebSocket) sits alongside plain REST endpoints you already serve.
- Already running Jinja2 + FastAPI? Follow the incremental strategy in [Migrating from Jinja2 + FastAPI](/documents/migration/from-jinja2-fastapi).

## Next steps

Read [Why WebComPy](/documents/getting-started/why-webcompy) for a candid look at trade-offs, then follow [Installation](/documents/getting-started/installation) to set up a project.
