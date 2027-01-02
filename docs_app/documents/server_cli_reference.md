---
title: CLI Reference
description: Complete command and flag reference for webcompy (and python -m webcompy), exit behavior, lockfile workflows, and browser inspection via webcompy inspect.
---

# CLI Reference

WebComPy exposes its development server, static site generator, scaffolding, dependency lockfile manager, and Playwright browser inspector through the `webcompy <subcommand>` console script (`python -m webcompy <subcommand>` remains a full alias). Inside a `uv`-managed project, prefix commands with `uv run` (`uv run webcompy ...`).

## Subcommands at a glance

| Command | Purpose | Key options |
|---|---|---|
| `webcompy run` | Run a single Python script in dev mode with hot reload | `--no-reload`, `--port`, `--dep`, serving overrides |
| `webcompy start` | Run the dev, production, or prebuilt ASGI server | `--dev`, `--prebuilt`, `--no-serve-assets`, `--port`, `--config`, serving overrides |
| `webcompy prebuild` | Materialize deployable prebuilt artifacts and optional Python manifest | `--out`, `--prerender`, `--emit-python`, `--embed-resources`, `--config` |
| `webcompy generate` | Pre-render routes or build a single script into static output | `[target]`, `--dist`, `--out`, `--dep`, `--single-file`, `--config`, serving overrides |
| `webcompy init` | Scaffold a project interactively or via flags | `[directory]`, `--style`, `--boilerplate`, `--mode`, `--pyodide-serving`, `--router`, `--yes`, `--force` |
| `webcompy lock` | Resolve, export, verify, or install browser dependencies | `--config`, `--export`, `--sync`, `--install` |
| `webcompy inspect` | Launch servers and inspect or evaluate pages in Chromium | `serve`, `stop`, `screenshot`, `console`, `query`, `click`, `navigate`, `verify`, `pyexec` |

Running `webcompy` with no subcommand prints top-level help and exits. Passing `--help` on `webcompy`, any subcommand, or any `inspect` sub-subcommand prints usage for that parser.

## Server and build commands

### `run`

Runs a single Python script (`<script.py>` or `<script.py>:<attr>`) in development mode with hot reload enabled by default, without requiring `webcompy_config.py` or `pyproject.toml`. If `:attr` is omitted, `app` (`WebComPyApp`) takes priority; otherwise a single script-defined `@define_component()` or `@define_flow_component()` component is wrapped into a `WebComPyApp` automatically (imported components are ignored).

The script runs from an isolated temporary staging package, with cached wheels and runtime assets stored in the OS user cache directory (`~/.cache/webcompy/script-cache` or `$XDG_CACHE_HOME/webcompy/script-cache` on Linux, `~/Library/Caches/webcompy/script-cache` on macOS, `%LOCALAPPDATA%\webcompy\script-cache` on Windows) and the lockfile isolated inside staging.

| Flag | Values / type | Description |
|---|---|---|
| `--no-reload` | flag | Disable hot-reload file watching |
| `--port` | `int` | Server port (`1`–`65535`; overrides `[tool.webcompy].port` and default `8080`) |
| `--dep` | `str` (repeatable) | Extra browser dependency specifier merged with PEP 723 `dependencies` |
| `--serve-all-deps` | flag | Bundle all pure-Python dependencies into the app wheel (default) |
| `--no-serve-all-deps` | flag | Load CDN-available pure-Python dependencies from Pyodide CDN |
| `--wasm-serving` | `cdn` or `local` | Override where WASM wheels load from |
| `--runtime-serving` | `cdn` or `local` | Override where Pyodide runtime files load from |
| `--standalone` | flag | Enable standalone local asset serving (`serve_all_deps=True` plus local defaults) |
| `--no-standalone` | flag | Disable standalone mode (CDN defaults) |
| `--wheel-mode` | `bundled` or `split` | Package core framework together with app or as a separate wheel |

