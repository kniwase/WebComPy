---
title: Installation
description: How to install WebComPy and set up a project with uv or Poetry.
---

# Installation

## Prerequisites

- Python 3.12 or later.
- `uv` (recommended) or `Poetry` as the project package manager.

## Install with uv (Recommended)

Create a new project and set up dependencies using `uv`.

```bash
mkdir webcompy-project && cd webcompy-project
uv init
uv add webcompy-cli
uv run webcompy init
```

`webcompy init` launches an interactive wizard for authoring style (`elements`, `reactive-view`, or `flow`), boilerplate size, deployment mode, Pyodide serving, routing, and optional features. Pass `--yes` to accept defaults non-interactively (`python -m webcompy` remains available as an alias).

To try a single Python script without scaffolding a project or `pyproject.toml`, run `uv run webcompy run app.py` (dev server with hot reload) or `uv run webcompy generate app.py --single-file` (emits `./app.html`). Inline PEP 723 `# /// script` blocks can declare `dependencies` and `[tool.webcompy]` options; see the [CLI Reference](/documents/server/cli-reference).

## Browser dependencies

Browser dependencies are third-party packages loaded by Pyodide in the browser (for example `numpy` or `matplotlib` for demos). Declare them as an optional dependency group named `browser` in `pyproject.toml` so the CLI can resolve and lock them for the Pyodide runtime:

```toml
[project.optional-dependencies]
browser = ["numpy", "matplotlib"]
```

This step is optional — skip it if your app needs no third-party packages in the browser.

## Project configuration

`webcompy init` generates `webcompy_config.py`. For `ssg` and `ssr` with local Pyodide serving (the default), the generated config sets `standalone=True` so Pyodide assets are downloaded once and self-hosted on first build (pass `--pyodide-serving cdn` to use the CDN instead). The base shape is:

```python
# webcompy_config.py
import app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig, WebComPyServerConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=[],  # explicit browser package list (None = resolve from pyproject)
    dependencies_from=None,  # pyproject group to read browser deps from (e.g. "browser")
    standalone=True,  # self-hosted Pyodide assets (False for CDN / single-file)
    server=WebComPyServerConfig(port=8080),  # dev server and SSR serving options
)
```

- `app_module`: your application package — the `WebComPyApp` instance the CLI builds and serves.
- `dependencies`: an explicit list of browser packages. Leave `None` to resolve from `pyproject.toml` instead.
- `dependencies_from`: the `pyproject.toml` group those packages are read from. Set `"browser"` to use the `[project.optional-dependencies] browser` group above.
- `server`: serving-only options such as the dev server port. It never affects the browser bundle.

When you use the `browser` group, pair it with lockfile sync so `webcompy-lock.json` tracks that group:

```python
from webcompy_cli.config import LockfileSyncConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=None,
    dependencies_from="browser",
    lockfile_sync_config=LockfileSyncConfig(sync_group="browser"),
    server=WebComPyServerConfig(port=8080),
)
```

## Lock file & dev server

Generate the lock file and start the dev server:

```bash
uv run python -m webcompy lock
uv run python -m webcompy start --dev
```

Note: `webcompy lock --install` uses `uv pip` or `pip`, not `poetry install`. Use `webcompy lock --sync` to compare versions with `pyproject.toml`.

## Install with Poetry

If you prefer Poetry, use the following setup:

```bash
poetry new webcompy-project && cd webcompy-project
poetry add webcompy-cli
poetry run python -m webcompy init
```

Add browser dependencies to `[project.optional-dependencies]` in `pyproject.toml` (same as the uv setup above), then configure `webcompy_config.py` as shown above, and run:

```bash
poetry run python -m webcompy lock
poetry run python -m webcompy start --dev
```

Note: `webcompy lock --install` uses `uv pip` or `pip`, not `poetry install`. Use `webcompy lock --sync` to compare versions with `pyproject.toml`.

## Standalone HTML with PyScript (no CLI)

Because WebComPy runs on Pyodide, it also works on PyScript — which uses Pyodide under the hood — simply by listing `webcompy` as a package. To try component rendering and reactivity in a single HTML file without installing Python or the CLI locally, drop it into a plain `<script type="py">` page:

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

        def increment(_ev):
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

Serve the file over HTTP (for example, `python3 -m http.server`) and open it in your browser. This path covers core client-side rendering and reactivity (`app.run()`) only. Use the WebComPy CLI (`start`, `generate --single-file` for a CDN-backed single-file bundle, or `generate --standalone` for self-hosted offline assets) when you need Web Workers, SSR/SSG, hydration, or CLI-bundled UI CSS.
