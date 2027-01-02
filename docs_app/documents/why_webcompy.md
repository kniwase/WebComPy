---
title: Why WebComPy
description: Why you might choose WebComPy — and an honest account of when you should not.
---

# Why WebComPy

Every framework involves trade-offs. This page outlines where WebComPy fits well and where its current limits matter.

## Why WebComPy

- **Local-first and zero-server option**: browser-resident data (CSV, SQLite, IndexedDB, local files) runs without a persistent Python server, and apps can ship as static files or a single HTML file via `generate --single-file`.
- **Isolated background computation**: `WebWorker`, `WorkerPoolExecutor`, per-worker dependency isolation, and peer-to-peer `MessageChannel` messaging keep heavy computation and SQLite I/O off the main thread.
- **Two authoring styles on one core**: start top-down with `webcompy.flow`, then mix in declarative `webcompy.elements` components and nested routes wherever you need fine-grained layout control — see [Components](/documents/basic/components) and [Flow UI](/documents/basic/flow-ui).
- **One language across browser and server**: components, routing, state, and data layers are all Python, with SSR, SSG, `prebuild`, and ASGI embedding all built from the same codebase.
- **Typed data contracts**: `QueryContract`, `MutationContract`, `StreamingQueryContract`, schema-driven HTTP clients, and JSON-RPC keep client-server boundaries explicit.
- **Pyodide scientific ecosystem**: because the browser runs Python on Pyodide, supported packages such as NumPy and Matplotlib work directly on the client.

## How WebComPy compares by architecture

No single category is always better. Choose based on whether your project prioritizes cold-start speed, a Python-only codebase, or zero-server distribution.

| Architecture category | Where app code runs | Persistent backend required? | UI update model | Offline / single-file HTML delivery | Trade-offs / ceiling |
|---|---|---|---|---|---|
| Server-bound / script-rerun Python UI tools | Python server | Yes (stateful server per session) | Top-down script rerun or server-pushed diffs | Not native | Fast prototyping; concurrent session scaling and offline delivery require server infrastructure |
| Notebook-oriented reactive tools | Server or WASM cell runtime | Depends on deployment | Cell dependency graph execution | Export formats vary | Well suited to exploration and narrative reports; less natural for custom multi-route SPA layouts |
| Mainstream JS/TS frontend frameworks | Browser (native JS) | Optional | Fine-grained signals or virtual DOM | Via bundler plugins (small bundles) | Fastest cold start and largest ecosystem; adds a second language beside Python data and backend code |
| **WebComPy** | **Browser (Pyodide + Web Workers) & optional CPython SSR/SSG** | **Optional (static / single-file HTML supported)** | **Fine-grained signals (declarative DSL + Flow UI)** | **Native (CDN single-file HTML, offline bundle, PWA)** | **Python-only stack with full SPA routing; heavier Pyodide cold start and younger `0.0.x` ecosystem** |

Pick the category whose trade-offs match your constraints; WebComPy primarily targets teams that value Python consistency and optional zero-server delivery over minimal bundle size.

## Why not WebComPy

Today, these limitations are real and worth weighing before committing:

- **Pyodide payload and cold start**: the browser must download and initialize the Python runtime before your app becomes interactive. Initial loads are heavier and slower than a small JavaScript bundle, especially on slow networks.
- **Early-stage maturity (`0.0.x`)**: WebComPy is under active development and APIs may still change between releases. It is not recommended for general production use today.
- **Young ecosystem**: fewer third-party components, integrations, and Q&A threads exist than in mainstream JavaScript ecosystems. You will sometimes build features that you could otherwise install.
- **Performance ceiling**: Python in the browser cannot match compiled JavaScript for tight loops or heavy DOM churn. Compute-intensive per-frame work belongs in a worker, a server endpoint, or JavaScript.
- **Browser-API coverage gaps**: newer or niche web APIs may lack framework wrappers, requiring small JavaScript interop snippets.
- **Smaller community and hiring pool**: finding developers experienced with WebComPy is harder than with established frontend stacks.

Runtime size, API coverage, and community will evolve over time, but these points describe the framework as it stands today.

## The short version

WebComPy fits well when a Python-only stack, local-first data workflows, and zero-server static or single-file delivery matter more than raw startup speed. If minimal cold-start latency, a mature plugin ecosystem, or a proven production track record comes first, a mainstream JavaScript/TypeScript framework is the safer choice right now.

## Next steps

Continue to [Installation](/documents/getting-started/installation) to set up a project, or read [What is WebComPy](/documents/getting-started/what-is-webcompy) for the architectural overview.
