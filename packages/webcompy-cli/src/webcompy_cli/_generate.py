"""Static site generation via the ASGI transport."""

import os
import pathlib
import shutil
import sys
from typing import Any, cast

import httpx

from webcompy.app._app import WebComPyApp
from webcompy.exception import WebComPyException
from webcompy.router import LazyComponentGenerator
from webcompy_cli._argparser import get_params
from webcompy_cli._pwa import (
    MANIFEST_FILENAME,
    SW_FILENAME,
    generate_sw,
    precache_entries_for_artifacts,
    serialize_manifest,
)
from webcompy_cli._server import create_asgi_app
from webcompy_cli._static_files import get_static_files
from webcompy_cli._utils import discover_config
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_server._html import PYSCRIPT_VERSION, get_runtime_asset_prefix


async def generate_static_site(app: WebComPyApp | None = None):
    """Generate static HTML files for the application.

    Builds the wheel and assets, copies static and resource files, and
    fetches each route via the ASGI app to write ``index.html`` files
    into the distribution directory.

    See https://webcompy.net/llms.txt for LLM-readable SSG CLI docs.

    Args:
        app: Application instance to generate. When ``None``, the
            configuration is discovered via ``discover_config`` and CLI
            flags override the build options.

    Raises:
        WebComPyException: If fetching a registered virtual static route
            fails with a non-200 HTTP status.

    """
    _, args = get_params()
    if app is None:
        build_config = discover_config(args.get("config"))
        app = build_config.app
    else:
        import types as _types

        app_module = None
        for mod in sys.modules.values():
            if isinstance(mod, _types.ModuleType) and mod.__name__ == app.__class__.__module__:
                continue
            if isinstance(mod, _types.ModuleType) and hasattr(mod, "app") and mod.app is app:
                app_module = mod
                break
        if app_module is None:
            from pathlib import Path as _Path

            app_module = _types.ModuleType("_webcompy_app")
            app_module.__file__ = str(_Path.cwd())
            cast("Any", app_module).app = app
        build_config = WebComPyBuildConfig(app_module)

    serve_all_deps = args.get("serve_all_deps")
    if serve_all_deps is not None:
        build_config.serve_all_deps = serve_all_deps
    wasm_serving = args.get("wasm_serving")
    if wasm_serving is not None:
        build_config.wasm_serving = wasm_serving
        build_config._explicit_wasm_serving = wasm_serving
    runtime_serving = args.get("runtime_serving")
    if runtime_serving is not None:
        build_config.runtime_serving = runtime_serving
        build_config._explicit_runtime_serving = runtime_serving
    standalone = args.get("standalone")
    if standalone is not None:
        build_config.standalone = standalone
    wheel_mode = args.get("wheel_mode")
    if wheel_mode is not None:
        build_config.wheel_mode = wheel_mode
    build_config.resolve_standalone()

    assert app is not None

    from webcompy.di._keys import ERROR_POLICY_KEY

    app.provide(ERROR_POLICY_KEY, "ssg")

    if args.get("dist") is not None:
        dist_dir = pathlib.Path(args["dist"]).absolute()
    else:
        dist_dir = (build_config.app_package_path / build_config.dist).absolute()
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    os.mkdir(dist_dir)

    static_files_dir = (build_config.app_package_path / build_config.static_files_dir).absolute()
    for relative_path in get_static_files(static_files_dir):
        src = static_files_dir / relative_path
        dst = dist_dir / relative_path
        if not (parent := dst.parent).exists():
            os.makedirs(parent)
        shutil.copy(src, dst)
        print(dst)

    serving = create_asgi_app(app, build_config, mode="prod")
    artifacts = serving.artifacts
    assert artifacts is not None

    app._ssg_full_text_resources = _collect_full_text_resources(app, build_config, artifacts)

    scripts_dir = dist_dir / "_webcompy-app-package"
    os.mkdir(scripts_dir)

    if artifacts.app_package_files:
        for filename, (content, _media_type) in artifacts.app_package_files.items():
            dst = scripts_dir / filename
            dst.write_bytes(content)
            print(dst)

    if artifacts.wasm_asset_files:
        wasm_assets_dir = dist_dir / "_webcompy-assets" / "packages"
        os.makedirs(wasm_assets_dir)
        for file_name, wheel_path in artifacts.wasm_asset_files.items():
            dst = wasm_assets_dir / file_name
            shutil.copy(wheel_path, dst)
            print(dst)

    if artifacts.runtime_asset_files:
        runtime_prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)
        for rel_path, src_path in artifacts.runtime_asset_files.items():
            dst = dist_dir / runtime_prefix / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dst)
            print(dst)

    if artifacts.resource_allow_list:
        for rel_path in artifacts.resource_allow_list:
            src = build_config.app_package_path / rel_path
            dst = dist_dir / "_webcompy-resource" / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(dst)

    from webcompy.ui._styles import get_styles_files

    framework_ui_dir = dist_dir / "_webcompy-ui"
    framework_ui_dir.mkdir(exist_ok=True)
    for filename, content in get_styles_files().items():
        if filename == "index.css" and artifacts.framework_ui_index_css is not None:
            content = artifacts.framework_ui_index_css
        (framework_ui_dir / filename).write_bytes(content)
    print(framework_ui_dir)

    base_url_path = app.config.base_url.strip("/")
    url_prefix = f"/{base_url_path}" if base_url_path else ""

    try:
        if app.router_mode == "history" and app.routes:
            router = app.router
            if router is not None and getattr(router, "preload_lazy_routes", None) is not None:
                router.preload_lazy_routes(force=True)
            else:
                for _, _, _, _, page in app.routes:
                    component = page["component"]
                    if isinstance(component, LazyComponentGenerator):
                        component._preload()

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving.asgi),
            base_url="http://test",
        ) as client:
            if app.router_mode == "history" and app.routes:
                route_variants = app.router.__route_variants__ if app.router is not None else None
                for i, (p, _, _, _, _) in enumerate(app.routes):
                    variants = route_variants[i] if route_variants is not None else None
                    paths = {p} if variants is None else {p.format(**params) for params in variants}
                    for path in paths:
                        response = await client.get(f"{url_prefix}/{path}")
                        if not (path_dir := dist_dir / path).exists():
                            os.makedirs(path_dir)
                        html_path = path_dir / "index.html"
                        html_path.open("w", encoding="utf8").write(response.text)
                        print(html_path)
                response = await client.get(
                    f"{url_prefix}/_webcompy_404",
                    headers={"Accept": "text/html"},
                )
                html_path = dist_dir / "404.html"
                html_path.open("w", encoding="utf8").write(response.text)
                print(html_path)
            else:
                response = await client.get(f"{url_prefix}/")
                html_path = dist_dir / "index.html"
                html_path.open("w", encoding="utf8").write(response.text)
                print(html_path)

            for rel_path in getattr(serving, "static_route_paths", ()):
                response = await client.get(f"{url_prefix}/{rel_path}")
                if response.status_code != 200:
                    raise WebComPyException(
                        f"Failed to export virtual static route '/{rel_path}': HTTP {response.status_code}"
                    )
                dst = dist_dir / rel_path
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(response.content)
                print(dst)
    finally:
        app._ssg_full_text_resources = None

    if build_config.pwa.enabled:
        manifest_path = dist_dir / MANIFEST_FILENAME
        manifest_path.write_text(serialize_manifest(build_config.pwa, app.config.base_url), encoding="utf-8")
        print(manifest_path)

        precache = precache_entries_for_artifacts(build_config.pwa, artifacts, dist_dir=dist_dir)
        sw_path = dist_dir / SW_FILENAME
        sw_path.write_text(generate_sw(build_config.pwa, artifacts.app_version, precache), encoding="utf-8")
        print(sw_path)

    print("done")


