"""ASGI application factory and development server runner."""

import asyncio
import json
import logging
import mimetypes
import os
import sys
from functools import partial
from importlib import import_module
from pathlib import Path
from typing import Any, Literal, cast

import aiofiles
import uvicorn
from sse_starlette.sse import EventSourceResponse
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import BaseRoute, Route
from starlette.types import ASGIApp

from webcompy.app._app import WebComPyApp
from webcompy.exception import WebComPyException
from webcompy_cli._argparser import get_params
from webcompy_cli._build import BuildArtifacts, resolve_build_artifacts
from webcompy_cli._css_assets import (
    STATIC_CSS_CACHE_CONTROL,
    STATIC_CSS_MEDIA_TYPE,
    STATIC_CSS_URL_PREFIX,
    substitute_static_html_placeholders,
)
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._lockfile_sync import resolve_worker_package_layouts
from webcompy_cli._pwa import (
    MANIFEST_FILENAME,
    MANIFEST_MEDIA_TYPE,
    PWA_OUTPUT_NAMES,
    SW_FILENAME,
    SW_MEDIA_TYPE,
    generate_sw,
    precache_entries_for_artifacts,
    serialize_manifest,
)
from webcompy_cli._static_files import get_static_files
from webcompy_cli._utils import discover_config
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_server._asgi import (
    WEBCOMPY_PREBUILT_DIR_ENV,
    _assemble_ssr_asgi,
    _build_dynamic_static_routes,
    _build_prebuilt_serving_components,
    _resolve_mounts,
    _resolve_static_routes,
)
from webcompy_server._html import PYODIDE_VERSION, generate_html, get_runtime_asset_prefix
from webcompy_server._prebuild import load_prebuild_manifest
from webcompy_server._runtime_assets import (
    RUNTIME_CACHE_CONTROL,
    RUNTIME_MEDIA_TYPE,
    RUNTIME_URL_PREFIX,
    read_runtime_file,
)

_DEV_SERVER_ARGS_ENV = "_WEBCOMPY_DEV_SERVER_ARGS"
_logger = logging.getLogger(__name__)


class _ServingApp:
    asgi: ASGIApp
    html_generator: partial[Any]
    hash_cache: list[str]
    artifacts: BuildArtifacts | None
    static_route_paths: tuple[str, ...]
    needs_hash_prerender: bool

    def __init__(
        self,
        asgi: ASGIApp,
        html_generator: partial[Any],
        hash_cache: list[str],
        artifacts: BuildArtifacts | None = None,
        static_route_paths: tuple[str, ...] = (),
        needs_hash_prerender: bool = True,
    ) -> None:
        self.asgi = asgi
        self.html_generator = html_generator
        self.hash_cache = hash_cache
        self.artifacts = artifacts
        self.static_route_paths = static_route_paths
        self.needs_hash_prerender = needs_hash_prerender


def _resolve_server_plugins(plugins_input: Any) -> tuple[Any, ...]:
    if not plugins_input:
        return ()
    resolved: Any = plugins_input() if callable(plugins_input) else plugins_input
    if not resolved:
        return ()
    return tuple(resolved)


