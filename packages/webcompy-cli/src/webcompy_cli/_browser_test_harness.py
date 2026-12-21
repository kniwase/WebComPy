"""Starlette harness server that boots a real Pyodide runtime for browser tests."""

from __future__ import annotations

import asyncio
import html as html_module
import json
import mimetypes
import os
import socket
import tempfile
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import uvicorn
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route, WebSocketRoute

if TYPE_CHECKING:
    from starlette.requests import Request

from webcompy.rpc import Procedure, ProcedureRegistry, StreamingProcedure, Subscription
from webcompy_cli._pyodide_downloader import download_pyodide_wheel
from webcompy_cli._pyodide_lock import fetch_pyodide_lock
from webcompy_cli._runtime_downloader import download_runtime_assets
from webcompy_cli._utils import get_webcompy_packge_dir
from webcompy_cli._wheel_builder import (
    make_browser_webcompy_wheel,
    make_wheel,
)
from webcompy_server._html import PYODIDE_VERSION, _escape_json_script, get_runtime_asset_prefix
from webcompy_server._runtime_assets import (
    RUNTIME_CACHE_CONTROL,
    RUNTIME_MEDIA_TYPE,
    RUNTIME_URL_PREFIX,
    read_runtime_file,
    runtime_asset_url,
)
from webcompy_server.rpc._dispatcher import create_dispatcher_app
from webcompy_server.rpc._ws_endpoint import create_rpc_ws_endpoint


@dataclass(frozen=True)
class _HarnessBinReq:
    label: str
    payload: bytes


@dataclass(frozen=True)
class _HarnessBinRes:
    label: str
    data: bytes
    mutable: bytearray


@dataclass(frozen=True)
class _HarnessScalarReq:
    count: int


@dataclass(frozen=True)
class _HarnessScalarRes:
    count: int


@dataclass(frozen=True)
class _HarnessBinChunk:
    seq: int
    raw: bytes


@dataclass(frozen=True)
class _HarnessCancelCountReq:
    reset: bool = False


@dataclass(frozen=True)
class _HarnessCancelCountRes:
    count: int


@dataclass(frozen=True)
class _HarnessSubBinParams:
    label: str
    token: bytes


def _build_harness_rpc_registry() -> ProcedureRegistry:
    reg = ProcedureRegistry()
    harness_echo_bin = Procedure("harness_echo_bin", _HarnessBinReq, _HarnessBinRes)
    harness_scalar_add = Procedure("harness_scalar_add", _HarnessScalarReq, _HarnessScalarRes)
    harness_stream_bin = StreamingProcedure("harness_stream_bin", _HarnessScalarReq, _HarnessBinChunk)
    harness_stream_cancel_count = Procedure(
        "harness_stream_cancel_count", _HarnessCancelCountReq, _HarnessCancelCountRes
    )
    harness_sub_bin = Subscription("harness_sub_bin", _HarnessSubBinParams, _HarnessBinChunk, scope="connection")
    cancelled_streams = {"count": 0}

    @reg.bind(harness_echo_bin)
    async def _echo_bin(req: _HarnessBinReq) -> _HarnessBinRes:
        return _HarnessBinRes(label=req.label, data=req.payload + b"!", mutable=bytearray(b"\xfe\xff"))

    @reg.bind(harness_scalar_add)
    async def _scalar_add(req: _HarnessScalarReq) -> _HarnessScalarRes:
        return _HarnessScalarRes(count=req.count + 1)

    @reg.bind(harness_stream_bin)
    async def _stream_bin(req: _HarnessScalarReq) -> AsyncIterator[_HarnessBinChunk]:
        yielded = 0
        try:
            for idx in range(req.count):
                yield _HarnessBinChunk(seq=idx, raw=bytes([idx % 256, 0xFE, 0xFF]) * 64)
                yielded += 1
                await asyncio.sleep(0.05 if req.count >= 20 else 0)
        finally:
            if yielded < req.count:
                cancelled_streams["count"] += 1

    @reg.bind(harness_stream_cancel_count)
    async def _cancel_count(req: _HarnessCancelCountReq) -> _HarnessCancelCountRes:
        count = cancelled_streams["count"]
        if req.reset:
            cancelled_streams["count"] = 0
        return _HarnessCancelCountRes(count=count)

    @reg.bind(harness_sub_bin)
    async def _sub_bin(req: _HarnessSubBinParams) -> AsyncIterator[_HarnessBinChunk]:
        yield _HarnessBinChunk(seq=0, raw=req.token + b"\xaa")
        await asyncio.sleep(0.01)
        yield _HarnessBinChunk(seq=1, raw=req.token + b"\xbb")
        await asyncio.sleep(5)

    return reg