Hot reload watches only the target script file. On each reload, PEP 723 `dependencies` and `[tool.webcompy]` options are re-parsed while the listening port remains fixed to the startup value. If `[tool.webcompy]` sets `single_file = true`, `run` prints a warning and continues in standard dev-server mode.

### `start`

Starts the uvicorn ASGI server for your application (`run_server`). By default it serves in production mode on the port configured in `WebComPyServerConfig` (default `8080`); passing `--dev` switches the server to hot-reload mode with `/_webcompy_reload` Server-Sent Events enabled and `uvicorn(..., reload=True)`.

| Flag | Values / type | Description |
|---|---|---|
| `--dev` | flag | Enable development mode with hot reload |
| `--port` | `int` | Override `WebComPyServerConfig.port` |
| `--config` | `str` | Dotted import path to config module (for example `my_project.webcompy_config`) |
| `--serve-all-deps` | flag | Bundle all pure-Python dependencies into the app wheel (default) |
| `--no-serve-all-deps` | flag | Load CDN-available pure-Python dependencies from Pyodide CDN |
| `--wasm-serving` | `cdn` or `local` | Override where WASM wheels load from |
| `--runtime-serving` | `cdn` or `local` | Override where Pyodide runtime files load from |
| `--standalone` | flag | Enable standalone local asset serving (`serve_all_deps=True` plus local defaults) |
| `--no-standalone` | flag | Disable standalone mode (CDN defaults) |
| `--wheel-mode` | `bundled` or `split` | Package core framework together with app or as a separate wheel |
| `--prebuilt [DIR]` | Build dir / `WEBCOMPY_PREBUILT_DIR` / config `prebuild_dir` | Serve prebuilt artifacts with O(1) manifest validation (`mode="prod"` only) |
| `--no-serve-assets` | flag | Skip serving static/framework assets and pre-rendered HTML from Python (for CDN / edge offload with `--prebuilt`) |

