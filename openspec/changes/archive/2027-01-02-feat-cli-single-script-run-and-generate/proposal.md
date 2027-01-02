# Proposal: Zero-Config Single-Script Run and Generate

## Why

Developers trying WebComPy for a quick dashboard, prototype, or single-file report currently have to scaffold a full project directory (`webcompy_config.py`, `app/`, `router.py`) even when a single Python file would suffice. Adding `webcompy run <target>` and single-script `webcompy generate <target>` removes that setup friction while reusing the existing build, SSR, SSG, single-file HTML, and Pyodide runtime pipelines.

## What Changes

- Add `webcompy run <target>` to launch a zero-config dev server with hot reload enabled by default (`--no-reload`, `--port`, repeatable `--dep`, and build-override flags; `--config` is not accepted).
- Extend `webcompy generate [target]` to accept an optional single-script target (`<script.py>` or `<script.py>:<attr>`), `--dep`, and `--out <file.html>`, defaulting `--single-file` output to `./<stem>.html` while keeping project-mode behavior unchanged.
- Support PEP 723 `# /// script` `dependencies` and a strict `[tool.webcompy]` configuration table (9 keys: `dist`, `out`, `single_file`, `port`, `serve_all_deps`, `wasm_serving`, `runtime_serving`, `standalone`, `wheel_mode`).
- Auto-resolve script entrypoints (`:Attr`, `app`, or a single script-defined `@define_component()` / `@define_flow_component()` component), including fixing `__module__` preservation on `@define_flow_component()` wrappers so Flow UI components are discovered reliably.
- Run and build single scripts via an isolated temporary staging virtual package with OS user cache separation and direct-file output protection so the current working directory and sibling files are never wiped or polluted.
- Sync CLI documentation, quickstart guides, READMEs, `llms_preamble.md`, search index, and the CLI reference invariant test.

## Affected Behavior Boundaries

- `api`: New `webcompy run` command, extended `webcompy generate [target]` flags and output resolution, entrypoint resolution, PEP 723 parsing and `[tool.webcompy]` validation, and single-script hot reload.
- `contract`: Single-script isolated staging package, cache directory separation, and single-file output path contract in `single-file-html-output`.

## Known Issues Addressed

None of the tracked known issues in `openspec/config.yaml` (MD5 component IDs, `BrowserHistoryPort.__del__`, or module-level browser fallbacks) are modified by this change.

## Non-goals

- Changing `WebComPyBuildConfig` class defaults (such as `standalone=False`).
- Changing project-mode (`webcompy_config.py` / `--config`) `generate` output directories (`dist/` or `<dist>/index.html`).
- Adding external TUI or TOML parsing libraries (uses standard library `tomllib` only).
- Bundling sibling local modules (e.g., `import helper`), sibling `static/` directories, or sibling data files alongside a single script. Multi-file apps should migrate to `webcompy init`.
- Accepting single-script targets in `start`, `prebuild`, `lock`, or `inspect`.