SUPPLY_MODE_ENV_VAR = "WEBCOMPY_BROWSER_SOURCE"
BROWSER_TEST_DIR = "tests/browser"
_HARNESS_WHEEL_VERSION = "0+harness"
_HARNESS_PYODIDE_PACKAGES: tuple[str, ...] = ("micropip", "httpx", "starlette", "anyio", "sqlite3")
_WC_SRC_MOUNT_ROOT = "/home/pyodide/_wc_src"
_TESTS_MOUNT_PARENT = "/home/pyodide"
_FRAMEWORK_TREES: dict[str, str] = {
    "webcompy": "packages/webcompy/src/webcompy",
    "webcompy_testing": "packages/webcompy-testing/src/webcompy_testing",
    "webcompy_server": "packages/webcompy-server/src/webcompy_server",
    "webcompy_data": "packages/webcompy-data/src/webcompy_data",
}
_MOUNTED_TREE_BASES: dict[str, str] = {
    "tests": "tests",
    "webcompy": "packages/webcompy/src",
    "webcompy_testing": "packages/webcompy-testing/src",
    "webcompy_server": "packages/webcompy-server/src",
    "webcompy_data": "packages/webcompy-data/src",
}
_BOOT_TIMEOUT_SECONDS = 30.0

ConsoleCollectorJS = (
    "window.__webcompy_test_console__=[];"
    "(function(){var b=window.__webcompy_test_console__,o=console.error;"
    'console.error=function(){b.push({type:"error",'
    "text:Array.prototype.slice.call(arguments).map(String).join(' ')});"
    "o.apply(console,arguments)};"
    'window.addEventListener("error",function(e){'
    'b.push({type:"error",text:"uncaught: "+e.message})});})();'
)


def resolve_supply_mode() -> Literal["wheel", "source"]:
    """Return the framework supply mode selected by ``WEBCOMPY_BROWSER_SOURCE``."""
    if os.environ.get(SUPPLY_MODE_ENV_VAR) == "1":
        return "source"
    return "wheel"


def discover_test_modules(repo_root: Path) -> list[Path]:
    """Return sorted repo-relative paths of test modules under ``tests/browser``."""
    base = repo_root / BROWSER_TEST_DIR
    if not base.is_dir():
        return []
    return sorted(p.relative_to(repo_root) for p in base.rglob("test_*.py") if p.is_file())


def merge_test_relpaths(repo_root: Path, dual_test_relpaths: list[str] | None) -> list[str]:
    """Merge dual-run module paths and their package markers into the mount set.

    Each dual-run path is appended after the browser-tier inventory (which is
    never removed), plus every existing ancestor ``__init__.py`` so dotted
    imports such as ``tests.test_signal`` resolve on the Emscripten FS.

    Args:
        repo_root: Repository root used to probe ancestor ``__init__.py``
            files.
        dual_test_relpaths: Repo-relative eligible test module paths, or
            ``None`` to return only the browser-tier inventory.

    Returns:
        Sorted, deduplicated repo-relative paths to mount and list in the
        manifest.

    """
    merged: dict[str, None] = {p.as_posix(): None for p in discover_test_modules(repo_root)}
    extras: set[str] = set()
    for rel in dual_test_relpaths or []:
        rel_posix = Path(rel).as_posix()
        extras.add(rel_posix)
        parts = Path(rel_posix).parts[:-1]
        for depth in range(1, len(parts) + 1):
            candidate = Path(*parts[:depth]) / "__init__.py"
            if (repo_root / candidate).is_file():
                extras.add(candidate.as_posix())
    for extra in sorted(extras):
        merged.setdefault(extra, None)
    return sorted(merged)