_TEXT_RESOURCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".md",
        ".markdown",
        ".txt",
        ".json",
        ".csv",
        ".yaml",
        ".yml",
        ".toml",
        ".svg",
        ".html",
        ".xml",
    }
)

_TEXT_RESOURCE_MAX_BYTES = 256 * 1024
_TEXT_RESOURCE_MAX_TOTAL_BYTES = 1024 * 1024


def _collect_full_text_resources(
    app: WebComPyApp, build_config: WebComPyBuildConfig, artifacts: Any
) -> dict[str, bytes] | None:
    if build_config.resource_transfer != "all-text":
        return None
    if not artifacts.resource_allow_list:
        return None
    from pathlib import PurePosixPath

    full: dict[str, bytes] = {}
    for rel_path in sorted(artifacts.resource_allow_list):
        if PurePosixPath(rel_path).suffix.lower() not in _TEXT_RESOURCE_EXTENSIONS:
            continue
        data = (build_config.app_package_path / rel_path).read_bytes()
        if len(data) > _TEXT_RESOURCE_MAX_BYTES:
            print(
                f"Warning: text resource {rel_path} ({len(data)} bytes) exceeds "
                f"{_TEXT_RESOURCE_MAX_BYTES} bytes; it will be embedded in every generated page.",
                file=sys.stderr,
                flush=True,
            )
        full[rel_path] = data
    total = sum(len(data) for data in full.values())
    if total > _TEXT_RESOURCE_MAX_TOTAL_BYTES:
        print(
            f"Warning: total text resources ({total} bytes) exceed {_TEXT_RESOURCE_MAX_TOTAL_BYTES} bytes; "
            "every generated page embeds the full set.",
            file=sys.stderr,
            flush=True,
        )
    return full
