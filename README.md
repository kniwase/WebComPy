# WebComPy

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md)
[![ja](https://img.shields.io/badge/lang-ja-green.svg)](README.ja.md)

## What is WebComPy
[WebComPy](https://github.com/kniwase/WebComPy) is a Python frontend framework for [PyScript](https://github.com/pyscript/pyscript). It brings a reactive component model to the browser — entirely in Python.

### Features

- **Component-based declarative rendering** — Define UI components as pure Python functions with `@define_component()`
- **Flow UI (imperative builder)** — Top-down `webcompy.flow` / `@define_flow_component()` pages with auto-wired signals, fully interoperable with declarative components
- **Reactive state management** — `Signal`, `Computed`, `ReactiveList`, `ReactiveDict` with automatic DOM diffing
- **Built-in router** — History and hash mode routing with path parameters
- **Dependency Injection** — `provide()` / `inject()` pattern for scoped services
- **Async rendering pipeline** — `async` lifecycle hooks, `AsyncResult`, composable async data fetching
- **HTTP Client** — Browser-native fetch wrapper with async/await
- **Plugin system** — Extend apps via `WebComPyPlugin` base class
- **UI Toolkit** — Theme system (light/dark), `CodeBlock` component, CSS design tokens
- **Data Layer & Local-First SQLite** — Declarative `QueryContract`/`MutationContract`/`StreamingQueryContract`, SWR + IndexedDB cache, and browser-resident `SqliteWorkerConnection` (`webcompy.data`, lazy PEP 562 submodule of `webcompy`), plus CPython PEP 249 `DBAPIConnection`, `AsyncClientConnection`, fail-closed `ServerCacheStore`, and `DataServerPlugin` (`webcompy_server.data` in `webcompy-server`)
- **Testing module** — `TestRenderer` and fake ports for browserless component testing — requires `webcompy-testing`
- **Inspector CLI** — Screenshot, console log, DOM query, click, and navigation in headless browser
- **CLI tools** — Project scaffolding (`init`), dev server (`start`), Static Site Generator (`generate`) — requires `webcompy-cli`
- **Type annotations** — Full type hints with `.pyi` stubs

## Get started

### Use in PyScript

```html
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <script
    type="module"
    src="https://pyscript.net/releases/2026.7.3/core.js">
  </script>
</head>
<body>
  <div id="webcompy-app"></div>
  <script type="py" config='{"packages": ["webcompy"]}'>
    from webcompy.app import WebComPyApp, WebComPyAppConfig
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import button, div, p
    from webcompy.signal import Signal

    @define_component("counter-app")
    def CounterApp(context: ComponentContext[None]):
        count = Signal(0)

        def increment(ev):
            count.value += 1

        return div[
            p["Count: ", count],
            button(on_click=increment)["+1"],
        ]

    app = WebComPyApp(
        root_component=CounterApp,
        config=WebComPyAppConfig(hydrate=False),
    )
    app.run()
  </script>
</body>
</html>
```

Serve the file with any HTTP server and open it in a browser.
No Python installation required on your machine — PyScript runs entirely in the browser.

### Develop with the CLI

**uv (recommended)**

```bash
uv init my-project && cd my-project
uv add webcompy-cli
uv run python -m webcompy init       # create project structure
uv run python -m webcompy start --dev # launch dev server with hot-reload
uv run python -m webcompy generate   # build static site
```

**poetry**

```bash
poetry new my-project && cd my-project
poetry add webcompy-cli
poetry run python -m webcompy init   # create project structure
poetry run python -m webcompy start --dev  # launch dev server with hot-reload
poetry run python -m webcompy generate     # build static site
```

**pip**

```bash
mkdir my-project && cd my-project
pip install webcompy-cli
python -m webcompy init              # create project structure
python -m webcompy start --dev       # launch dev server with hot-reload
python -m webcompy generate          # build static site
```

### Testing

```bash
pip install webcompy-testing
```

## Documents and Demos
- [webcompy.net](https://webcompy.net/)
    * [Documentation](https://webcompy.net/documents/)
    * [Data & Local SQLite Guides](https://webcompy.net/documents/advanced/data-contracts-and-cache)
    * [Flow UI Guide](https://webcompy.net/documents/basic/flow-ui)
    * [Live Examples](https://webcompy.net/documents/examples/todo)
    * [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — index only; single-file bundles: [compact (`llms-small.txt`)](https://webcompy.net/llms-small.txt) / [full (`llms-full.txt`)](https://webcompy.net/llms-full.txt)
    * [Source codes](https://github.com/kniwase/WebComPy/tree/main/docs_app/)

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

Prefer top-down authoring? The same component model also accepts imperative Flow UI builders:

```python
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def GreetingPanel(ui: FlowUI) -> None:
    ui.heading("Hello Flow UI!", level=1)
    name = ui.text_input(placeholder="Your name")
    ui.text(name)
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, AI agent usage, and PR process.
For detailed technical reference (commands, invariants, spec mapping), see [AGENTS.md](AGENTS.md).

## License
This project is licensed under the MIT License, see the LICENSE.txt file for details.