def collect_framework_source_files(repo_root: Path) -> dict[str, list[str]]:
    """Map each framework package name to sorted POSIX paths under its ``src`` root."""
    result: dict[str, list[str]] = {}
    for pkg_name, tree_rel in _FRAMEWORK_TREES.items():
        src_root = (repo_root / tree_rel).parent
        result[pkg_name] = [
            p.relative_to(src_root).as_posix()
            for p in sorted(src_root.rglob("*.py"))
            if p.is_file() and "__pycache__" not in p.parts and "_runtime" not in p.parts
        ]
    return result


def build_py_config(
    *,
    base_url: str,
    supply_mode: Literal["wheel", "source"],
    wheel_names: list[str],
    test_relpaths: list[str],
    framework_files: dict[str, list[str]] | None = None,
    pyodide_package_names: tuple[str, ...] = _HARNESS_PYODIDE_PACKAGES,
    pyodide_version: str = PYODIDE_VERSION,
) -> dict:
    """Generate the harness Pyodide configuration dictionary.

    Args:
        base_url: Base URL where the harness server is mounted.
        supply_mode: Package delivery mode, ``"wheel"`` or ``"source"``.
        wheel_names: Built framework wheel filenames for wheel supply mode.
        test_relpaths: Relative paths of browser test modules to mount.
        framework_files: Framework source file mapping required when
            ``supply_mode`` is ``"source"``.
        pyodide_package_names: Pre-resolved Pyodide CDN package names.
        pyodide_version: Target Pyodide version whose local runtime prefix is
            emitted in ``index_url`` and ``lockfile_url``.

    Returns:
        Dictionary conforming to the host runtime ``pyodide`` manifest section.

    Raises:
        ValueError: If ``supply_mode`` is ``"source"`` and ``framework_files`` is ``None``.

    """
    if supply_mode == "source" and framework_files is None:
        raise ValueError("supply_mode='source' requires the framework source inventory (framework_files)")
    normalized = base_url.rstrip("/")
    runtime_prefix = get_runtime_asset_prefix(pyodide_version)
    config: dict = {
        "index_url": f"{normalized}/{runtime_prefix}/pyodide/",
        "lockfile_url": f"{normalized}/{runtime_prefix}/pyodide/pyodide-lock.json",
    }
    files: dict[str, str] = {}
    for rel in test_relpaths:
        files[f"{normalized}/_webcompy-test/files/{rel}"] = f"{_TESTS_MOUNT_PARENT}/{rel}"
    wheel_urls = [f"{normalized}/_webcompy-test/wheels/{name}" for name in wheel_names]
    if supply_mode == "wheel":
        config["packages"] = [*pyodide_package_names, *wheel_urls]
    elif framework_files is not None:
        for pkg_name, rels in framework_files.items():
            for rel in rels:
                files[f"{normalized}/_webcompy-test/files/{pkg_name}/{rel}"] = f"{_WC_SRC_MOUNT_ROOT}/{rel}"
        config["packages"] = list(pyodide_package_names)
    if files:
        config["files"] = files
    return config