def create_asgi_app(
    app: WebComPyApp,
    build_config: WebComPyBuildConfig,
    *,
    mode: Literal["prod", "dev"] = "prod",
    prebuilt_dir: str | Path | None = None,
    serve_assets: bool = True,
    single_file: bool = False,
) -> _ServingApp:
    """Create the ASGI application for serving the WebComPy app.

    When ``prebuilt_dir`` is omitted, resolves build artifacts, wires static,
    asset, and resource routes, and mounts the HTML and optional RPC and
    dev-reload routes. When ``prebuilt_dir`` is given, loads
    ``PrebuildManifest`` without running ``resolve_build_artifacts()``.

    See https://webcompy.net/llms.txt for LLM-readable server CLI docs.

    Args:
        app: Application instance to serve.
        build_config: Build configuration controlling artifact resolution.
        mode: Serving mode, ``"prod"`` or ``"dev"``.
        prebuilt_dir: Optional directory containing prebuilt artifacts. When
            provided, ``mode="dev"`` is rejected, build-time artifact
            resolution is skipped, and ``build_config.static_routes`` is not
            re-evaluated because materialized static routes are served from the
            prebuilt ``public/`` directory (use
            ``webcompy_server.create_prebuilt_asgi_app(..., static_routes=...)``
            when runtime static-route overrides are needed).
        serve_assets: Whether asset and prebuilt static routes should be
            served by the ASGI application.
        single_file: Whether generated HTML embeds inline JS, CSS, manifest,
            and Base64 archives for single-file distribution.

    Returns:
        A ``_ServingApp`` wrapping the ASGI app and its serving metadata.

    Raises:
        WebComPyException: If ``prebuilt_dir`` is combined with ``mode="dev"``,
            if ``single_file=True`` is combined with ``prebuilt_dir``,
            ``mode="dev"``, or incompatible ``build_config``/router options, or
            if manifest/mount/route validation fails.

    """
    if not isinstance(single_file, bool):
        raise WebComPyException(f"Invalid single_file: expected bool, got {type(single_file).__name__}")
    if single_file:
        if mode == "dev":
            raise WebComPyException("Cannot use single_file=True with mode='dev'; single_file requires mode='prod'.")
        if prebuilt_dir is not None:
            raise WebComPyException(
                "Cannot use single_file=True with prebuilt_dir; prebuilt artifacts require standard serving."
            )
        build_config._validate_single_file_constraints(app=app)
    server_plugins = _resolve_server_plugins(build_config.server.plugins)
    if prebuilt_dir is not None:
        if mode == "dev":
            raise WebComPyException("Cannot use mode='dev' with prebuilt_dir; prebuilt artifacts require mode='prod'.")
        build_config.server.dev = False
        manifest = load_prebuild_manifest(prebuilt_dir)
        asgi, html_generator, hash_cache, static_route_paths, needs_hash_prerender = _build_prebuilt_serving_components(
            app,
            manifest,
            mounts=build_config.server.mounts,
            static_routes=None,
            serve_assets=serve_assets,
            server_plugins=server_plugins,
        )
        return _ServingApp(
            asgi=asgi,
            html_generator=html_generator,
            hash_cache=hash_cache,
            artifacts=None,
            static_route_paths=static_route_paths,
            needs_hash_prerender=needs_hash_prerender,
        )

    build_config.server.dev = mode == "dev"
    artifacts = resolve_build_artifacts(app, build_config, dev_mode=build_config.server.dev)

    base_url = app.config.base_url

    static_url_prefix = "/" + base_url.strip("/") if base_url.strip("/") else ""

    async def send_app_package_file(request: Request):
        filename: str = request.path_params.get("filename", "")
        if artifacts.app_package_files and filename in artifacts.app_package_files:
            content, media_type = artifacts.app_package_files[filename]
            headers: dict[str, str] = {}
            if artifacts.dev_mode:
                if artifacts.fw_wheel_filename and filename == artifacts.fw_wheel_filename:
                    headers["Cache-Control"] = "max-age=86400, must-revalidate"
                else:
                    headers["Cache-Control"] = "no-cache"
            else:
                headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return Response(content, media_type=media_type, headers=headers)
        else:
            raise HTTPException(404)

    app_package_files_routes: list[Route] = [
        Route("/_webcompy-app-package/{filename:path}", send_app_package_file),
    ]
    if static_url_prefix:
        app_package_files_routes.append(
            Route(f"{static_url_prefix}/_webcompy-app-package/{{filename:path}}", send_app_package_file)
        )

    wasm_asset_routes: list[Route] = []
    wasm_asset_files = artifacts.wasm_asset_files
    if wasm_asset_files is not None:  # wasm_asset_files is set only when wasm_serving == "local"

        async def send_wasm_asset(request: Request):
            filename: str = request.path_params.get("filename", "")
            if filename in wasm_asset_files:
                asset_path = wasm_asset_files[filename]
                headers = {
                    "Cache-Control": (
                        "max-age=86400, must-revalidate"
                        if artifacts.dev_mode
                        else "public, max-age=31536000, immutable"
                    )
                }
                return FileResponse(asset_path, media_type="application/octet-stream", headers=headers)
            else:
                raise HTTPException(404)

        wasm_asset_routes.append(Route("/_webcompy-assets/packages/{filename:path}", send_wasm_asset))
        if static_url_prefix:
            wasm_asset_routes.append(
                Route(f"{static_url_prefix}/_webcompy-assets/packages/{{filename:path}}", send_wasm_asset)
            )

    runtime_asset_routes: list[Route] = []
    runtime_asset_files = artifacts.runtime_asset_files
    if runtime_asset_files is not None:  # runtime_asset_files is set only when runtime_serving == "local"

        async def send_runtime_asset(request: Request):
            filename: str = request.path_params.get("filename", "")
            if filename in runtime_asset_files:
                asset_path = runtime_asset_files[filename]
                media_type = mimetypes.guess_type(str(asset_path))[0] or "application/octet-stream"
                headers = {
                    "Cache-Control": (
                        "max-age=86400, must-revalidate"
                        if artifacts.dev_mode
                        else "public, max-age=31536000, immutable"
                    )
                }
                return FileResponse(asset_path, media_type=media_type, headers=headers)
            else:
                raise HTTPException(404)

        runtime_prefix = get_runtime_asset_prefix(PYODIDE_VERSION)
        runtime_asset_routes.append(Route(f"/{runtime_prefix}/{{filename:path}}", send_runtime_asset))
        if static_url_prefix:
            runtime_asset_routes.append(
                Route(f"{static_url_prefix}/{runtime_prefix}/{{filename:path}}", send_runtime_asset)
            )

    from webcompy_cli._secret_guard import adapt_allow_patterns_for_subdir

    static_file_routes: list[Route] = []
    static_files_dir = (build_config.app_package_path / build_config.static_files_dir).absolute()
    static_allow = adapt_allow_patterns_for_subdir(
        build_config.allow_secret_like_files,
        build_config.app_package_path,
        static_files_dir,
    )
    static_relative_paths = get_static_files(
        static_files_dir,
        allow_secret_like_files=static_allow,
    )
    from webcompy.ui._styles import (
        UI_STYLES_CACHE_CONTROL,
        UI_STYLES_MEDIA_TYPE,
        UI_STYLES_URL_PREFIX,
        load_ui_styles_manifest,
        read_ui_style_file,
    )

    ui_css_manifest = dict(getattr(artifacts, "ui_css_manifest", None) or load_ui_styles_manifest())
    static_css_files = getattr(artifacts, "static_css_files", None) or {}
    static_css_manifest = getattr(artifacts, "static_css_manifest", None) or {}
    app._server_static_asset_manifest = dict(static_css_manifest)

    for relative_path in static_relative_paths:
        if relative_path.lower().endswith(".css"):
            continue
        static_file = static_files_dir / relative_path
        if (media_type := mimetypes.guess_type(str(static_file))[0]) is None:
            media_type = "application/octet-stream"
        is_html = relative_path.lower().endswith(".html")

        async def send_file(
            request: Request,
            _static_file=static_file,
            _media_type=media_type,
            _is_html=is_html,
            _base_url=base_url,
            _ui_css_manifest=ui_css_manifest,
        ):
            async with aiofiles.open(_static_file, "rb") as f:
                content = await f.read()
            if _is_html:
                content = substitute_static_html_placeholders(
                    content,
                    base_url=_base_url,
                    ui_css_manifest=_ui_css_manifest,
                )
            return Response(content, media_type=_media_type)

        static_file_routes.append(Route("/" + relative_path, send_file))
        if static_url_prefix:
            static_file_routes.append(Route(static_url_prefix + "/" + relative_path, send_file))

    resource_routes: list[Route] = []
    resource_allow_list = artifacts.resource_allow_list
    if resource_allow_list is not None:
        base_url_stripped = "/" + app.config.base_url.strip("/") if app.config.base_url.strip("/") else ""

        async def send_resource(request: Request):
            path: str = request.path_params.get("path", "")
            if path not in resource_allow_list:  # type: ignore[operator]
                raise HTTPException(404)
            try:
                resolved = (build_config.app_package_path / path).resolve()
                resolved.relative_to(build_config.app_package_path.resolve())
            except (ValueError, OSError):
                raise HTTPException(403) from None
            media_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
            headers: dict[str, str] = {}
            if artifacts.dev_mode:
                headers["Cache-Control"] = "no-cache, must-revalidate"
            elif request.query_params.get("v", "").strip():
                headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                headers["Cache-Control"] = "public, max-age=3600"
            return FileResponse(resolved, media_type=media_type, headers=headers)

        resource_routes.append(Route(base_url_stripped + "/_webcompy-resource/{path:path}", send_resource))
        if base_url_stripped:
            resource_routes.append(Route("/_webcompy-resource/{path:path}", send_resource))

    allowed_ui_css = frozenset(ui_css_manifest.values())

    async def send_framework_ui_css(request: Request):
        filename: str = request.path_params.get("filename", "")
        if "/" in filename or "\\" in filename or filename.startswith(".") or filename not in allowed_ui_css:
            raise HTTPException(404)
        try:
            content = read_ui_style_file(filename)
        except KeyError:
            raise HTTPException(404) from None
        headers = {
            "Cache-Control": ("no-cache, must-revalidate" if artifacts.dev_mode else UI_STYLES_CACHE_CONTROL),
        }
        return Response(content, media_type=UI_STYLES_MEDIA_TYPE, headers=headers)

    framework_ui_routes: list[Route] = [
        Route(f"/{UI_STYLES_URL_PREFIX}/{{filename:path}}", send_framework_ui_css),
    ]
    if static_url_prefix:
        framework_ui_routes.append(
            Route(f"{static_url_prefix}/{UI_STYLES_URL_PREFIX}/{{filename:path}}", send_framework_ui_css)
        )

    async def send_static_css(request: Request):
        rel_path: str = request.path_params.get("path", "")
        entry = static_css_files.get(rel_path)
        if entry is None:
            raise HTTPException(404)
        content, media_type = entry
        headers = {
            "Cache-Control": ("no-cache, must-revalidate" if artifacts.dev_mode else STATIC_CSS_CACHE_CONTROL),
        }
        return Response(content, media_type=media_type or STATIC_CSS_MEDIA_TYPE, headers=headers)

    static_css_routes: list[Route] = [
        Route(f"/{STATIC_CSS_URL_PREFIX}/{{path:path}}", send_static_css),
    ]
    if static_url_prefix:
        static_css_routes.append(Route(f"{static_url_prefix}/{STATIC_CSS_URL_PREFIX}/{{path:path}}", send_static_css))

    worker_script_routes: list[Route] = []
    worker_script_files = artifacts.worker_script_files
    if worker_script_files:

        async def send_worker_script(request: Request) -> Response:
            filename = str(request.path_params.get("filename", ""))
            entry = worker_script_files.get(filename)
            if entry is None:
                raise HTTPException(404)
            content, media_type = entry
            headers = {"Cache-Control": ("no-cache" if artifacts.dev_mode else "public, max-age=31536000, immutable")}
            return Response(content, media_type=media_type, headers=headers)

        worker_script_routes.append(Route("/_webcompy-worker/{filename:path}", send_worker_script))
        if static_url_prefix:
            worker_script_routes.append(
                Route(f"{static_url_prefix}/_webcompy-worker/{{filename:path}}", send_worker_script)
            )

    async def send_js_runtime(request: Request) -> Response:
        filename = str(request.path_params.get("filename", ""))
        try:
            content = read_runtime_file(filename)
        except KeyError:
            raise HTTPException(404) from None
        return Response(
            content,
            media_type=RUNTIME_MEDIA_TYPE,
            headers={"Cache-Control": RUNTIME_CACHE_CONTROL},
        )

    js_runtime_routes: list[Route] = [
        Route(f"/{RUNTIME_URL_PREFIX}/{{filename:path}}", send_js_runtime),
    ]
    if static_url_prefix:
        js_runtime_routes.append(Route(f"{static_url_prefix}/{RUNTIME_URL_PREFIX}/{{filename:path}}", send_js_runtime))

    pwa_enabled = build_config.pwa.enabled
    pwa_routes: list[Route] = []
    if pwa_enabled:
        manifest_content = serialize_manifest(build_config.pwa, base_url).encode("utf-8")
        precache = precache_entries_for_artifacts(build_config.pwa, artifacts)
        sw_content = generate_sw(build_config.pwa, artifacts.app_version, precache).encode("utf-8")
        base_url_prefix = "/" + base_url.strip("/") if base_url.strip("/") else ""

        async def send_manifest(request: Request):
            return Response(manifest_content, media_type=MANIFEST_MEDIA_TYPE)

        async def send_service_worker(request: Request):
            return Response(sw_content, media_type=SW_MEDIA_TYPE, headers={"Cache-Control": "no-cache"})

        pwa_routes.append(Route(f"/{MANIFEST_FILENAME}", send_manifest))
        pwa_routes.append(Route(f"/{SW_FILENAME}", send_service_worker))
        if base_url_prefix:
            pwa_routes.append(Route(f"{base_url_prefix}/{MANIFEST_FILENAME}", send_manifest))
            pwa_routes.append(Route(f"{base_url_prefix}/{SW_FILENAME}", send_service_worker))
        collisions = sorted(PWA_OUTPUT_NAMES.intersection(static_relative_paths))
        if collisions:
            print(
                f"Warning: static files {collisions} are shadowed by framework-generated PWA files",
                file=sys.stderr,
                flush=True,
            )

    html_generator = partial(
        generate_html,
        app_package_name=build_config.app_package_path.name,
        dev_mode=artifacts.dev_mode,
        prerender=True,
        wheel_filename=artifacts.wheel_filename,
        pyodide_package_names=artifacts.pyodide_package_names,
        wasm_local_urls=artifacts.wasm_local_urls,
        lockfile_url=artifacts.lockfile_url,
        runtime_serving=artifacts.runtime_serving,
        extra_wheel_filenames=artifacts.extra_wheel_filenames,
        app_package_path=build_config.app_package_path,
        pwa_enabled=pwa_enabled,
        ui_css_manifest=ui_css_manifest,
        static_css_manifest=static_css_manifest or None,
        resource_version=None if artifacts.dev_mode else artifacts.resource_version,
        runtime_asset_files=tuple(sorted(artifacts.runtime_asset_files)) if artifacts.runtime_asset_files else None,
        worker_scripts=artifacts.worker_script_map,
        worker_packages=artifacts.worker_packages,
        worker_dep_archives=artifacts.worker_dep_archives,
        worker_fw_archives=artifacts.worker_fw_archives,
        worker_lockfile_url=artifacts.worker_lockfile_url,
        single_file=single_file,
        app_package_files=artifacts.app_package_files if single_file else None,
        worker_script_files=artifacts.worker_script_files if single_file else None,
    )

    # Mutable cache for hash-mode pre-rendered HTML
    _hash_cache: list[str] = []

    if build_config.server.dev:

        async def loop():
            while True:
                await asyncio.sleep(60)
                yield None

        async def sse(_: Request):
            return EventSourceResponse(loop())

        dev_routes: list[BaseRoute] = [Route("/_webcompy_reload", endpoint=sse)]
    else:
        dev_routes = []

    mount_entries = _resolve_mounts(app, build_config.server.mounts)

    virtual_static_entries = _resolve_static_routes(
        app,
        build_config.static_routes,
        static_relative_paths,
        pwa_enabled=pwa_enabled,
        mount_prefixes=tuple(prefix for prefix, _ in mount_entries),
    )
    virtual_static_routes = _build_dynamic_static_routes(
        virtual_static_entries,
        base_url_prefix=static_url_prefix,
        dev_mode=artifacts.dev_mode,
    )

    asset_routes: list[BaseRoute] = (
        [
            *app_package_files_routes,
            *wasm_asset_routes,
            *runtime_asset_routes,
            *framework_ui_routes,
            *static_css_routes,
            *js_runtime_routes,
            *worker_script_routes,
            *resource_routes,
            *pwa_routes,
            *static_file_routes,
        ]
        if serve_assets
        else []
    )

    asgi = _assemble_ssr_asgi(
        app,
        html_generator=html_generator,
        hash_cache=_hash_cache,
        dev_routes=dev_routes,
        asset_routes=asset_routes,
        virtual_static_routes=virtual_static_routes,
        mount_entries=mount_entries,
        ssr_enabled=True,
        serve_prerendered=False,
        include_html_catchall=True,
        configure_fetch=True,
        server_plugins=server_plugins,
    )

    return _ServingApp(
        asgi=asgi,
        html_generator=html_generator,
        hash_cache=_hash_cache,
        artifacts=artifacts,
        static_route_paths=tuple(rel_path for rel_path, _ in virtual_static_entries),
    )