`--serve-all-deps` / `--no-serve-all-deps` are mutually exclusive, as are `--standalone` / `--no-standalone`. `--prebuilt` cannot be combined with `--dev` or build-time options (`--standalone`, `--no-standalone`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--wheel-mode`). CLI flags override values read from `webcompy_config.py`.

When the app registers Web Workers with `entrypoint=`, `start` (without `--prebuilt`) validates each entrypoint at startup and serves the generated bootstrap scripts at `/_webcompy-worker/`. An invalid entrypoint stops the server with an error instead of failing later in the browser. Entrypoints that belong to an external `package_path` worker package are validated by reading their source, which rejects missing attributes and import-time `run_worker()` calls without importing the worker's dependencies. In dev mode, edits inside an external worker package directory reload the server just like edits to the application package.

### `generate`

Runs static site generation (`generate_static_site`) through an in-process `httpx.ASGITransport` client, writing pre-rendered HTML, framework stylesheets, package wheels, allowed resources, copied `static/` files, local runtime/WASM assets (when configured), generated Web Worker bootstrap scripts under `_webcompy-worker/` (when entrypoint workers are registered), per-worker dependency archives such as `_webcompy-app-package/worker_{slug}_deps-0+sha.<hash8>.zip` (when `WebComPyBuildConfig.workers` declares dependencies or an external package), and optional PWA files into the output directory (`dist` by default).

Pass an optional positional `[target]` (`<script.py>` or `<script.py>:<attr>`) to build a single Python script without `webcompy_config.py` or `pyproject.toml`. In single-script mode, `--single-file` emits `./<stem>.html` relative to the current working directory without creating `dist/` or deleting sibling files, `--out <file.html>` writes to an explicit file path (creating parent directories without removing sibling files), and `--dist <dir>` writes to `./<dir>/` (or `./<dir>/index.html` with `--single-file`). Project mode (no `[target]`) is unchanged and rejects `--out` and `--dep`.

| Flag | Values / type | Description |
|---|---|---|
| `--dist` | `str` | Override output directory path (cannot combine with `--out`) |
| `--out` | `str` | Output HTML file path for single-script `--single-file` mode (resolved relative to CWD when not absolute) |
| `--dep` | `str` (repeatable) | Extra browser dependency specifier for single-script mode |
| `--single-file` | flag | Emit a self-contained single HTML file with inline JS, CSS, manifest, and Base64 archives (requires CDN Pyodide and hash or routerless routing) |
| `--config` | `str` | Dotted import path to config module (project mode only; cannot combine with `[target]`) |
| `--serve-all-deps` | flag | Bundle all pure-Python dependencies into the app wheel (default) |
| `--no-serve-all-deps` | flag | Load CDN-available pure-Python dependencies from Pyodide CDN |
| `--wasm-serving` | `cdn` or `local` | Override where WASM wheels load from |
| `--runtime-serving` | `cdn` or `local` | Override where Pyodide runtime files load from |
| `--standalone` | flag | Enable standalone local asset serving |
| `--no-standalone` | flag | Disable standalone mode |
| `--wheel-mode` | `bundled` or `split` | Package core framework together with app or as a separate wheel |

Single scripts may declare inline PEP 723 metadata using a `# /// script` block with `dependencies` and an optional `[tool.webcompy]` table (`dist`, `out`, `single_file`, `port`, `serve_all_deps`, `wasm_serving`, `runtime_serving`, `standalone`, `wheel_mode`). Host packages (`webcompy`, `webcompy-cli`, `webcompy-server`, `webcompy-testing`) are excluded automatically from browser dependencies. Unknown keys, invalid types, same-table `out` + `dist`, and resolving `out` when `single_file` is `false` fail with an error. Precedence is CLI flags > `[tool.webcompy]` > single-script defaults (cross-source overrides between `out` and `dist` are allowed).

```python
# /// script
# dependencies = ["webcompy", "numpy"]
#
# [tool.webcompy]
# single_file = true
# out = "report.html"
# port = 8000
# ///
```

| Mode | Command / config | Output path |
|---|---|---|
| Project (unchanged) | `webcompy generate` | `<app_package_path>/dist/` |
| Project (unchanged) | `webcompy generate --single-file` | `<app_package_path>/dist/index.html` |
| Project (unchanged) | `webcompy generate --single-file --dist public` | `./public/index.html` |
| Single script (`single_file=True`) | `webcompy generate app.py --single-file` | `./app.html` |
| Single script (`single_file=True`) | `webcompy generate app.py --single-file --out reports/out.html` | `./reports/out.html` |
| Single script (`single_file=True`) | `webcompy generate app.py --single-file --dist public` | `./public/index.html` |
| Single script (SSG) | `webcompy generate app.py` | `./dist/` |
| Single script (SSG) | `webcompy generate app.py --dist public` | `./public/` |

### `init`

Scaffolds a WebComPy project in `[directory]` (default `.`). In an interactive terminal without `--yes`, `init` runs a hybrid wizard that prompts only for omitted, compatible options with inline hints and a focused detail pane on ANSI terminals (falling back to numbered prompts when ANSI is unavailable). Pressing `Ctrl+C` restores terminal state and exits with code `130`. In non-TTY environments, pass `--yes` or all required flags; otherwise `init` exits with code `1`.

| Flag | Values / type | Description |
|---|---|---|
| `--style` | `elements`, `reactive-view`, `flow` | Authoring style (default `elements` with `--yes`). Three equal authoring styles: `elements` uses `repeat()`/`switch()`, `reactive-view` adds `with reactive_view:`, and `flow` uses `@define_flow_component()`/`FlowUI` |
| `--boilerplate` | `minimal`, `standard`, `showcase` | Template size (default `standard` with `--yes`) |
| `--mode` | `ssg`, `ssr`, `single-file` | Deployment mode (default `ssg` with `--yes`). `ssr` writes `prerender="static"`; `single-file` requires `--pyodide-serving cdn`, forbids `--router history` and `--pwa` |
| `--pyodide-serving` | `local`, `cdn` | Pyodide asset delivery. `local` (recommended for `ssg`/`ssr`) writes `standalone=True` in generated `webcompy_config.py`; `cdn` is required for `single-file` |
| `--router` | `history`, `hash`, `none` | Routing mode (default `none` for `minimal`/`single-file`, `hash` for `single-file` + `showcase`, else `history`) |
| `--pwa` / `--no-pwa` | flag pair | Include or omit `PWAConfig` in `webcompy_config.py` (disallowed for `single-file`) |
| `--worker` / `--no-worker` | flag pair | Include or omit the sample `app/workers/compute.py` Web Worker and `app.workers.register(...)` wiring |
| `--pyproject` / `--no-pyproject` | flag pair | Generate or skip a minimal `pyproject.toml` (default on when absent; existing `pyproject.toml` is preserved unless both `--pyproject` and `--force` are passed) |
| `--port` | `int` | Default port written to `WebComPyServerConfig` (default `8080`) |
| `-y`, `--yes` | flag | Accept defaults for omitted options and skip interactive prompts |
| `--force` | flag | Overwrite existing project files without prompting |

`--yes` only accepts prompt defaults, while `--force` permits overwriting existing files. After generation, `init` prints a summary, mode-specific next steps (including a note that the first build downloads Pyodide assets locally when `--pyodide-serving local`), and a one-line command to reproduce the setup non-interactively.

### `prebuild`

Materializes wheels, Pyodide runtime assets (when standalone), package resources, static routes, `prerender`-selected HTML files, PWA assets, Web Worker bootstrap scripts (`public/_webcompy-worker/`, listed in `worker_scripts`), per-worker dependency archives (listed in `worker_dep_archives`), and `prebuild.json` into a deployable artifact directory via atomic staging (never touching existing artifacts if the build fails).

| Option | Default | Description |
|---|---|---|
| `--out` | `config.prebuild_dir` (`".webcompy-build"`) | Output directory for materialized artifacts (resolved relative to CWD when passed on CLI) |
| `--prerender` | `config.prerender` (`"none"`) | Prerender depth policy: `"none"` (SSR shell only), `"static"` (static routes / explicit opt-ins), or `"all"` (every concrete route plus `404.html`) |
| `--emit-python` | `None` | Write a standalone Python module defining `PREBUILD: PrebuildManifest` for zero-filesystem runtimes (such as Cloudflare Workers Python) |
| `--embed-resources` / `--no-embed-resources` | `--embed-resources` | Include or omit allow-listed resource bytes inside the emitted Python manifest module |
| `--config` | Auto-detected | Path or dotted module of `WebComPyBuildConfig` |
| `--standalone` / `--no-standalone` | From config | Bundle Pyodide runtime files locally |
| `--serve-all-deps` / `--no-serve-all-deps` | From config | Include/exclude `pyproject.toml` dependencies as wheels |
| `--wasm-serving` | From config | Override where WASM wheels load from (`"cdn"` or `"local"`) |
| `--runtime-serving` | From config | Override where Pyodide runtime files load from (`"cdn"` or `"local"`) |
| `--wheel-mode` | From config (`"bundled"`) | Package core framework together with app (`"bundled"`) or separately (`"split"`) |

### `lock`

Resolves and validates `webcompy-lock.json` (`lock_command`) next to your app package directory, or runs lockfile export/verification workflows against `requirements.txt` and `pyproject.toml`.

| Flag | Values / type | Description |
|---|---|---|
| `--config` | `str` | Dotted import path to config module |
| `--export` | flag | Export locked pure-Python and WASM package pins to `requirements.txt` and record `requirements_path` if unset |
| `--sync` | flag | Compare `webcompy-lock.json` against `requirements.txt` and `pyproject.toml` |
| `--install` | flag | Export `requirements.txt` and install pinned packages via `uv pip install` or `python -m pip install` |

`--export`, `--sync`, and `--install` are mutually exclusive and require an existing `webcompy-lock.json` (run `python -m webcompy lock` first if missing).

Per-worker dependencies from `WebComPyBuildConfig.workers` are locked in the `"workers"` section of `webcompy-lock.json`. Resolution reads each worker's `dependencies`, or its `dependencies_from` group in `pyproject.toml` (the external project's own `pyproject.toml` when `package_path` is set). Export and install include the union of main and worker pins, and the sync report compares each worker with its own dependency list.