def bootstrap_lines(supply_mode: Literal["wheel", "source"]) -> str:
    """Return the Python bootstrap lines that launch the in-page runner."""
    lines = ["import sys"]
    if supply_mode == "source":
        lines.append(f'sys.path.insert(0, "{_WC_SRC_MOUNT_ROOT}")')
    lines.append(f'sys.path.insert(0, "{_TESTS_MOUNT_PARENT}")')
    lines.append("from webcompy_testing.browser_runner import bootstrap")
    lines.append("bootstrap()")
    return "\n".join(lines)


def executor_worker_bootstrap_lines(supply_mode: Literal["wheel", "source"]) -> str:
    """Return the built-in executor worker script lines booting ``executor_worker``."""
    lines = ["import sys"]
    if supply_mode == "source":
        lines.append(f'sys.path.insert(0, "{_WC_SRC_MOUNT_ROOT}")')
    lines.append(f'sys.path.insert(0, "{_TESTS_MOUNT_PARENT}")')
    lines.append("from webcompy.worker import run_worker")
    lines.append("from webcompy.worker._executor_worker import executor_worker")
    lines.append("run_worker(executor_worker)")
    return "\n".join(lines) + "\n"


def generate_harness_html(
    py_config: dict,
    *,
    base_url: str,
    source_mounted: bool,
    pyodide_version: str = PYODIDE_VERSION,
) -> str:
    """Render the harness page that boots direct Pyodide via ``#wc-manifest``.

    Args:
        py_config: Harness Pyodide configuration dictionary.
        base_url: Base URL where the harness server is mounted.
        source_mounted: Whether framework packages are source-mounted rather than wheels.
        pyodide_version: Target Pyodide version served under ``_webcompy-assets/``.

    Returns:
        Rendered HTML document string for ``/testharness``.

    """
    normalized = base_url.rstrip("/")
    runtime_prefix = get_runtime_asset_prefix(pyodide_version)
    pyodide_cfg = dict(py_config)
    pyodide_cfg.setdefault("index_url", f"{normalized}/{runtime_prefix}/pyodide/")
    if "lockfile_url" not in pyodide_cfg:
        pyodide_cfg["lockfile_url"] = f"{normalized}/{runtime_prefix}/pyodide/pyodide-lock.json"
    sys_path_prepend = [_WC_SRC_MOUNT_ROOT, _TESTS_MOUNT_PARENT] if source_mounted else [_TESTS_MOUNT_PARENT]
    main_js_url = f"{normalized}{runtime_asset_url('/', 'main.js')}"
    worker_entry_url = f"{normalized}{runtime_asset_url('/', 'worker-entry.js')}"
    manifest = {
        "v": 2,
        "app": {
            "selector": "#webcompy-app",
            "module": "webcompy_testing.browser_runner",
            "attr": "bootstrap",
            "sys_path_prepend": sys_path_prepend,
        },
        "pyodide": pyodide_cfg,
        "workers": {
            "default_entry_url": worker_entry_url,
            "entries": {"__webcompy_executor__": {"role": "executor"}},
        },
    }
    manifest_json = _escape_json_script(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))
    escaped_main_url = html_module.escape(main_js_url, quote=True)
    return (
        "<!doctype html>"
        "<html>"
        "<head>"
        f'<link rel="modulepreload" href="{escaped_main_url}">'
        "</head>"
        "<body>"
        '<div id="webcompy-app"></div>'
        f"<script>{ConsoleCollectorJS}</script>"
        f'<script type="application/json" id="wc-manifest">{manifest_json}</script>'
        f'<script type="module" src="{escaped_main_url}"></script>'
        "</body>"
        "</html>"
    )


