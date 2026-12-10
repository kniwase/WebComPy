# Design

## Context

Archived changes `feat-worker-config-merge` and `feat-worker-per-worker-dependencies` established `<meta name="webcompy-worker-configs">`, `WorkerBuildConfig` (`dependencies`, `dependencies_from`, reserved `package_path=None`), lockfile v2 optional `"workers"`, per-worker dependency archives (`_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip`) extracted into `./_wc_worker_deps/*`, `./_wc_worker_deps` `sys.path[:0]` bootstrap injection, `PrebuildManifest` (`schema_version = 1`) `worker_dep_archives` tracking, and `pwa.py` `precache_runtime` gating.

In `webcompy-cli` today:
- `resolve_worker_dependencies()` fails fast whenever `WorkerBuildConfig.package_path is not None`.
- `_validate_entrypoint_source()` in `packages/webcompy-cli/src/webcompy_cli/_workers.py` only validates source paths when `module.split(".")[0] == app_package_path.name`, skipping checks for external packages, and does not statically inspect attribute bindings or unguarded `run_worker()` calls.
- `run_server()` in `packages/webcompy-cli/src/webcompy_cli/_server.py` passes `reload_dirs=[str(build_config.app_package_path)]` to `uvicorn.run()`, missing edits in external worker directories.

For motivation, see [proposal.md](./proposal.md).

## Goals / Non-Goals

**Goals:**
- Resolve external worker package directories (`direct`, `src/<pkg>`, flat `<pkg>`) from `WorkerBuildConfig.package_path` with strict overlap, name-collision, and pure-Python validation.
- Resolve external worker third-party dependencies from each worker's own `pyproject.toml` (filtering `"webcompy"`, main app name, and self package names), respecting `dependencies` overrides and `dependencies_from` optional groups, and supporting `webcompy lock --sync`.
- Bundle external worker package source files (plus deduplicated worker pure-Python deps) into existing `worker_{slug}_deps-0+sha.{hash8}.zip` archives so zero changes to `webcompy` core, `webcompy-server`, `PrebuildManifest`, or PWA formats are needed.
- Add non-executing static `ast.parse()` validation for external worker entrypoints and include external worker directories in dev-server `reload_dirs`.

**Non-Goals:**
- Spawning per-worker `uv`/`pip` subprocesses or parsing `[tool.uv.sources]` path/git overrides outside the active environment.
- Bundling native compiled extension binaries directly from `package_path`.
- Supporting MicroPython or authoring tutorial guides/`docs_app/` showcase demos (left for follow-up docs work).

## Architecture & Data Flow

```text
  [uv workspace / multi-package layout]
    packages/shared_contracts/   (shared dataclasses + RPC Procedure definitions)
    packages/main_app/           (app.py, webcompy_config.py; zero heavy worker deps)
    packages/chart_worker/       (pyproject.toml, src/chart_worker/worker.py)
         │
         ▼ WebComPyBuildConfig(workers={"chart": WorkerBuildConfig(package_path="../chart_worker")})
    1. resolve_worker_package_layout() -> ("chart_worker", Path(".../src/chart_worker"))
       - validates non-overlapping paths, non-clashing names, no .so/.pyd/.dylib
    2. resolve_worker_dependencies() / sync()
       - reads ../chart_worker/pyproject.toml (or optional group / explicit dependencies)
       - strips {"webcompy", norm(app_package_path.name), norm(worker_pkg), norm(project.name)}
    3. resolve_build_artifacts()
       - union loop over (set(lockfile.workers) | set(worker_package_dirs))
       - prepends (worker_pkg, worker_pkg_dir) to worker_chart_deps-0+sha.<hash8>.zip
       - passes worker_package_dirs to resolve_worker_scripts()
    4. resolve_worker_scripts()
       - AST-checks syntax, attribute binding/re-export, and no unguarded top-level run_worker()
    5. run_server(dev=True)
       - adds deduplicated resolved external worker dirs to uvicorn reload_dirs
```

## Decisions