## Inspect subcommands

`python -m webcompy inspect <subcommand>` drives Playwright Chromium headlessly and emits structured JSON on stdout (so scripts and AI tools can parse results cleanly). Installing Playwright is required (`pip install playwright` followed by `playwright install chromium`).

### Server lifecycle: `serve` and `stop`

`inspect serve` launches a detached server process, waits up to 10 seconds for HTTP readiness, records PID metadata under `.tmp/webcompy-inspect/<port>.pid`, and prints `{"port": ..., "url": ..., "pid": ..., "source": "app" | "ssg"}`.

| Subcommand | Positional args | Options | Description |
|---|---|---|---|
| `serve` | — | `--source` (`app` or `ssg`), `--dist`, `--config`, `--dev`, `--port`, `--runtime-serving` | Start an app server or static file server for `dist/` |
| `stop` | `port` (`int`) | `--timeout` (`int`, default `10`) | Send SIGTERM (then SIGKILL after timeout) and remove `.pid`/`.log` files |

Constraints enforced by `inspect serve`:

- `--source=ssg` requires `--dist <dir>` and disallows `--dev` and `--runtime-serving`.
- `--source=app` disallows `--dist`.
- `--port 0` automatically binds an ephemeral free TCP port.

### DOM, console, and interaction checks

