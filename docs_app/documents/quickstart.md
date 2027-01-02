---
title: Quickstart
description: Create a WebComPy project, start the dev server, and render your first component using webcompy.elements.
---

# Quickstart

## Try a single script (zero config)

Want to experiment without creating a project layout? Save a single file (`app.py`) with a `@define_component()` or `@define_flow_component()` component (or a `WebComPyApp` named `app`) and run it directly:

```bash
uv run webcompy run app.py
```

Export a self-contained single HTML file (`./app.html`) backed by CDN Pyodide with:

```bash
uv run webcompy generate app.py --single-file
```

Add an optional PEP 723 `# /// script` header for third-party browser dependencies or `[tool.webcompy]` defaults (see the [CLI Reference](/documents/server/cli-reference)).

## Create a project

After installing WebComPy, scaffold a new project inside an existing Python project:

```bash
uv run webcompy init
```

The command generates the application entry point, a router, and a set of example components under your project. It also creates `webcompy_config.py` so the CLI knows how to build and serve your app.

## Start the dev server

Start the development server with live reload:

```bash
uv run webcompy start --dev
```

The server prints the URL of your app (default: `http://localhost:8080`). Open it in a browser to see the template page running in Pyodide.

## Your first component

Components are plain functions decorated with the `@define_component()` factory. Open `app/components/home.py` and replace its body with your own view built with `webcompy.elements`:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, h1, p
from webcompy.router import RouterContext


@define_component()
def HomePage(context: ComponentContext[RouterContext]):
    context.set_title("My First App")

    return div(cls="home")[
        h1["Hello WebComPy!"],
        p["Built in Python with Pyodide."],
    ]
```

The custom element name is derived from the function name (`HomePage` → `<home-page>`); pass it explicitly with `@define_component(custom_element_name="home-page")` when you want a different tag. Every component renders as a Light DOM custom element.

Components return an element tree constructed with lowercase `webcompy.elements` factories (`tag(**attrs)[children]` and `tag[children]`). Reactive state comes from `Signal`, `use_state`, and `use_computed`, and scoped `with reactive_view:` blocks turn Python conditionals, comprehensions, and expressions into fine-grained reactive DOM updates.

## Prefer top-down Python? Try Flow UI

If you prefer imperative, script-style authoring over element trees, `@define_flow_component()` builds the same component with sequential `FlowUI` calls and auto-wired signals:

```python
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def GreetingPanel(ui: FlowUI) -> None:
    ui.heading("Hello Flow UI!", level=1)
    name = ui.text_input(placeholder="Your name")
    ui.text(name)
```

See the [Flow UI](/documents/basic/flow-ui) guide for widgets, branches, and interop with declarative components.

## Next steps

- Build top-down interfaces with [Flow UI](/documents/basic/flow-ui).
- Review the full setup reference in [Installation](/documents/getting-started/installation).
- Learn attributes, rich `cls`/`style`, events, and `bind=` in [Elements & Events](/documents/basic/elements-and-events).
- Write reactive conditionals and comprehensions with standard Python syntax in [Reactive View](/documents/basic/reactive-view).