async def _pre_render_hash_mode_html(
    app: WebComPyApp,
    html_generator: partial,
    hash_cache: list[str],
) -> None:
    ctx = app.create_render_context("/")
    try:
        html = await html_generator(ctx)
        hash_cache.append(html)
    finally:
        ctx.dispose()


def _apply_cli_overrides(build_config: WebComPyBuildConfig, args: dict[str, Any]) -> None:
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
    single_file = args.get("single_file")
    if single_file is not None:
        build_config.single_file = single_file
    build_config.resolve_standalone()
    build_config.validate_single_file()


def _create_dev_asgi_app() -> ASGIApp:
    raw = os.environ.get(_DEV_SERVER_ARGS_ENV)
    if not raw:
        raise WebComPyException(f"Missing {_DEV_SERVER_ARGS_ENV} environment variable for dev server factory")
    payload: dict[str, Any] = json.loads(raw)
    script_target = payload.get("script_target")
    if script_target is not None:
        from webcompy_cli._script_runner import (
            SCRIPT_PACKAGE_NAME,
            ScriptStaging,
            load_staged_build_config,
            parse_pep723_metadata,
            refresh_script_staging,
            resolve_script_cache_dir,
        )

        staging_root = Path(script_target["staging_root"])
        package_dir = staging_root / SCRIPT_PACKAGE_NAME
        staging = ScriptStaging(
            script_path=Path(script_target["script_path"]),
            target_attr=script_target.get("target_attr"),
            staging_root=staging_root,
            package_dir=package_dir,
            user_script_path=package_dir / "_user_script.py",
            app_wrapper_path=package_dir / "app.py",
            lockfile_path=Path(script_target["lockfile_path"]),
            modules_dir=Path(script_target.get("modules_dir") or resolve_script_cache_dir()),
        )
        refresh_script_staging(staging)
        pep723 = parse_pep723_metadata(staging.user_script_path.read_text(encoding="utf-8"), staging.script_path)
        build_config, _ = load_staged_build_config(
            staging,
            pep723=pep723,
            cli_args=payload,
            locked_port=script_target["locked_port"],
            for_server=True,
        )
        app = build_config.app
        assert app is not None
        serving = create_asgi_app(app, build_config, mode="dev")
        if app.router_mode != "history":
            asyncio.run(_pre_render_hash_mode_html(app, serving.html_generator, serving.hash_cache))
        return serving.asgi
    app_module_name = payload.get("app_module")
    if app_module_name:
        mod = import_module(app_module_name)
        build_config = WebComPyBuildConfig(mod)
    else:
        build_config = discover_config(payload.get("config"))
    app = build_config.app
    _apply_cli_overrides(build_config, payload)
    assert app is not None
    serving = create_asgi_app(app, build_config, mode="dev")
    if app.router_mode != "history":
        asyncio.run(_pre_render_hash_mode_html(app, serving.html_generator, serving.hash_cache))
    return serving.asgi


