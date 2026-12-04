# webcompy

Core Python frontend framework for [PyScript](https://pyscript.net/) and browser/server dual-environment applications.

`webcompy` brings a reactive component model, declarative HTML elements, HTML/Markdown templates, client-side routing, dependency injection, typed HTTP/SSE/WebSocket/JSON-RPC clients, forms, i18n, and a first-party UI toolkit directly to Python.

## Companion Packages

All WebComPy distributions are versioned in lockstep:

- `webcompy` — Core browser & isomorphic framework (`Signal`, `Computed`, `@define_component`, `Router`, `WebComPyApp`, UI toolkit)
- `webcompy-server` (`webcompy[server]`) — Server-side rendering, HTML generation, prebuilt ASGI runtime, and JSON-RPC server dispatch
- `webcompy-cli` (`webcompy[cli]`) — Project scaffolding (`init`), dev/prod/prebuilt server (`start`), `prebuild`, static site generator (`generate`), and Playwright `inspect` CLI
- `webcompy-testing` (`webcompy[testing]`) — Headless `TestRenderer`, fake ports, ASGI test client, and browser test runner

## Documentation & Resources

- [Documentation](https://webcompy.net/documents/)
- [Installation Guide](https://webcompy.net/documents/getting-started/installation/)
- [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — bundles: [`llms-small.txt`](https://webcompy.net/llms-small.txt) / [`llms-full.txt`](https://webcompy.net/llms-full.txt)
- [Source Code & Discussions](https://github.com/kniwase/WebComPy)

## License

MIT License — see [LICENSE](LICENSE).