def _asset_media_type(filename: str) -> str:
    if filename.endswith((".js", ".mjs")):
        return "text/javascript"
    if filename.endswith(".css"):
        return "text/css"
    if filename.endswith(".json"):
        return "application/json"
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def _build_harness_wheels() -> dict[str, bytes]:
    """Build the framework wheels and read their bytes into memory."""
    testing_pkg = Path(import_module("webcompy_testing").__file__).parent  # type: ignore[arg-type]
    server_pkg = Path(import_module("webcompy_server").__file__).parent  # type: ignore[arg-type]
    data_pkg = Path(import_module("webcompy_data").__file__).parent  # type: ignore[arg-type]
    wheels: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        built = [
            make_browser_webcompy_wheel(get_webcompy_packge_dir(), dest, _HARNESS_WHEEL_VERSION),
            make_wheel("webcompy_testing", testing_pkg, dest, _HARNESS_WHEEL_VERSION),
            make_wheel("webcompy_server", server_pkg, dest, _HARNESS_WHEEL_VERSION),
            make_wheel("webcompy_data", data_pkg, dest, _HARNESS_WHEEL_VERSION),
        ]
        for wheel_path in built:
            wheels[wheel_path.name] = wheel_path.read_bytes()
    return wheels


def resolve_pyodide_package_closure(
    pyodide_version: str,
    cache_dir: Path,
    *,
    package_names: tuple[str, ...],
) -> tuple[str, ...]:
    """Expand seed package names to their transitive dependency closure per the lock."""
    pyodide_lock = fetch_pyodide_lock(pyodide_version, cache_dir)
    packages = pyodide_lock.get("packages", {})
    pending = list(package_names)
    seen: set[str] = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        info = packages.get(name)
        if info is None:
            continue
        pending.extend(info.get("depends", []))
    return tuple(sorted(seen))


def _pure_python_installable(info: dict) -> bool:
    """Whether micropip can install this lock entry by name (pure Python wheel)."""
    file_name = info.get("file_name", "")
    return file_name.endswith("py3-none-any.whl")


def _installable_pyodide_packages(
    cache_dir: Path,
    pyodide_version: str,
    closure: tuple[str, ...],
) -> tuple[str, ...]:
    """Filter a package closure to entries installable by name via micropip."""
    packages = fetch_pyodide_lock(pyodide_version, cache_dir).get("packages", {})
    return tuple(
        name for name in closure if (info := packages.get(name)) is not None and _pure_python_installable(info)
    )


def report_uninstallable_packages(closure: tuple[str, ...], installable: tuple[str, ...]) -> None:
    """Warn about lock packages skipped because they lack a pure-Python wheel.

    Entries without a ``py3-none-any.whl`` cannot be installed by name via
    micropip and are silently absent from the harness page; a warning makes
    the resulting in-page ImportError diagnosable.
    """
    installable_set = set(installable)
    for name in closure:
        if name not in installable_set:
            print(
                f"Warning: pyodide package '{name}' has no pure-Python wheel in the "
                "lock and will NOT be available inside the harness page.",
                flush=True,
            )


def _ensure_pyodide_package_files(
    runtime_assets: dict[str, tuple[Path, str]],
    pyodide_version: str,
    cache_dir: Path,
    *,
    package_names: tuple[str, ...],
) -> None:
    """Fetch the Pyodide-distribution wheels needed by the harness page locally.

    ``micropip`` installs URL packages, while the framework's import chain
    (``webcompy_testing`` -> ``webcompy_server.ports`` -> ``httpx`` /
    ``starlette``) needs its third-party imports present in the interpreter.
    ``package_names`` must already be a resolved dependency closure.

    Args:
        runtime_assets: Asset map (filename -> (path, sha256)) to extend.
        pyodide_version: Pyodide distribution version.
        cache_dir: Runtime asset cache root.
        package_names: Resolved pyodide dependency closure.

    """
    packages = fetch_pyodide_lock(pyodide_version, cache_dir).get("packages", {})
    dest_dir = cache_dir / "runtime-assets" / pyodide_version / "pyodide"
    for name in package_names:
        info = packages.get(name)
        if info is None:
            continue
        file_name = info.get("file_name")
        sha256 = info.get("sha256")
        if not file_name or not sha256:
            continue
        rel_key = f"pyodide/{file_name}"
        if rel_key in runtime_assets:
            continue
        try:
            wheel_path = download_pyodide_wheel(file_name, pyodide_version, sha256, cache_dir)
        except Exception as e:
            print(f"Warning: failed to fetch pyodide package {name}: {e}", flush=True)
            continue
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / file_name
        if dest != wheel_path:
            dest.write_bytes(wheel_path.read_bytes())
        runtime_assets[rel_key] = (dest, sha256)