def _collect_dev_reload_dirs(
    build_config: WebComPyBuildConfig,
    *,
    app: WebComPyApp | None = None,
) -> list[str]:
    dirs: list[str] = [str(build_config.app_package_path)]
    seen: set[Path] = {build_config.app_package_path.resolve()}
    layouts = resolve_worker_package_layouts(build_config, app=app)
    for worker_name in sorted(layouts):
        pkg_dir = layouts[worker_name].pkg_dir.resolve()
        if pkg_dir not in seen:
            seen.add(pkg_dir)
            dirs.append(str(pkg_dir))
    return dirs


def run_server(app: WebComPyApp | None = None):
    """Run the development or production ASGI server.

    Args:
        app: Application instance to serve. When ``None``, the
            configuration is discovered via ``discover_config`` and CLI
            flags override the build and server options.

    Raises:
        WebComPyCliException: When ``--prebuilt`` is combined with ``--dev`` or
            build-time override CLI flags.

    """
    _, args = get_params()
    app_was_none = app is None
    importable_app_module: str | None = None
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
        elif app_module.__name__ != "__main__":
            importable_app_module = app_module.__name__
        build_config = WebComPyBuildConfig(app_module)

    prebuilt_arg = args.get("prebuilt")
    if prebuilt_arg is not None:
        if build_config.single_file:
            print(
                "Warning: single_file=True applies only to 'webcompy generate'; "
                "ignoring single_file and continuing in standard server mode.",
                file=sys.stderr,
                flush=True,
            )
        incompatible: list[tuple[str, bool]] = [
            ("--dev", bool(args.get("dev"))),
            ("--serve-all-deps / --no-serve-all-deps", args.get("serve_all_deps") is not None),
            ("--wasm-serving", args.get("wasm_serving") is not None),
            ("--runtime-serving", args.get("runtime_serving") is not None),
            ("--standalone / --no-standalone", args.get("standalone") is not None),
            ("--wheel-mode", args.get("wheel_mode") is not None),
        ]
        for flag_name, is_set in incompatible:
            if is_set:
                raise WebComPyCliException(f"Cannot combine --prebuilt with {flag_name}.")

        if isinstance(prebuilt_arg, str) and prebuilt_arg.strip():
            raw_path = Path(prebuilt_arg.strip())
            resolved_prebuilt = raw_path.resolve() if raw_path.is_absolute() else (Path.cwd() / raw_path).resolve()
        elif env_dir := os.environ.get(WEBCOMPY_PREBUILT_DIR_ENV, "").strip():
            resolved_prebuilt = Path(env_dir).resolve()
        else:
            resolved_prebuilt = (build_config.app_package_path / build_config.prebuild_dir).resolve()

        port = args.get("port") or build_config.server.port
        assert app is not None
        serve_assets = not bool(args.get("no_serve_assets"))
        serving = create_asgi_app(
            app,
            build_config,
            mode="prod",
            prebuilt_dir=resolved_prebuilt,
            serve_assets=serve_assets,
        )
        if app.router_mode != "history" and getattr(serving, "needs_hash_prerender", True):
            asyncio.run(_pre_render_hash_mode_html(app, serving.html_generator, serving.hash_cache))
        uvicorn.run(serving.asgi, host="0.0.0.0", port=port, reload=False)
    else:
        _apply_cli_overrides(build_config, args)
        if build_config.single_file:
            print(
                "Warning: single_file=True applies only to 'webcompy generate'; "
                "ignoring single_file and continuing in standard server mode.",
                file=sys.stderr,
                flush=True,
            )

        port = args.get("port") or build_config.server.port
        assert app is not None
        is_dev = bool(args.get("dev") or build_config.server.dev)

        if is_dev and (app_was_none or importable_app_module is not None):
            reload_dirs = _collect_dev_reload_dirs(build_config, app=app)
            payload = {
                "config": args.get("config") if app_was_none else None,
                "app_module": importable_app_module,
                "serve_all_deps": args.get("serve_all_deps"),
                "wasm_serving": args.get("wasm_serving"),
                "runtime_serving": args.get("runtime_serving"),
                "standalone": args.get("standalone"),
                "wheel_mode": args.get("wheel_mode"),
            }
            prev_env = os.environ.get(_DEV_SERVER_ARGS_ENV)
            os.environ[_DEV_SERVER_ARGS_ENV] = json.dumps(payload)
            try:
                uvicorn.run(
                    "webcompy_cli._server:_create_dev_asgi_app",
                    host="0.0.0.0",
                    port=port,
                    reload=True,
                    reload_dirs=reload_dirs,
                    app_dir=os.getcwd(),
                    factory=True,
                )
            finally:
                if prev_env is None:
                    os.environ.pop(_DEV_SERVER_ARGS_ENV, None)
                else:
                    os.environ[_DEV_SERVER_ARGS_ENV] = prev_env
        else:
            if is_dev:
                _logger.warning(
                    "File-watch reload is unavailable when passing a non-importable WebComPyApp directly to run_server(); "
                    "starting dev server with reload=False."
                )

            mode: Literal["prod", "dev"] = "dev" if is_dev else "prod"
            serving = create_asgi_app(app, build_config, mode=mode)

            if app.router_mode != "history" and getattr(serving, "needs_hash_prerender", True):
                asyncio.run(_pre_render_hash_mode_html(app, serving.html_generator, serving.hash_cache))

            uvicorn.run(serving.asgi, host="0.0.0.0", port=port, reload=False)