All browser-backed `inspect` actions support `--wait-for <selector>` (30s timeout) to wait until Pyodide hydrates or an async route renders before executing the check.

| Subcommand | Positional args | Options | Output / contract |
|---|---|---|---|
| `screenshot` | `url` | `--selector`, `--full-page`, `--output`, `--wait-for` | Writes PNG to `--output` (`{"output", "size"}`) or returns base64 JSON (`{"screenshot"}`) |
| `console` | `url` | `--level` (`error`, `warning`, `info`, `log`, `debug`; default `warning`), `--wait` (ms, default `5000`), `--wait-for` | Captures console entries at or above severity into `{"messages": [...]}` |
| `query` | `url`, `selector` | `--property` (`text`, `html`, `attr:NAME`, `visible`, `count`; default `text`), `--wait-for` | Returns `{"results": [...]}` |
| `click` | `url`, `selector` | `--wait-for` | Clicks element, waits up to 10s for `--wait-for`, prints `{"clicked": true, "selector": ...}` |
| `navigate` | `url`, `path` | `--wait-for` | Navigates to normalized URL + path and prints `{"current_url", "title"}` |
| `verify` | `url` | `--expect` (repeatable), `--wait-for` | Evaluates assertions (waits 5s if `--wait-for` omitted), prints `{"passed", "failed"}` |

Supported `--expect` expressions for `inspect verify`:

- `selector=exact text` and `selector*=substring`
- `selector:visible` and `selector:attr:name=value` (use `:attr:` when attribute selectors contain `=`)
- `console:no-error` and `console:no-level=LEVEL`

### In-browser Python evaluation: `pyexec`

`python -m webcompy inspect pyexec` launches a self-contained browser test harness session (serving `/testharness`), waits for the Pyodide interpreter sentinel (`html[data-webcompy-test-ready='1']`, 120s startup timeout), and evaluates Python code inside the real Pyodide runtime, printing JSON with `stdout`, `stderr`, `result_repr`, `console_error_delta`, `exc_type`, and `traceback`.