@dataclass
class HarnessServer:
    """Harness Starlette application plus the metadata drivers need."""

    asgi: Starlette
    py_config: dict
    manifest_modules: list[str]
    supply_mode: Literal["wheel", "source"]
    wheel_filenames: list[str] = field(default_factory=list)


def create_harness_app(
    repo_root: Path,
    cache_dir: Path,
    *,
    base_url: str,
    supply_mode: Literal["wheel", "source"] | None = None,
    dual_test_relpaths: list[str] | None = None,
    pyodide_version: str | None = None,
) -> HarnessServer:
    """Assemble the harness application serving assets, files, config, manifest, and page.

    Args:
        repo_root: Repository root containing tests and framework sources.
        cache_dir: Runtime asset cache root.
        base_url: Base URL the harness page is served under.
        supply_mode: Framework supply mode override (default resolved from
            ``WEBCOMPY_BROWSER_SOURCE``).
        dual_test_relpaths: Extra eligible test modules to mount and expose
            via the manifest for the dual-run sweep.
        pyodide_version: Pyodide version to serve runtime assets for;
            defaults to the pinned ``PYODIDE_VERSION``. Used by the
            version-bump sweep to boot a candidate interpreter without
            changing the pin.

    Returns:
        The assembled harness application plus driver-facing metadata.

    """
    mode = supply_mode or resolve_supply_mode()
    version = pyodide_version or PYODIDE_VERSION
    print(
        f"[webcompy-browser-harness] preparing runtime assets ({mode} mode, pyodide {version})...",
        flush=True,
    )
    runtime_assets = download_runtime_assets(
        version,
        cache_dir,
    )
    package_closure = resolve_pyodide_package_closure(
        version,
        cache_dir,
        package_names=_HARNESS_PYODIDE_PACKAGES,
    )
    installable = _installable_pyodide_packages(cache_dir, version, package_closure)
    report_uninstallable_packages(package_closure, installable)
    _ensure_pyodide_package_files(
        runtime_assets,
        version,
        cache_dir,
        package_names=package_closure,
    )
    test_rels = merge_test_relpaths(repo_root, dual_test_relpaths)
    manifest_modules = [rel[: -len(".py")].replace("/", ".") for rel in test_rels]

    wheel_names: list[str] = []
    framework_files: dict[str, list[str]] | None = None
    wheel_bytes: dict[str, bytes] = {}
    if mode == "wheel":
        wheel_bytes = _build_harness_wheels()
        wheel_names = sorted(wheel_bytes)
    else:
        framework_files = collect_framework_source_files(repo_root)

    py_config = build_py_config(
        base_url=base_url,
        supply_mode=mode,
        wheel_names=wheel_names,
        test_relpaths=test_rels,
        framework_files=framework_files,
        pyodide_package_names=installable,
        pyodide_version=version,
    )
    harness_html = generate_harness_html(
        py_config,
        base_url=base_url,
        source_mounted=mode == "source",
        pyodide_version=version,
    )

    async def send_runtime_asset(request: Request):
        filename: str = request.path_params.get("filename", "")  # type: ignore[assignment]
        entry = runtime_assets.get(filename)
        if entry is None:
            raise HTTPException(404)
        return FileResponse(entry[0], media_type=_asset_media_type(filename))

    async def send_js_runtime(request: Request):
        filename: str = request.path_params.get("filename", "")  # type: ignore[assignment]
        try:
            content = read_runtime_file(filename)
        except KeyError:
            raise HTTPException(404) from None
        return Response(
            content,
            media_type=RUNTIME_MEDIA_TYPE,
            headers={"Cache-Control": RUNTIME_CACHE_CONTROL},
        )

    async def send_mounted_file(request: Request):
        tree: str = request.path_params.get("tree", "")  # type: ignore[assignment]
        rel: str = request.path_params.get("path", "")  # type: ignore[assignment]
        tree_base = _MOUNTED_TREE_BASES.get(tree)
        if tree_base is None or not rel:
            raise HTTPException(404)
        base_dir = (repo_root / tree_base).resolve()
        target = (base_dir / rel).resolve()
        try:
            target.relative_to(base_dir)
        except ValueError:
            raise HTTPException(403) from None
        if not target.is_file():
            raise HTTPException(404)
        return FileResponse(target, media_type=_asset_media_type(target.name))

    async def send_wheel(request: Request):
        filename: str = request.path_params.get("filename", "")  # type: ignore[assignment]
        content = wheel_bytes.get(filename)
        if content is None:
            raise HTTPException(404)
        return Response(content, media_type="application/zip")

    async def send_config(request: Request):
        return JSONResponse(py_config)

    async def send_manifest(request: Request):
        return JSONResponse({"modules": manifest_modules})

    async def send_testharness(request: Request):
        return Response(harness_html, media_type="text/html")

    runtime_prefix = get_runtime_asset_prefix(version)
    executor_worker_source = executor_worker_bootstrap_lines(mode)

    async def send_executor_worker(_request: Request):
        return Response(executor_worker_source, media_type="text/x-python; charset=utf-8")

    rpc_registry = _build_harness_rpc_registry()
    routes = [
        Route(f"/{runtime_prefix}/{{filename:path}}", send_runtime_asset),
        Route(f"/{RUNTIME_URL_PREFIX}/{{filename:path}}", send_js_runtime),
        Route("/_webcompy-test/files/{tree}/{path:path}", send_mounted_file),
        Route("/_webcompy-test/wheels/{filename}", send_wheel),
        Route("/_webcompy-test/config.json", send_config),
        Route("/_webcompy-test/manifest.json", send_manifest),
        Route("/_webcompy-worker/_wc_executor.py", send_executor_worker),
        Route("/_webcompy-rpc", create_dispatcher_app(rpc_registry), methods=["POST"]),
        WebSocketRoute("/_webcompy-rpc", create_rpc_ws_endpoint(rpc_registry)),
        Route("/testharness", send_testharness),
    ]

    return HarnessServer(
        asgi=Starlette(routes=routes),
        py_config=py_config,
        manifest_modules=manifest_modules,
        supply_mode=mode,
        wheel_filenames=wheel_names,
    )


@dataclass
class HarnessProcess:
    """A running harness server bound to an ephemeral local port."""

    server: uvicorn.Server
    thread: threading.Thread
    port: int


def reserve_port(host: str = "127.0.0.1") -> int:
    """Reserve an ephemeral TCP port by binding and immediately releasing it."""
    probe = socket.socket()
    probe.bind((host, 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


def serve_harness(
    harness: HarnessServer,
    *,
    host: str = "127.0.0.1",
    port: int | None = None,
) -> HarnessProcess:
    """Run the harness ASGI app with uvicorn in a daemon thread."""
    if port is None:
        port = reserve_port(host)
    config = uvicorn.Config(harness.asgi, host=host, port=port, log_level="warning", log_config=None)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + _BOOT_TIMEOUT_SECONDS
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("Harness server failed to start within the timeout.")
        time.sleep(0.05)
    return HarnessProcess(server=server, thread=thread, port=port)


def shutdown_harness(process: HarnessProcess) -> None:
    """Stop the harness server thread."""
    process.server.should_exit = True
    process.thread.join(timeout=5)