def _read_file_stat(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def _create_single_file_reloader(
    config: Any,
    *,
    target: Any,
    sockets: list[Any],
    watch_file: Path,
) -> Any:
    from uvicorn.supervisors.basereload import BaseReload

    class _SingleFileReload(BaseReload):
        def __init__(self) -> None:
            super().__init__(config=config, target=target, sockets=sockets)
            self.reloader_name = "SingleFileReload"
            self._watch_file = watch_file
            self._last_stat = _read_file_stat(watch_file)

        def should_restart(self) -> list[Path] | None:
            self.pause()
            current_stat = _read_file_stat(self._watch_file)
            if current_stat is None or current_stat == self._last_stat:
                return None
            self._last_stat = current_stat
            return [self._watch_file]

    return _SingleFileReload()


def _run_single_file_reloader(
    target_import: str,
    *,
    host: str,
    port: int,
    watch_file: Path,
) -> None:
    config = uvicorn.Config(
        target_import,
        host=host,
        port=port,
        reload=True,
        factory=True,
    )
    server = uvicorn.Server(config=config)
    sock = config.bind_socket()
    reloader = _create_single_file_reloader(
        config,
        target=server.run,
        sockets=[sock],
        watch_file=watch_file,
    )
    import contextlib

    with contextlib.suppress(KeyboardInterrupt):
        reloader.run()


def run_script_server() -> None:
    """Run the development server for a single Python script target."""
    from webcompy_cli._script_runner import (
        cleanup_script_staging,
        create_script_staging,
        load_staged_build_config,
        parse_pep723_metadata,
        parse_script_target,
    )

    _, args = get_params()
    script_path, target_attr = parse_script_target(str(args["target"]))
    staging = create_script_staging(script_path, target_attr)
    prev_env = os.environ.get(_DEV_SERVER_ARGS_ENV)
    try:
        pep723 = parse_pep723_metadata(staging.user_script_path.read_text(encoding="utf-8"), staging.script_path)
        build_config, _ = load_staged_build_config(
            staging,
            pep723=pep723,
            cli_args=args,
            for_server=True,
        )
        locked_port = build_config.server.port
        app = build_config.app
        assert app is not None
        no_reload = bool(args.get("no_reload"))
        if no_reload:
            serving = create_asgi_app(app, build_config, mode="dev")
            if app.router_mode != "history" and getattr(serving, "needs_hash_prerender", True):
                asyncio.run(_pre_render_hash_mode_html(app, serving.html_generator, serving.hash_cache))
            uvicorn.run(serving.asgi, host="0.0.0.0", port=locked_port, reload=False)
        else:
            payload = {
                "script_target": {
                    "script_path": str(script_path),
                    "target_attr": target_attr,
                    "staging_root": str(staging.staging_root),
                    "lockfile_path": str(staging.lockfile_path),
                    "modules_dir": str(staging.modules_dir),
                    "locked_port": locked_port,
                },
                "dep": args.get("dep"),
                "serve_all_deps": args.get("serve_all_deps"),
                "wasm_serving": args.get("wasm_serving"),
                "runtime_serving": args.get("runtime_serving"),
                "standalone": args.get("standalone"),
                "wheel_mode": args.get("wheel_mode"),
            }
            os.environ[_DEV_SERVER_ARGS_ENV] = json.dumps(payload)
            _run_single_file_reloader(
                "webcompy_cli._server:_create_dev_asgi_app",
                host="0.0.0.0",
                port=locked_port,
                watch_file=script_path,
            )
    finally:
        if prev_env is None:
            os.environ.pop(_DEV_SERVER_ARGS_ENV, None)
        else:
            os.environ[_DEV_SERVER_ARGS_ENV] = prev_env
        cleanup_script_staging(staging)