| Positional / flag | Type | Description |
|---|---|---|
| `code` | optional `str` | Inline Python snippet for single-shot evaluation |
| `--file` | `str` | Path to a Python file to evaluate |
| `--repl` | flag | Persistent stdin loop evaluating one line per turn until EOF |
| `--repl-timeout` | `int` (default `300`) | Idle timeout in seconds between REPL lines |
| `--wait-for` | `str` | Optional CSS selector to await before evaluating |

`pyexec` always runs inside its isolated harness session and never attaches to a running `webcompy start` server process.

## Exit codes and automation contracts

| Exit code | Meaning |
|---|---|
| `0` | Command completed cleanly, `inspect verify` passed all assertions, or `inspect pyexec --repl` reached EOF |
| `1` | Missing `webcompy-cli` or `playwright`, invalid config/lockfile, server startup or stop error, missing target selector, unknown `--property`, or at least one failed assertion in `inspect verify` |
| `2` | Invalid argparse invocation or invalid `inspect pyexec` flag combination (`--repl` with `code`/`--file`, both `code` and `--file`, nonexistent `--file`, or missing all three) |
| `124` | `inspect pyexec --repl` idle timeout exceeded (`--repl-timeout`) |
| `130` | `init` or `inspect pyexec --repl` interrupted by `SIGINT` |

When any unexpected exception occurs during `build` or `generate`, `generate_static_site` propagates it cleanly rather than shipping partial output when static pages fail pre-rendering.

## Worked examples

### Local development server on a custom port

```bash
uv run python -m webcompy start --dev --port 8000 --config my_app.webcompy_config
```

### Static production build with local runtime assets

```bash
uv run python -m webcompy generate --config my_app.webcompy_config --standalone --dist ./public
```

### Build-once prebuild and read-only serving

```bash
# Materialize wheels, assets, static routes, and selected pre-rendered HTML
uv run python -m webcompy prebuild --config my_app.webcompy_config --prerender static

# Serve prebuilt artifacts without build-time resolution or disk writes
uv run python -m webcompy start --config my_app.webcompy_config --prebuilt

# Emit a standalone Python manifest outside app_package_path for zero-filesystem runtimes (e.g. Cloudflare Workers Python)
uv run python -m webcompy prebuild --config my_app.webcompy_config --prerender all --emit-python prebuilt_manifest.py
```

### Lock, audit against pyproject.toml, and export pinned requirements

```bash
uv run python -m webcompy lock --config my_app.webcompy_config
uv run python -m webcompy lock --sync --config my_app.webcompy_config
uv run python -m webcompy lock --export --config my_app.webcompy_config
```

### Headless browser inspection workflow with `inspect`

Start an ephemeral app server, wait for hydration, verify assertions and console cleanliness, run a quick Pyodide check, and stop the server cleanly:

```bash
uv run python -m webcompy inspect serve --source app --config my_app.webcompy_config --port 0
uv run python -m webcompy inspect verify http://localhost:PORT/ --wait-for "#webcompy-app" --expect "h1=Dashboard" --expect "console:no-error"
uv run python -m webcompy inspect pyexec "from webcompy.signal import Signal; s = Signal(2); s.value += 3; s.value"
uv run python -m webcompy inspect stop PORT
```

## Next steps

- Configure the fields those flags override in [Project Configuration](/documents/server/project-configuration).
- Understand how `start --dev`, `start`, and `generate` share the SSR pipeline in [SSR & SSG](/documents/advanced/ssr-and-ssg).
- Compare CDN, standalone, and wheel-packaging options in [Serving Modes](/documents/server/serving-modes).
- Run fast browserless component and ASGI tests before reaching for Chromium in [Testing](/documents/server/testing).
- Full API: [Server, CLI, RPC & Ports API](/documents/api/server-and-cli).
