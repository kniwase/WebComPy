# Design: Zero-Config Single-Script Run and Generate

## Architecture Overview

Single-script execution and generation reuse the existing ASGI dev server, build pipeline, and static site generator by staging the user's script inside a temporary virtual package:

```text
<staging_root>/
  _wc_script_app/
    __init__.py          # empty package marker
    static/              # empty static dir satisfying static_files_dir lookup
    _user_script.py      # verbatim copy of the user script
    app.py               # pure-webcompy wrapper resolving `app`
```

### Why This Staging Layout

1. **Verbatim source preservation**: Copying the user script unchanged preserves AST line numbers so `with reactive_view:` (`inspect.getsource()`) works in both CPython SSR and browser Pyodide.
2. **Existing server contract**: `webcompy_server` imports `{app_package_name}.app` and expects a `WebComPyApp` instance at `app`, so `_wc_script_app.app` satisfies the contract without server changes.
3. **Browser safety**: The generated `app.py` imports only `webcompy` (never `webcompy_cli`), allowing the same staged package to be zipped and loaded inside Pyodide.
4. **Isolation**: Keeping the staging directory under `tempfile.mkdtemp(prefix="webcompy-script-")` prevents sibling `.env` files, unrelated local modules, or stray data files in the script directory from leaking into secret scans, zip archives, or resource discovery.

## Component Auto-Discovery and Flow `__module__` Fix

`ComponentGenerator` stores the underlying setup callable on `self._component_def`. While `reactive_view._transform` preserves `rebuilt.__module__ = fn.__module__`, `define_flow_component()` in `packages/webcompy/src/webcompy/flow/_flow.py` copied `__name__` and `__qualname__` onto `_async_setup` and `_sync_setup` without copying `__module__`. Setting `_async_setup.__module__` and `_sync_setup.__module__` from `getattr(builder, "__module__", ...)` ensures that both `@define_component()` and `@define_flow_component()` report `__module__ == _user_script.__name__` while imported components from other modules are ignored.

## Cache and Lockfile Separation

`WebComPyBuildConfig` receives two internal `init=False, repr=False` dataclass fields:

- `_modules_dir: Path | None = field(default=None, init=False, repr=False)`
- `_lockfile_path: Path | None = field(default=None, init=False, repr=False)`

Using `init=False` keeps the public constructor signature, API reference generation, and `pydoclint` unchanged. `_build.py` resolves `modules_dir` and `lockfile_path` through those fields before falling back to `app_package_path`. In single-script mode:

- `_modules_dir` points to the OS user cache directory (`$XDG_CACHE_HOME/webcompy/script-cache` or `~/.cache/webcompy/script-cache` on Linux, `~/Library/Caches/webcompy/script-cache` on macOS, `%LOCALAPPDATA%\webcompy\script-cache` on Windows) so downloaded wheels and Pyodide assets are reused across runs without touching CWD.
- `_lockfile_path` points to `<staging_root>/webcompy-lock.json` so no lockfile is written next to the script.

## Safe Direct-File Output Design

In `_generate.py`, project mode remains unchanged. In single-script mode:

- **Direct file output** (`single_file=True` and resolved target is a file path, default `(Path.cwd() / f"{script_path.stem}.html").absolute()`): `output_file.parent.mkdir(parents=True, exist_ok=True)` runs and only `output_file` is written. `shutil.rmtree` is never called on `output_file.parent` because the default parent is CWD.
- **Directory output** (`single_file=False`, or `dist` resolved from CLI or `[tool.webcompy]`): `dist_dir` resolves as `(Path.cwd() / effective_dist).absolute()` rather than relative to the temporary staging directory. Before removing any existing directory, a guard rejects targets equal to CWD, any ancestor of CWD, or the filesystem root.

## PEP 723 Parsing and Precedence

`_script_runner.py` parses `# /// script` blocks using the PEP 723 regex and standard library `tomllib`.

- Only `type == "script"` blocks are read; multiple `script` blocks fail.
- `[tool.webcompy]` validates all 9 supported keys with fail-closed rejection for unknown keys or wrong types (explicitly rejecting `bool` for `port`, which must be an integer in `1..65535`).
- Dependency resolution merges PEP 723 `dependencies` with repeatable `--dep`, normalizes and deduplicates using `_parse_dependency_name` while preserving order, strips host packages (`webcompy`, `webcompy-cli`, `webcompy-server`, `webcompy-testing`) via `_norm_pkg_name`, and always assigns a `list[str]` (even `[]`, never `None`) to `build_config.dependencies` to bypass `pyproject.toml` discovery.
- Precedence is strictly `CLI > [tool.webcompy] > single-script defaults`. Cross-source override between `out` and `dist` is allowed (`[tool.webcompy] dist` + CLI `--out` resolves to file output; `[tool.webcompy] out` + CLI `--dist` resolves to directory output). Same-source simultaneous `out` and `dist` fails.

## Hot Reload Flow (`webcompy run`)

1. Stage the target script first and parse PEP 723 metadata from `staging.user_script_path` (single snapshot read), then eagerly load and validate the entrypoint and build config before starting uvicorn so errors exit immediately with code `1` and clean up staging.
2. Lock `port = cli_port or pep723.port or 8080`.
3. With `--no-reload`, build the ASGI app directly and invoke `uvicorn.run(..., reload=False)`.
4. With reload enabled (default), serialize `"script_target"` into `_DEV_SERVER_ARGS_ENV` and run a dedicated `_SingleFileReload` subclass of `uvicorn.supervisors.basereload.BaseReload` that tracks only the target script's `(st_mtime_ns, st_size)`. This avoids requiring `watchfiles` (not a default `webcompy-cli` dependency), avoids `StatReload`'s recursive directory scan, and prevents glob false matches against sibling or nested files with the same name.
5. On every reload inside `_create_dev_asgi_app()`, re-copy `_user_script.py`, re-parse PEP 723 and `[tool.webcompy]` from `staging.user_script_path` (preserving `locked_port`), clear `_wc_script_app*` from `sys.modules`, and rebuild the ASGI app.
6. In `finally`, restore `_DEV_SERVER_ARGS_ENV` and remove `<staging_root>`.

## Trade-offs & Alternatives

- **Direct import from script directory**: Rejected because sibling `.env` files, `pyproject.toml`, and unrelated modules would leak into secret scans, dependency discovery, and archive bundling.
- **Reloader relying on `reload_dirs`/`reload_includes` or optional `watchfiles`**: Rejected because default `webcompy-cli` installs omit `watchfiles`, causing uvicorn's `StatReload` fallback to ignore `reload_includes` and scan `script_path.parent` recursively (and `reload_includes` globs still risk matching nested same-named files). Subclassing `uvicorn.supervisors.basereload.BaseReload` (`_SingleFileReload`) reuses uvicorn's reloader lifecycle with zero new dependencies while watching only the target file's `(st_mtime_ns, st_size)`.
- **Public `modules_dir`/`lockfile_path` constructor args on `WebComPyBuildConfig`**: Rejected to avoid expanding the public configuration API for an internal single-script concern.
