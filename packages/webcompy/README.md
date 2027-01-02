# webcompy

Core Python frontend framework for [Pyodide](https://pyodide.org/) and browser/server dual-environment applications.

`webcompy` brings a reactive component model, the lowercase `webcompy.elements` view DSL, `with reactive_view:` control flow, the imperative `webcompy.flow` builder (`@define_flow_component()`), scoped styling via `webcompy.css` (`StyleSheet`), HTML/Markdown templates, and client-side routing directly to Python. It also includes isolated Web Workers (`WebWorker`, `WorkerPoolExecutor`), local-first APIs (`webcompy.files`, `use_indexed_db`, `webcompy.data`), dependency injection, typed HTTP/SSE/WebSocket/JSON-RPC clients, forms, i18n, and a first-party UI toolkit covering data tables, an inline editor, SVG charts, parameter forms, chat views, `Figure`/MathML, `CodeBlock`, and overlays.

## Companion Packages

All WebComPy distributions are versioned in lockstep:

- `webcompy` — Core browser and isomorphic framework (`Signal`, `Computed`, `@define_component()`, `webcompy.elements`, `webcompy.reactive_view`, `webcompy.flow`, `webcompy.css`, `Router`, `WebWorker` / `WorkerPoolExecutor`, `webcompy.files`, `use_indexed_db`, lazy `webcompy.data`, `WebComPyApp`, and the first-party UI toolkit)
- `webcompy-server` (`webcompy[server]`) — Server-side rendering, HTML generation, prebuilt ASGI runtime, JSON-RPC server dispatch, and `webcompy_server.data` (optional `webcompy-server[arrow]` / `webcompy[arrow]` for `pyarrow`)
- `webcompy-cli` (`webcompy[cli]`) — Project scaffolding (`init`), dev/prod/prebuilt server (`start`), `prebuild`, static site generator (`generate`, including `--single-file` and `--standalone`), and Playwright `inspect` CLI
- `webcompy-testing` (`webcompy[testing]`) — Headless `TestRenderer`, fake ports, ASGI test client, and browser test runner
- `webcompy[all]` — Installs `webcompy-server[arrow]`, `webcompy-cli`, and `webcompy-testing` together

## Documentation & Resources

- [Documentation](https://webcompy.net/documents/)
- [Installation Guide](https://webcompy.net/documents/getting-started/installation/)
- [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — bundles: [`llms-small.txt`](https://webcompy.net/llms-small.txt) / [`llms-full.txt`](https://webcompy.net/llms-full.txt)
- [Source Code & Discussions](https://github.com/kniwase/WebComPy)

## License

MIT License — see [LICENSE](LICENSE).
