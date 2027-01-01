---
title: Guides Overview
description: Two tutorial tracks in WebComPy — a six-step ToDo web app with declarative components, or a four-step Experiment Metrics Dashboard data app with Flow UI, covering reactive state, tables, charts, forms, and deployment.
---

# Guides Overview

WebComPy offers two tutorial tracks that build on the same reactive foundation. Pick the track that matches the kind of application you want to build: the **Web App Tutorial (Declarative)** builds a ToDo application with full HTML/CSS component control, while the **Data App Tutorial (Flow UI)** builds an Experiment Metrics Dashboard for filtering, tabulating, charting, and editing tabular data with the imperative Flow UI builder.

Every step in both tracks runs a live interactive Pyodide demo and shows its full standalone `app.py` source at the bottom of the page, so you can read and test every milestone independently.

## Prerequisites

- Completed [Quickstart](/documents/getting-started/quickstart) and [Project Structure](/documents/getting-started/project-structure)
- A local project created with `webcompy init` and dependencies installed via `uv sync`

## Track 1 — Web App Tutorial (Declarative)

Choose this track when you want full HTML/CSS component control with `webcompy.elements` and `with reactive_view:`. You build one **ToDo application** from scratch across six sequential steps, ending with a working single-page app with reactive filtering, reusable components, hash-routed views, validated forms, async HTTP loading, error recovery, and a static production bundle.

### Tutorial roadmap

| Step | Topic | What the app gains | Time |
|---|---|---|---|
| 1 | [Step 1: App Shell](/documents/guides/todo-app-shell) | Seeded tasks in a `ReactiveList`, filter state, `use_computed`, `webcompy.elements`, and `with reactive_view:` | ~10 min |
| 2 | [Step 2: Components](/documents/guides/todo-components) | Extracted `TodoItem` and `TodoToolbar` components using props and subscript slots | ~10 min |
| 3 | [Step 3: Navigation](/documents/guides/todo-navigation) | Flat `Router` (`/`, `/active`, `/done`), `RouterLink[...]` active styling, and `RouterView` | ~10 min |
| 4 | [Step 4: Forms](/documents/guides/todo-forms) | Add-task form with `use_field`, validators, `use_form`, `FormField`, `Input`, and `Checkbox` | ~15 min |
| 5 | [Step 5: Remote Data](/documents/guides/todo-remote-data) | Typed `HttpClient` requests, `use_async_result` using `with reactive_view() as content:`, and an in-app `FetchMiddleware` mock | ~15 min |
| 6 | [Step 6: Deploy](/documents/guides/todo-deploy) | `ErrorBoundary` recovery and static build output with `webcompy generate` | ~10 min |

## Track 2 — Data App Tutorial (Flow UI)

Choose this track when you want to assemble a data application top-to-bottom with `webcompy.flow`. You build one **Experiment Metrics Dashboard** across four sequential steps, ending with a working dashboard with signal-bound filters, tabbed tables and charts, staged form editing, a mounted declarative badge, routed views, and a static production bundle. For background on the builder model, read [Flow UI](/documents/basic/flow-ui) alongside this track.

### Tutorial roadmap

| Step | Topic | What the app gains | Time |
|---|---|---|---|
| 1 | [Flow Step 1: Layout & Metrics](/documents/guides/flow-layout-and-metrics) | `@define_flow_component()`, `columns`, `card`, select/slider signals, and `stat` KPIs | ~10 min |
| 2 | [Flow Step 2: Tables & Charts](/documents/guides/flow-tables-and-charts) | `ui.tabs([...])`, `DataTable` filtering/selection, and native SVG `line_chart` & `bar_chart` | ~10 min |
| 3 | [Flow Step 3: Forms & Editing](/documents/guides/flow-forms-and-editing) | `with ui.parameter_form(apply_label="Apply Parameters") as form:`, `DataEditor` inline editing, and `ui.when`/`ui.each` | ~15 min |
| 4 | [Flow Step 4: Custom Components & Deploy](/documents/guides/flow-custom-components-and-deploy) | `ui.mount()` with a declarative `@define_component()`, double-decorator routing, and static deploy with `webcompy generate` | ~10 min |

## How each step builds on the last

1. **Shell first, interactivity second**: In both tracks, start by proving that reactive state and derived values render cleanly before adding child components, routes, tables, or charts.
2. **Small, track-appropriate APIs throughout**: The declarative track stays within core WebComPy primitives (`webcompy.signal`, `webcompy.components`, `webcompy.elements`, `webcompy.reactive_view`, `webcompy.router`, `webcompy.forms`, `webcompy.ui`, and `webcompy.ajax`), except Step 5's compact client-side `FetchMiddleware` mock so remote requests work identically on static hosting. The Flow UI track stays within `webcompy.flow` plus `webcompy.signal` (and one mounted declarative component in its final step), hoisting every `use_state` call to the top of its builder.
3. **Self-contained demos**: Every step in both tracks embeds a runnable iframe backed by its own `app.py` file and finishes with links to deeper reference pages.

## Next steps

- Start building the app shell in [Step 1: App Shell](/documents/guides/todo-app-shell) (Web App Tutorial), or start the dashboard in [Flow Step 1: Layout & Metrics](/documents/guides/flow-layout-and-metrics) (Data App Tutorial).
