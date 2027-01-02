# webcompy-cli

Command-line tooling, development/production ASGI server, build-once prebuild pipeline, static site generator, and browser inspection CLI for [WebComPy](https://github.com/kniwase/WebComPy).

Invoke via `webcompy <command>` (or `python -m webcompy <command>`):

- `init` — Scaffold a new WebComPy project interactively or with orthogonal flags (`--style`, `--boilerplate`, `--mode`, `--pyodide-serving`, `--router`, `--pwa`, `--worker`, `--pyproject`, `--yes`, `--force`)
- `lock` — Resolve and synchronize browser dependencies (`webcompy-lock.json`)
- `start` — Run the development (`--dev`), production, or prebuilt (`--prebuilt`) server
- `prebuild` — Materialize deployable bundles, wheels, and prerendered HTML once (`PrebuildManifest`)
- `generate` — Export a complete static site (SSG) with wheels, assets, and optional PWA service worker; pass `--single-file` to emit a CDN-backed single-file `index.html`, or `--standalone` to bundle local runtime and WASM assets for offline serving
- `inspect` — Headless Playwright inspection (`serve`, `screenshot`, `console`, `query`, `click`, `navigate`, `verify`, `pyexec`) — install with `webcompy-cli[inspect]`

This distribution is versioned in lockstep with `webcompy` and `webcompy-server`.

## Documentation & Resources

- [Documentation](https://webcompy.net/documents/)
- [CLI Reference](https://webcompy.net/documents/server/cli-reference/)
- [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — bundles: [`llms-small.txt`](https://webcompy.net/llms-small.txt) / [`llms-full.txt`](https://webcompy.net/llms-full.txt)
- [Source Code & Discussions](https://github.com/kniwase/WebComPy)

## License

MIT License — see [LICENSE](LICENSE).