### 1. Path Resolution, Layout Discovery, and Safety Validation (`_lockfile_sync.py` / `_build_config.py`)
Add `WorkerPackageLayout(worker_name: str, root_dir: pathlib.Path, pkg_name: str, pkg_dir: pathlib.Path, pyproject_path: pathlib.Path | None)` and `resolve_worker_package_layouts(build_config, *, app=None) -> dict[str, WorkerPackageLayout]`:
- **Path anchoring**: Relative `package_path` values resolve against `build_config.app_package_path` (`(app_package_path / raw_path).resolve()`), matching `LockfileSyncConfig.requirements_path`.
- **Layout discovery order**:
  1. Direct import package: if `(root / "__init__.py").is_file()`, then `pkg_name = root.name`, `pkg_dir = root`, `pyproject_path = (root / "pyproject.toml")` if file else `(root.parent / "pyproject.toml")` if `(root.parent / "pyproject.toml").is_file()` else `(root.parent.parent / "pyproject.toml")` when residing under `src/` (only walking up cleanly for `pyproject.toml`, defaulting to `root.parent / "pyproject.toml"` when `root.parent.name != "src"` else `root.parent.parent / "pyproject.toml"`).
  2. `src/` layout: inspect subdirectories under `root / "src"` containing `__init__.py` (excluding pruned dirs).
  3. Flat package layout: inspect immediate subdirectories under `root` containing `__init__.py` (excluding pruned dirs like `tests`, `.venv`, `.git`, `.webcompy_modules`).
  - When `src/` or flat layout finds multiple candidate packages, disambiguate first using the worker entrypoint's top-level module prefix (if declared on the matching `WebWorker`), then normalized `[project].name` from `root / "pyproject.toml"`; if still ambiguous or empty, raise `WebComPyCliException`.
- **Safety & isolation invariants**:
  - Verify `pkg_dir` is pure Python using `_is_pure_python_package(pkg_dir)` (reject `.so`/`.pyd`/`.dylib`).
  - Reject self or ancestor/descendant overlap between `pkg_dir` and `app_package_path` (neither may equal nor contain the other).
  - Reject `_norm_pkg_name(pkg_name) in {"webcompy", _norm_pkg_name(app_package_path.name)}` and check for collisions when combining multiple external packages only inside distinct worker scopes (each worker gets its own `.zip`).
- **Alternative rejected**: Requiring explicit `package_name` or forcing `src/`-only layouts would reject common flat single-package worker directories.

### 2. Worker `pyproject.toml` Dependency Resolution & Self-Filtering
When `package_path` is provided:
- **Precedence**:
  1. Explicit `WorkerBuildConfig.dependencies`: used verbatim (skipping worker `pyproject.toml`).
  2. `WorkerBuildConfig.dependencies_from`: reads `[project.optional-dependencies.<group>]` from `layout.pyproject_path` (failing fast if `pyproject.toml` or group does not exist).
  3. Default (`dependencies=None` and `dependencies_from=None`): reads `[project.dependencies]` from `layout.pyproject_path`; if `pyproject.toml` or `[project.dependencies]` is absent, resolves to `[]`.
- **Automatic filtering on worker `pyproject.toml`**: Strip any dependency whose normalized name belongs to `{"webcompy", _norm_pkg_name(app_package_path.name), _norm_pkg_name(layout.pkg_name), _norm_pkg_name(worker_pyproject_name)}`. Rationale: worker `pyproject.toml` routinely declares `webcompy` as a runtime/typing dependency alongside workspace siblings, whereas `"webcompy"` is already supplied by the shared framework `.zip`/wheel and bundling/resolving it via PyPI or `worker_*_deps.zip` would duplicate framework code or fail resolution. Workspace sibling shared contracts installed in the active environment (not filtered) resolve cleanly through normal `LOCAL_PURE_PYTHON` classification when needed by workers.
- **`webcompy lock --sync`**: Extend `sync()` (`_lockfile_sync.py`) to compare external workers against their `layout.pyproject_path` (`dependencies_from` optional group or `[project.dependencies]`), applying the same ignored-name filter so `webcompy` never reports spurious warnings.

