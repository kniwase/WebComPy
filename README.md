# WebComPy

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md)
[![ja](https://img.shields.io/badge/lang-ja-green.svg)](README.ja.md)

## What is WebComPy

[WebComPy](https://github.com/kniwase/WebComPy) is a local-first Python frontend framework that runs in the browser via [Pyodide](https://pyodide.org/). You write components, routing, state, and data layers in Python, and use standard Python tooling to ship the same codebase as an interactive static site (SSG), a CDN-backed single-file HTML page, or a server-rendered ASGI app. WebComPy is in active `0.0.x` development.

### Features

- **Dual authoring on one core** — Choose declarative views (`@define_component()`, `webcompy.elements`, `with reactive_view:`) or imperative top-down UI (`webcompy.flow`, `@define_flow_component()`, `FlowUI`); both share the same reactive core and interoperate directly
- **Fine-grained reactivity** — `Signal`, `Computed`, `ReactiveList`, and `ReactiveDict` update only the affected DOM bindings when state changes
- **Scoped CSS and UI toolkit** — `webcompy.css.StyleSheet`, light/dark theme tokens, and a first-party component set covering data tables, an inline editor, SVG charts, `Figure` and MathML, parameter forms, chat views, `CodeBlock`, and overlays
- **Built-in router** — `Router` and `SubRouter` with history and hash modes, path parameters, navigation guards, and lazy route loading
- **Isolated Web Workers** — `WebWorker`, `WorkerPoolExecutor`, per-worker dependency isolation, and peer-to-peer `MessageChannel` messaging
- **Local-first data and storage** — `webcompy.data`, `SqliteWorkerConnection`, `webcompy.files`, `use_indexed_db`, `QueryContract` / `MutationContract` / `StreamingQueryContract`, and SWR caching, paired with CPython `webcompy_server.data` in `webcompy-server`
- **Flexible deployment** — `generate --single-file` for a CDN-backed single-file HTML page, static site generation (SSG), `--standalone` for self-hosted offline assets, SSR and `prebuild` ASGI serving, and PWA support
- **Async, HTTP, DI, and plugins** — `async` lifecycle hooks, `AsyncResult`, HTTP/SSE/WebSocket/JSON-RPC clients, `provide()` / `inject()`, and `WebComPyPlugin`
- **Testing, inspection, and typing** — Browserless `TestRenderer` (`webcompy-testing`), headless Chromium `inspect` CLI (`webcompy-cli`), and `.pyi` type stubs

## Get started

### Try live demos in your browser

Explore WebComPy directly in your browser without installing anything locally:

- [Local SQLite Analytics](https://webcompy.net/documents/examples/local-sqlite-analytics)
- [Flow UI Guide & Demo](https://webcompy.net/documents/basic/flow-ui)
- [Flow UI Tutorial (Metrics Dashboard)](https://webcompy.net/documents/guides/flow-layout-and-metrics)
- [Data Table & Editor UI](https://webcompy.net/documents/ui/data)
- [Charts & Science UI](https://webcompy.net/documents/ui/charts-and-science)
- [ToDo Example (Declarative)](https://webcompy.net/documents/examples/todo)

### Develop with the CLI

**uv (recommended)**

```bash
uv init my-project && cd my-project
uv add webcompy-cli
uv run webcompy run app.py                       # run a single script with hot reload
uv run webcompy generate app.py --single-file    # emit ./app.html (CDN-backed single file)
uv run webcompy init                             # create a full project structure
uv run webcompy start --dev                      # launch project dev server with hot reload
uv run webcompy generate                         # build static site
uv run webcompy generate --single-file           # emit a CDN-backed single-file index.html
```

**poetry**

```bash
poetry new my-project && cd my-project
poetry add webcompy-cli
poetry run webcompy run app.py                       # run a single script with hot reload
poetry run webcompy generate app.py --single-file    # emit ./app.html (CDN-backed single file)
poetry run webcompy init                             # create a full project structure
poetry run webcompy start --dev                      # launch project dev server with hot reload
poetry run webcompy generate                         # build static site
poetry run webcompy generate --single-file           # emit a CDN-backed single-file index.html
```

**pip**

```bash
mkdir my-project && cd my-project
pip install webcompy-cli
webcompy run app.py                       # run a single script with hot reload
webcompy generate app.py --single-file    # emit ./app.html (CDN-backed single file)
webcompy init                             # create a full project structure
webcompy start --dev                      # launch project dev server with hot reload
webcompy generate                         # build static site
webcompy generate --single-file           # emit a CDN-backed single-file index.html
```

Single scripts also support inline PEP 723 `# /// script` headers for browser `dependencies` and `[tool.webcompy]` options; `python -m webcompy` remains available as an alias.

Because WebComPy runs on Pyodide, you can also load it as a package in PyScript to run `app.run()` in a single HTML file without the CLI — see [Standalone HTML with PyScript (no CLI)](https://webcompy.net/documents/getting-started/installation#standalone-html-with-pyscript-no-cli).

### Testing

```bash
pip install webcompy-testing
```

## Documents and Demos

- [webcompy.net](https://webcompy.net/)
  - [Documentation](https://webcompy.net/documents/)
  - [What is WebComPy](https://webcompy.net/documents/getting-started/what-is-webcompy) / [Why WebComPy](https://webcompy.net/documents/getting-started/why-webcompy)
  - [Flow UI Guide](https://webcompy.net/documents/basic/flow-ui)
  - [Data Contracts & Cache](https://webcompy.net/documents/advanced/data-contracts-and-cache) / [Local SQLite & Sync](https://webcompy.net/documents/advanced/local-sqlite-and-sync)
  - [Live Example (ToDo)](https://webcompy.net/documents/examples/todo) / [Local SQLite Analytics](https://webcompy.net/documents/examples/local-sqlite-analytics)
  - [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — index only; single-file bundles: [compact (`llms-small.txt`)](https://webcompy.net/llms-small.txt) / [full (`llms-full.txt`)](https://webcompy.net/llms-full.txt)
  - [Source code](https://github.com/kniwase/WebComPy/tree/main/docs_app/)

## Sample Code

```python
import uuid

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import DOMEvent, DomNodeRef, button, div, input_, label, li, p, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_reactive_dict, use_state


class ToDoItemStyles(StyleSheet):
    root = {
        "li": {
            "color": "#2d8fdd",
            "border-left": "solid 6px #2d8fdd",
            "background": "#f1f8ff",
            "line-height": "1.5",
            "margin": "5px",
            "padding": "5px",
            "list-style-type": "none",
        }
    }


@define_component(cls=ToDoItemStyles.root)
def ToDoItem(context: ComponentContext[dict]):
    input_ref = DomNodeRef()

    def on_change_state(_: DOMEvent):
        context.props["done"].value = input_ref.checked

    with reactive_view:
        return li[
            label[
                input_(
                    type="checkbox",
                    on_change=on_change_state,
                    ref=input_ref,
                )
            ],
            " ",
            span(
                style="text-decoration: line-through;" if context.props["done"].value else ""
            )[context.props["title"]],
        ]


@define_component()
def TodoApp(_: ComponentContext[None]):
    input_ref = DomNodeRef()
    data = use_reactive_dict(
        lambda: {
            str(uuid.uuid4()): {
                "title": use_state(lambda: "Try WebComPy"),
                "done": use_state(lambda: False),
            },
            str(uuid.uuid4()): {
                "title": use_state(lambda: "Create WebComPy project"),
                "done": use_state(lambda: False),
            },
        }
    )

    def append_item(_: DOMEvent):
        title = input_ref.value
        if title:
            data[str(uuid.uuid4())] = {
                "title": Signal(title),
                "done": Signal(False),
            }
        input_ref.value = ""

    def remove_done_items(_: DOMEvent):
        keys_to_remove = [k for k, v in data.value.items() if v["done"].value]
        for k in keys_to_remove:
            del data[k]

    with reactive_view:
        return div[
            p[
                "Title: ",
                input_(ref=input_ref),
                button(on_click=append_item)["Add ToDo"],
                button(on_click=remove_done_items)["Remove Done Items"],
            ],
            ul[[ToDoItem(key=k, title=v["title"], done=v["done"]) for k, v in data.items()]],
        ]


app = WebComPyApp(root_component=TodoApp)
```

Prefer top-down code? You can build on the exact same component model with imperative Flow UI builders:

```python
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def GreetingPanel(ui: FlowUI) -> None:
    ui.heading("Hello Flow UI!", level=1)
    name = ui.text_input(placeholder="Your name")
    ui.text(name)
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, AI agent usage, and pull request process.
For detailed technical reference (commands, invariants, and spec mapping), see [AGENTS.md](AGENTS.md).

## License

This project is licensed under the MIT License. See [LICENSE.txt](LICENSE.txt) for details.