### 3. Reusing `worker_{slug}_deps-*.zip` & `./_wc_worker_deps` Without Schema Changes
Extend the worker archive bundling loop in `_build.py` to iterate `sorted(set(lockfile.workers) | set(worker_layouts))`:
- Prepend `(layout.pkg_name, layout.pkg_dir)` to `combined_worker_deps` (ahead of `w_local_deps` + `w_cdn_deps`), excluding any package whose normalized name already matches `layout.pkg_name` (via deduplication in `_build.py`).
- Pass `worker_package_dirs={name: layout.pkg_dir for name, layout in worker_layouts.items()}` (or `{name: (layout.pkg_name, layout.pkg_dir)}`) into `resolve_worker_scripts()`.
- Because `worker_{slug}_deps-0+sha.{hash8}.zip` is unpacked by PyScript into `./_wc_worker_deps/*` and `generate_worker_bootstrap_source()` prepends `"./_wc_worker_deps"` to `sys.path[:0]`, `importlib.import_module(module)` inside PyWorker immediately resolves external packages even when `main_app` has empty `dependencies` (zero-`micropip` `.zip` mode), and zero changes are required in `webcompy` core, `webcompy-server/_prebuild.py`, `_html.py`, or `_pwa.py`.
- **Alternative rejected**: Introducing a separate `_webcompy-worker-pkg/` route and manifest field would duplicate archive validation, ASGI allowlists, HTML `files` targets, and PWA precache rules for zero functional benefit.

### 4. Static Entrypoint Validation & Dev Server Watch (`_workers.py`, `_server.py`)
- **Static AST validation**: For workers backed by an external `package_path` layout, require `module.split(".")[0] == layout.pkg_name` and resolve the source file under `layout.pkg_dir` (and verify the top-level package `__init__.py`). Parse the source file with `ast.parse()` without importing or executing it, and enforce:
  1. Valid Python syntax (`SyntaxError` raises `WebComPyException`).
  2. When checking the first `attr` segment (`attr.split(".")[0]`): recognize top-level assignments, annotated assignments, function/async-function/class definitions, `import`/`import ... as`, `from ... import`, and dynamic `__getattr__` definitions; reject clearly missing static exports (allowing wildcard `from x import *` as conservatively present). Note: keep in-app workers free of breaking existing test stubs unless invalid syntax is encountered? Scope strict AST export & top-level `run_worker()` validation cleanly to external worker source files (`package_path` workers), while verifying path resolution as today for in-app workers so existing test mocks with `# comment\n` worker stubs continue passing cleanly.
  3. Reject any unguarded import-time `Call` to `run_worker(...)` (module top-level statements, top-level `class` bodies, or unexempt conditionals such as `if IS_WORKER: run_worker(...)` outside `def`/`async def`/`lambda`, `if __name__ == "__main__":`, `if TYPE_CHECKING:`, or `if False:`), preventing accidental double-run during import by the CLI-generated bootstrap script.
- **Dev reload**: Add `_collect_dev_reload_dirs(build_config) -> list[str]` in `_server.py` returning deduplicated `[str(build_config.app_package_path), *(str(layout.pkg_dir) for layout in sorted layouts)]` passed to `uvicorn.run(..., reload_dirs=...)`. Watching `layout.pkg_dir` (rather than workspace root) avoids watching `.venv/` or `dist/` build artifacts.

## Risks / Trade-offs

- **[Risk] External worker tests in existing CLI test suites write minimal stub `.py` files without real `WebWorker` exports** → Scoping AST attribute & `run_worker()` enforcement specifically to external `package_path` workers preserves 100% compatibility with existing in-app test fixtures while strictly protecting external worker packages.
- **[Risk] Re-exported attributes via helper modules or dynamic bindings in external worker entrypoints** → Treating `from ... import *`, `import ...`, `Assign`/`AnnAssign`/`FunctionDef`/`ClassDef`, and module-level `__getattr__` as valid bindings handles realistic re-exports without executing browser-only imports on CPython.
- **[Risk] Workspace sibling packages not editable-installed in active Python env** → Non-goal documented in `proposal.md`; workspace packages managed via `uv` workspaces are editable-installed in the active `.venv` by default and therefore resolve naturally as `LOCAL_PURE_PYTHON`.

## Migration Plan

1. Fully backwards-compatible: applications with `WorkerBuildConfig(package_path=None)` behave identically.
2. Users adopting external worker packages set `WorkerBuildConfig(package_path="../my_worker")` alongside `WebWorker("my_worker", entrypoint="my_worker.entry:worker")`, then run `webcompy lock` / `webcompy build` as usual.
