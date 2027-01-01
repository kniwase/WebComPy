"""Shared ASGI assembly and prebuilt production server builder."""

from __future__ import annotations

import asyncio
import inspect
import mimetypes
import os
from collections.abc import Awaitable, Callable, Mapping, Sequence
from functools import partial
from operator import truth
from pathlib import Path
from re import compile as re_compile
from re import escape as re_escape
from typing import TYPE_CHECKING, Any, Final

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from starlette.routing import BaseRoute, Match, Mount, Route, WebSocketRoute

import webcompy.utils._environment as _env_mod
from webcompy.di import inject
from webcompy.exception import WebComPyException
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.ports._resource import ResourcePort
from webcompy.ui._styles import UI_STYLES_CACHE_CONTROL, UI_STYLES_MEDIA_TYPE, UI_STYLES_URL_PREFIX
from webcompy.ui.theme._server import read_theme_from_cookie
from webcompy_server._context import ServerRenderContext
from webcompy_server._html import generate_html, get_runtime_asset_prefix
from webcompy_server._plugin import ServerPlugin, ServerPluginRunner, compose_server_lifespan
from webcompy_server._prebuild import (
    PrebuildManifest,
    load_prebuild_manifest,
    validate_prebuild_manifest,
)
from webcompy_server._runtime_assets import (
    RUNTIME_CACHE_CONTROL,
    RUNTIME_MEDIA_TYPE,
    RUNTIME_URL_PREFIX,
    read_runtime_file,
)
from webcompy_server._static_route import StaticRoute
from webcompy_server.ports._resource import InMemoryServerResourcePort, ServerResourcePort

if TYPE_CHECKING:
    from starlette.requests import Request
    from starlette.types import ASGIApp, Receive, Scope, Send

    from webcompy.app._app import WebComPyApp
    from webcompy.app._render_context import RenderContext
    from webcompy.rpc._registry import ProcedureRegistry

WEBCOMPY_PREBUILT_DIR_ENV: Final[str] = "WEBCOMPY_PREBUILT_DIR"
"""Environment variable consulted when ``prebuilt`` is omitted."""

MANIFEST_FILENAME: Final[str] = "manifest.webmanifest"
"""Filename of the generated Web App Manifest."""

SW_FILENAME: Final[str] = "sw.js"
"""Filename of the generated PWA Service Worker."""

PWA_OUTPUT_NAMES: Final[frozenset[str]] = frozenset({MANIFEST_FILENAME, SW_FILENAME})
"""Filenames reserved for framework-generated PWA assets."""

MANIFEST_MEDIA_TYPE: Final[str] = "application/manifest+json"
"""MIME media type served for ``manifest.webmanifest``."""

SW_MEDIA_TYPE: Final[str] = "application/javascript"
"""MIME media type served for ``sw.js``."""


def _file_response(
    path: Path,
    *,
    media_type: str,
    headers: Mapping[str, str] | None = None,
    status_code: int = 200,
) -> Response:
    if not path.is_file():
        raise HTTPException(404)
    resolved_headers = dict(headers) if headers else None
    if _env_mod.IS_EMSCRIPTEN or status_code != 200:
        return Response(
            path.read_bytes(),
            status_code=status_code,
            media_type=media_type,
            headers=resolved_headers,
        )
    return FileResponse(path, media_type=media_type, headers=resolved_headers)


async def _call_static_handler(
    handler: Callable[[], bytes | str | Awaitable[bytes | str]],
) -> bytes:
    if inspect.iscoroutinefunction(handler):
        payload = await handler()
    elif _env_mod.IS_EMSCRIPTEN:
        payload = handler()
        if inspect.isawaitable(payload):
            payload = await payload
    else:
        payload = await asyncio.to_thread(handler)
        if inspect.isawaitable(payload):
            payload = await payload
    return payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)


def _normalize_mount_prefix(prefix: str) -> str:
    return "/" + prefix.strip("/") if prefix.strip("/") else "/"


def _page_static_prefix(path: str) -> list[str]:
    segments: list[str] = []
    for seg in path.strip("/").split("/"):
        if not seg or "{" in seg:
            break
        segments.append(seg)
    return segments


def _resolve_mounts(
    app: WebComPyApp,
    mounts_input: Mapping[str, ASGIApp] | Callable[[], Mapping[str, ASGIApp] | None] | None,
) -> list[tuple[str, ASGIApp]]:
    if mounts_input is None:
        return []
    mount_map = mounts_input() if callable(mounts_input) else mounts_input
    if mount_map is None:
        return []
    if not isinstance(mount_map, Mapping):
        raise WebComPyException(
            f"WebComPyServerConfig.mounts callable must return a dict[str, ASGIApp], got {type(mount_map).__name__}"
        )
    conflicts: list[str] = []
    resolved: list[tuple[str, ASGIApp]] = []
    for prefix, asgi_app in mount_map.items():
        normalized = _normalize_mount_prefix(prefix)
        if normalized == "/":
            conflicts.append(f"  '{prefix}': mounting at '/' would shadow all page routes")
            continue
        if normalized.startswith("/_webcompy"):
            conflicts.append(f"  '{prefix}': prefixes starting with '/_webcompy' are reserved by the framework")
            continue
        mount_segments = normalized.strip("/").split("/")
        for route in app.routes or []:
            static = _page_static_prefix(route[0])
            if len(static) >= len(mount_segments) and static[: len(mount_segments)] == mount_segments:
                conflicts.append(f"  '{prefix}': collides with page route '/{route[0]}'")
        resolved.append((normalized, asgi_app))

    if conflicts:
        raise WebComPyException("ASGI mount path collisions detected:\n" + "\n".join(dict.fromkeys(conflicts)))
    return resolved


def _resolve_static_routes(
    app: WebComPyApp,
    static_routes_input: Sequence[StaticRoute] | Callable[[], Sequence[StaticRoute] | None] | None,
    static_relative_paths: tuple[str, ...],
    *,
    pwa_enabled: bool = False,
    mount_prefixes: tuple[str, ...] = (),
) -> list[tuple[str, StaticRoute]]:
    if static_routes_input is None:
        return []
    raw_routes = static_routes_input() if callable(static_routes_input) else static_routes_input
    if raw_routes is None:
        return []
    if isinstance(raw_routes, (str, bytes)) or not isinstance(raw_routes, Sequence):
        raise WebComPyException(
            "WebComPyBuildConfig.static_routes callable must return a sequence of StaticRoute, "
            f"got {type(raw_routes).__name__}"
        )

    page_paths = {route[0].strip("/") for route in (app.routes or []) if route[0].strip("/")}
    static_file_set = set(static_relative_paths)
    pwa_outputs = PWA_OUTPUT_NAMES if pwa_enabled else frozenset()
    normalized_mounts = tuple(p.strip("/") for p in mount_prefixes if p.strip("/"))
    seen: set[str] = set()
    errors: list[str] = []
    resolved: list[tuple[str, StaticRoute]] = []

    for entry in raw_routes:
        if not isinstance(entry, StaticRoute):
            errors.append(f"  expected StaticRoute instance, got {type(entry).__name__}")
            continue
        raw_path = entry.path
        if not raw_path or "\\" in raw_path or raw_path.strip("/") == "":
            errors.append(f"  {raw_path!r}: virtual static route path must be a non-empty non-root path")
            continue
        if raw_path != "/" and raw_path.endswith("/"):
            errors.append(f"  {raw_path!r}: virtual static route path must not end with '/'")
            continue
        if "{" in raw_path or "}" in raw_path:
            errors.append(f"  {raw_path!r}: virtual static route path must not contain '{{' or '}}' characters")
            continue
        rel_path = raw_path.lstrip("/")
        segments = rel_path.split("/")
        if any(seg in ("", ".", "..") for seg in segments):
            errors.append(f"  {raw_path!r}: virtual static route path contains an invalid segment")
            continue
        if rel_path.startswith("_webcompy"):
            errors.append(f"  {raw_path!r}: prefixes starting with '/_webcompy' are reserved by the framework")
            continue
        if rel_path in ("index.html", "404.html"):
            errors.append(f"  {raw_path!r}: collides with framework-generated HTML output '/{rel_path}'")
            continue
        if rel_path in seen:
            errors.append(f"  {raw_path!r}: duplicate virtual static route path")
            continue
        if any(other.startswith(rel_path + "/") or rel_path.startswith(other + "/") for other in seen):
            errors.append(f"  {raw_path!r}: directory prefix overlaps another virtual static route")
            continue
        if (
            rel_path in page_paths
            or any(page_path.startswith(rel_path + "/") for page_path in page_paths)
            or any(rel_path == f"{page_path}/index.html" for page_path in page_paths)
        ):
            errors.append(f"  {raw_path!r}: collides with page route '/{rel_path}'")
            continue
        if rel_path in pwa_outputs:
            errors.append(f"  {raw_path!r}: collides with framework-generated PWA output '/{rel_path}'")
            continue
        if rel_path in static_file_set or any(
            sf.startswith(rel_path + "/") or rel_path.startswith(sf + "/") for sf in static_file_set
        ):
            errors.append(f"  {raw_path!r}: collides with static file '{rel_path}'")
            continue
        if any(
            rel_path == m or rel_path.startswith(m + "/") or m.startswith(rel_path + "/") for m in normalized_mounts
        ):
            errors.append(f"  {raw_path!r}: collides with ASGI mount prefix '/{rel_path}'")
            continue
        seen.add(rel_path)
        resolved.append((rel_path, entry))

    if errors:
        raise WebComPyException("Virtual static route errors detected:\n" + "\n".join(dict.fromkeys(errors)))
    return resolved


def _normalize_static_route_headers(
    rel_path: str,
    static_route: StaticRoute,
    *,
    dev_mode: bool = False,
) -> tuple[str, str]:
    media_type = static_route.media_type or mimetypes.guess_type(rel_path)[0] or "application/octet-stream"
    if media_type.startswith("text/") and "charset=" not in media_type.lower():
        media_type = f"{media_type}; charset=utf-8"
    cache_control = (
        static_route.cache_control
        if static_route.cache_control is not None
        else ("no-cache, must-revalidate" if dev_mode else "public, max-age=0, must-revalidate")
    )
    return media_type, cache_control


def _build_dynamic_static_routes(
    static_entries: Sequence[tuple[str, StaticRoute]],
    *,
    base_url_prefix: str,
    dev_mode: bool,
) -> list[Route]:
    routes: list[Route] = []
    for rel_path, static_route in static_entries:
        resolved_media_type, resolved_cache_control = _normalize_static_route_headers(
            rel_path,
            static_route,
            dev_mode=dev_mode,
        )
        cached_body: list[bytes] = []

        async def send_virtual_static(
            request: Request,
            _handler=static_route.handler,
            _media_type=resolved_media_type,
            _cache_control=resolved_cache_control,
            _dev_mode=dev_mode,
            _cache=cached_body,
        ):
            if not _dev_mode and _cache:
                return Response(_cache[0], media_type=_media_type, headers={"Cache-Control": _cache_control})

            body = await _call_static_handler(_handler)
            if not _dev_mode and not _cache:
                _cache.append(body)
            return Response(body, media_type=_media_type, headers={"Cache-Control": _cache_control})

        routes.append(Route("/" + rel_path, send_virtual_static))
        if base_url_prefix:
            routes.append(Route(base_url_prefix + "/" + rel_path, send_virtual_static))
    return routes


class _StaticMapRoute(BaseRoute):
    """Exact O(1) dictionary-backed route for prebuilt static files and assets."""

    def __init__(self, entries: Mapping[str, tuple[Path, str, str | None]]) -> None:
        self._entries = dict(entries)

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if scope.get("type") != "http":
            return Match.NONE, {}
        path = scope.get("path", "")
        if path in self._entries:
            if scope.get("method", "GET") in ("GET", "HEAD"):
                return Match.FULL, {}
            return Match.PARTIAL, {"methods": ("GET", "HEAD")}
        return Match.NONE, {}

    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        entry = self._entries.get(path)
        if entry is None:
            resp: Response = PlainTextResponse("Not Found", status_code=404)
            await resp(scope, receive, send)
            return
        if scope.get("method", "GET") not in ("GET", "HEAD"):
            resp = PlainTextResponse("Method Not Allowed", status_code=405, headers={"Allow": "GET, HEAD"})
            await resp(scope, receive, send)
            return
        file_path, media_type, cache_control = entry
        headers = {"Cache-Control": cache_control} if cache_control is not None else None
        resp = _file_response(file_path, media_type=media_type, headers=headers)
        await resp(scope, receive, send)


def _make_rpc_route(
    registry: ProcedureRegistry,
    path: str,
    *,
    plugin_runner: ServerPluginRunner | None = None,
) -> Route:
    from webcompy_server.rpc import create_dispatcher_app

    return Route(path, create_dispatcher_app(registry, plugin_runner=plugin_runner), methods=["POST"])


def _make_rpc_ws_route(
    registry: ProcedureRegistry,
    path: str,
    *,
    plugin_runner: ServerPluginRunner | None = None,
) -> WebSocketRoute:
    from webcompy_server.rpc import create_rpc_ws_endpoint

    return WebSocketRoute(path, create_rpc_ws_endpoint(registry, plugin_runner=plugin_runner))


def _build_rpc_routes(
    app: WebComPyApp,
    *,
    plugin_runner: ServerPluginRunner | None = None,
) -> tuple[list[BaseRoute], list[str]]:
    if app._rpc_registry is None:
        return [], []
    rpc_routes: list[BaseRoute] = []
    rpc_mount_prefixes: list[str] = []
    rpc_registry = app.rpc
    if rpc_registry.has_procedures:
        rpc_routes.append(_make_rpc_route(rpc_registry, rpc_registry.path, plugin_runner=plugin_runner))
        rpc_routes.append(_make_rpc_ws_route(rpc_registry, rpc_registry.path, plugin_runner=plugin_runner))
        prefixed_rpc_path = app.config.base_url.rstrip("/") + rpc_registry.path
        if prefixed_rpc_path != rpc_registry.path:
            rpc_routes.append(_make_rpc_route(rpc_registry, prefixed_rpc_path, plugin_runner=plugin_runner))
            rpc_routes.append(_make_rpc_ws_route(rpc_registry, prefixed_rpc_path, plugin_runner=plugin_runner))
            rpc_mount_prefixes.append(prefixed_rpc_path)
    return rpc_routes, rpc_mount_prefixes


def _read_initial_theme(cookie_header: str) -> Any:
    if not cookie_header:
        return None
    return read_theme_from_cookie({"cookie": cookie_header})


def _extract_ssr_forwarded_headers(request: Request) -> dict[str, str]:
    forwarded: dict[str, str] = {}
    cookie_header = request.headers.get("cookie", "")
    if cookie_header:
        forwarded["cookie"] = cookie_header
    auth_header = request.headers.get("authorization", "")
    if auth_header:
        forwarded["authorization"] = auth_header
    return forwarded


def _extract_requested_path(request: Request, base_url_segment: str, base_url_stripper: Callable[[str], str]) -> str:
    raw_path = str(request.path_params.get("path", ""))
    root_path = str(request.scope.get("root_path", ""))
    if base_url_segment and not root_path:
        normalized = "/" + raw_path.lstrip("/")
        return base_url_stripper(normalized).strip("/")
    return base_url_stripper(raw_path).strip("/")


def _accepts_html(request: Request) -> bool:
    return any(
        part.split(";", 1)[0].strip().lower() == "text/html" for part in request.headers.get("accept", "").split(",")
    )


def _assemble_ssr_asgi(
    app: WebComPyApp,
    *,
    html_generator: Callable[[RenderContext], Any],
    hash_cache: list[str],
    dev_routes: Sequence[BaseRoute] = (),
    asset_routes: Sequence[BaseRoute] = (),
    static_map_routes: Sequence[BaseRoute] = (),
    virtual_static_routes: Sequence[BaseRoute] = (),
    mount_entries: Sequence[tuple[str, ASGIApp]] = (),
    prerendered_html_files: Mapping[str, Path] | None = None,
    html_404_file: Path | None = None,
    ssr_enabled: bool = True,
    serve_prerendered: bool = True,
    include_html_catchall: bool = True,
    configure_fetch: bool = True,
    server_plugins: Sequence[ServerPlugin] = (),
) -> Starlette:
    base_url = app.config.base_url
    base_url_segment = base_url.strip("/")
    base_url_stripper = (
        partial(re_compile("^" + re_escape("/" + base_url_segment) + "(?=/|$)").sub, "")
        if base_url_segment
        else lambda value: value
    )
    prerender_map = dict(prerendered_html_files) if prerendered_html_files else {}

    lifespan_callable = compose_server_lifespan(server_plugins)
    plugin_runner = lifespan_callable.runner

    routes: list[BaseRoute] = [
        *dev_routes,
        *asset_routes,
        *virtual_static_routes,
        *static_map_routes,
        *[Mount(path=prefix, app=mounted) for prefix, mounted in mount_entries],
    ]
    rpc_routes, rpc_mount_prefixes = _build_rpc_routes(app, plugin_runner=plugin_runner)
    routes.extend(rpc_routes)

    if include_html_catchall:
        if app.router_mode == "history" and app.routes:

            async def send_html(request: Request) -> Response:
                requested_path = _extract_requested_path(request, base_url_segment, base_url_stripper)
                if serve_prerendered and requested_path in prerender_map:
                    html_file = prerender_map[requested_path]
                    if not html_file.is_file():
                        raise HTTPException(404)
                    return _file_response(html_file, media_type="text/html; charset=utf-8")

                accepts_html = _accepts_html(request)
                if ssr_enabled:
                    registered = r if (r := app.routes) else []
                    is_matched = truth(tuple(filter(lambda r: r[1](requested_path), registered)))
                    if is_matched or accepts_html:
                        cookie_header = request.headers.get("cookie", "")
                        initial_theme = _read_initial_theme(cookie_header)
                        forwarded_headers = _extract_ssr_forwarded_headers(request)
                        ctx = app.create_render_context(
                            requested_path,
                            initial_theme=initial_theme,
                            cookie_header=cookie_header,
                            request_headers=forwarded_headers or None,
                        )
                        assert isinstance(ctx, ServerRenderContext)
                        try:
                            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                            await scheduler.await_pending()
                            response = HTMLResponse(await html_generator(ctx))
                            for header in ctx.get_pending_set_cookie_headers():
                                response.headers.append("set-cookie", header)
                            return response
                        finally:
                            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                            await scheduler.await_pending()
                            ctx.dispose()
                    raise HTTPException(404)

                if serve_prerendered and accepts_html and html_404_file is not None:
                    return _file_response(html_404_file, media_type="text/html; charset=utf-8", status_code=404)
                raise HTTPException(404)

            routes.append(Route("/{path:path}", send_html))
        else:

            async def send_hash_html(request: Request) -> Response:
                if serve_prerendered and "" in prerender_map:
                    html_file = prerender_map[""]
                    if not html_file.is_file():
                        raise HTTPException(404)
                    return _file_response(html_file, media_type="text/html; charset=utf-8")
                if not ssr_enabled:
                    raise HTTPException(404)
                cookie_header = request.headers.get("cookie", "")
                forwarded_headers = _extract_ssr_forwarded_headers(request)
                if hash_cache and not forwarded_headers:
                    return HTMLResponse(hash_cache[0])
                initial_theme = _read_initial_theme(cookie_header)
                ctx = app.create_render_context(
                    "/",
                    initial_theme=initial_theme,
                    cookie_header=cookie_header,
                    request_headers=forwarded_headers or None,
                )
                try:
                    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                    await scheduler.await_pending()
                    return HTMLResponse(await html_generator(ctx))
                finally:
                    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                    await scheduler.await_pending()
                    ctx.dispose()

            routes.append(Route("/", send_hash_html))
            if base_url_segment:
                routes.append(Route(f"/{base_url_segment}/", send_hash_html))

    asgi = Starlette(routes=routes, lifespan=lifespan_callable)

    if configure_fetch:
        fetch_port = app._server_fetch_port
        if fetch_port is not None:
            blocked_paths = [route[0] for route in (app.routes or []) if route[3] is not None]
            fetch_port.configure(
                asgi,
                blocked_paths,
                base_url=app.config.base_url,
                mount_prefixes=[prefix for prefix, _ in mount_entries] + rpc_mount_prefixes,
            )

    return asgi


def _build_prebuilt_asset_routes(
    manifest: PrebuildManifest,
    public_dir: Path,
    base_url: str,
) -> tuple[list[BaseRoute], list[BaseRoute]]:
    asset_routes: list[BaseRoute] = []
    allowed_wheels = (
        {manifest.wheel_filename}
        | set(manifest.extra_wheel_filenames or ())
        | set(manifest.worker_dep_archives.values())
        | set(manifest.worker_fw_archives.values())
    )

    async def send_app_package_file(request: Request) -> Response:
        filename = str(request.path_params.get("filename", ""))
        if filename not in allowed_wheels:
            raise HTTPException(404)
        wheel_path = public_dir / "_webcompy-app-package" / filename
        media_type = mimetypes.guess_type(str(wheel_path))[0] or "application/octet-stream"
        return _file_response(
            wheel_path,
            media_type=media_type,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    base_url_stripped = "/" + base_url.strip("/") if base_url.strip("/") else ""
    asset_routes.append(Route("/_webcompy-app-package/{filename:path}", send_app_package_file))
    if base_url_stripped:
        asset_routes.append(
            Route(f"{base_url_stripped}/_webcompy-app-package/{{filename:path}}", send_app_package_file)
        )

    if manifest.wasm_serving == "local" and manifest.wasm_asset_files:
        allowed_wasm = set(manifest.wasm_asset_files.values())

        async def send_wasm_asset(request: Request) -> Response:
            filename = str(request.path_params.get("filename", ""))
            if filename not in allowed_wasm:
                raise HTTPException(404)
            asset_path = public_dir / "_webcompy-assets" / "packages" / filename
            return _file_response(
                asset_path,
                media_type="application/octet-stream",
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )

        asset_routes.append(Route("/_webcompy-assets/packages/{filename:path}", send_wasm_asset))
        if base_url_stripped:
            asset_routes.append(
                Route(f"{base_url_stripped}/_webcompy-assets/packages/{{filename:path}}", send_wasm_asset)
            )

    if manifest.runtime_serving == "local" and manifest.runtime_asset_files:
        allowed_runtime = set(manifest.runtime_asset_files)
        runtime_prefix = get_runtime_asset_prefix(manifest.pyodide_version)

        async def send_runtime_asset(request: Request) -> Response:
            filename = str(request.path_params.get("filename", ""))
            if filename not in allowed_runtime:
                raise HTTPException(404)
            asset_path = public_dir / runtime_prefix / filename
            media_type = mimetypes.guess_type(str(asset_path))[0] or "application/octet-stream"
            return _file_response(
                asset_path,
                media_type=media_type,
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )

        asset_routes.append(Route(f"/{runtime_prefix}/{{filename:path}}", send_runtime_asset))
        if base_url_stripped:
            asset_routes.append(Route(f"{base_url_stripped}/{runtime_prefix}/{{filename:path}}", send_runtime_asset))

    allowed_ui_css = frozenset(manifest.ui_css_files.values())

    async def send_framework_ui_css(request: Request) -> Response:
        filename = str(request.path_params.get("filename", ""))
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or filename.startswith(".")
            or filename not in allowed_ui_css
        ):
            raise HTTPException(404)
        css_path = public_dir / UI_STYLES_URL_PREFIX / filename
        return _file_response(
            css_path,
            media_type=UI_STYLES_MEDIA_TYPE,
            headers={"Cache-Control": UI_STYLES_CACHE_CONTROL},
        )

    asset_routes.append(Route(f"/{UI_STYLES_URL_PREFIX}/{{filename:path}}", send_framework_ui_css))
    if base_url_stripped:
        asset_routes.append(
            Route(f"{base_url_stripped}/{UI_STYLES_URL_PREFIX}/{{filename:path}}", send_framework_ui_css)
        )

    allowed_static_css = frozenset(manifest.static_css_files.values())

    async def send_static_css(request: Request) -> Response:
        rel = str(request.path_params.get("path", ""))
        full_rel = f"_webcompy-static/{rel}"
        if not rel or "\\" in rel or ".." in rel.split("/") or full_rel not in allowed_static_css:
            raise HTTPException(404)
        css_path = public_dir / full_rel
        return _file_response(
            css_path,
            media_type=UI_STYLES_MEDIA_TYPE,
            headers={"Cache-Control": UI_STYLES_CACHE_CONTROL},
        )

    asset_routes.append(Route("/_webcompy-static/{path:path}", send_static_css))
    if base_url_stripped:
        asset_routes.append(Route(f"{base_url_stripped}/_webcompy-static/{{path:path}}", send_static_css))

    if manifest.worker_scripts:
        allowed_workers = frozenset(manifest.worker_scripts.values())

        async def send_worker_script(request: Request) -> Response:
            filename = str(request.path_params.get("filename", ""))
            if filename not in allowed_workers:
                raise HTTPException(404)
            script_path = public_dir / "_webcompy-worker" / filename
            return _file_response(
                script_path,
                media_type="text/x-python; charset=utf-8",
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )

        asset_routes.append(Route("/_webcompy-worker/{filename:path}", send_worker_script))
        if base_url_stripped:
            asset_routes.append(Route(f"{base_url_stripped}/_webcompy-worker/{{filename:path}}", send_worker_script))

    allowed_js_runtime = frozenset(manifest.js_runtime_files.values())

    async def send_js_runtime(request: Request) -> Response:
        filename = str(request.path_params.get("filename", ""))
        if allowed_js_runtime:
            if filename not in allowed_js_runtime:
                raise HTTPException(404)
            runtime_path = public_dir / RUNTIME_URL_PREFIX / filename
            return _file_response(
                runtime_path,
                media_type=RUNTIME_MEDIA_TYPE,
                headers={"Cache-Control": RUNTIME_CACHE_CONTROL},
            )
        try:
            content = read_runtime_file(filename)
        except KeyError:
            raise HTTPException(404) from None
        return Response(
            content,
            media_type=RUNTIME_MEDIA_TYPE,
            headers={"Cache-Control": RUNTIME_CACHE_CONTROL},
        )

    asset_routes.append(Route(f"/{RUNTIME_URL_PREFIX}/{{filename:path}}", send_js_runtime))
    if base_url_stripped:
        asset_routes.append(Route(f"{base_url_stripped}/{RUNTIME_URL_PREFIX}/{{filename:path}}", send_js_runtime))

    resource_root = public_dir / "_webcompy-resource"
    allow_list = frozenset(manifest.resource_allow_list)
    if allow_list or resource_root.is_dir():
        resolved_resource_root = resource_root.resolve()

        async def send_resource(request: Request) -> Response:
            rel = str(request.path_params.get("path", ""))
            if rel not in allow_list:
                raise HTTPException(404)
            try:
                target = (resource_root / rel).resolve()
                target.relative_to(resolved_resource_root)
            except (ValueError, OSError):
                raise HTTPException(403) from None
            if not target.is_file():
                raise HTTPException(404)
            media_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            cache_control = (
                "public, max-age=31536000, immutable"
                if request.query_params.get("v", "").strip()
                else "public, max-age=3600"
            )
            return _file_response(target, media_type=media_type, headers={"Cache-Control": cache_control})

        asset_routes.append(Route(base_url_stripped + "/_webcompy-resource/{path:path}", send_resource))
        if base_url_stripped:
            asset_routes.append(Route("/_webcompy-resource/{path:path}", send_resource))

    if manifest.pwa_enabled:

        async def send_manifest(_request: Request) -> Response:
            return _file_response(public_dir / MANIFEST_FILENAME, media_type=MANIFEST_MEDIA_TYPE)

        async def send_service_worker(_request: Request) -> Response:
            return _file_response(
                public_dir / SW_FILENAME,
                media_type=SW_MEDIA_TYPE,
                headers={"Cache-Control": "no-cache"},
            )

        asset_routes.append(Route(f"/{MANIFEST_FILENAME}", send_manifest))
        asset_routes.append(Route(f"/{SW_FILENAME}", send_service_worker))
        if base_url_stripped:
            asset_routes.append(Route(f"{base_url_stripped}/{MANIFEST_FILENAME}", send_manifest))
            asset_routes.append(Route(f"{base_url_stripped}/{SW_FILENAME}", send_service_worker))

    static_map: dict[str, tuple[Path, str, str | None]] = {}
    for rel_path in manifest.static_files:
        file_path = public_dir / rel_path
        media_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        static_map["/" + rel_path] = (file_path, media_type, "public, max-age=0, must-revalidate")
        if base_url_stripped:
            static_map[f"{base_url_stripped}/{rel_path}"] = (
                file_path,
                media_type,
                "public, max-age=0, must-revalidate",
            )

    for sr_meta in manifest.static_routes:
        file_path = public_dir / sr_meta.path
        static_map["/" + sr_meta.path] = (file_path, sr_meta.media_type, sr_meta.cache_control)
        if base_url_stripped:
            static_map[f"{base_url_stripped}/{sr_meta.path}"] = (file_path, sr_meta.media_type, sr_meta.cache_control)

    static_map_routes: list[BaseRoute] = [_StaticMapRoute(static_map)] if static_map else []
    return asset_routes, static_map_routes


def _resolve_prebuilt_manifest(prebuilt: str | Path | PrebuildManifest | None) -> PrebuildManifest:
    if isinstance(prebuilt, PrebuildManifest):
        return prebuilt
    if prebuilt is not None:
        return load_prebuild_manifest(prebuilt)
    env_dir = os.environ.get(WEBCOMPY_PREBUILT_DIR_ENV, "").strip()
    if not env_dir:
        raise WebComPyException(
            f"Prebuilt directory not provided and environment variable {WEBCOMPY_PREBUILT_DIR_ENV!r} is not set."
        )
    return load_prebuild_manifest(env_dir)


def _resolve_runtime_resource_port(
    manifest: PrebuildManifest,
    resource_port: ResourcePort | None,
    resources_dir: str | Path | None,
) -> ResourcePort:
    if resource_port is not None:
        return resource_port
    allow_list = frozenset(manifest.resource_allow_list)
    if resources_dir is not None:
        return ServerResourcePort(app_package_path=Path(resources_dir), allow_list=allow_list, cache=True)
    if manifest.embedded_resources is not None:
        return InMemoryServerResourcePort(resources=manifest.embedded_resources, allow_list=allow_list)
    if manifest.prebuilt_dir is not None:
        return ServerResourcePort(
            app_package_path=manifest.prebuilt_dir / "public" / "_webcompy-resource",
            allow_list=allow_list,
            cache=True,
        )
    return InMemoryServerResourcePort(resources={}, allow_list=allow_list)


def _build_prebuilt_serving_components(
    app: WebComPyApp,
    manifest: PrebuildManifest,
    *,
    mounts: Mapping[str, ASGIApp] | Callable[[], Mapping[str, ASGIApp] | None] | None = None,
    static_routes: Sequence[StaticRoute] | Callable[[], Sequence[StaticRoute] | None] | None = None,
    root_app: ASGIApp | None = None,
    serve_assets: bool = True,
    resource_port: ResourcePort | None = None,
    resources_dir: str | Path | None = None,
    server_plugins: Sequence[ServerPlugin] = (),
) -> tuple[Starlette, partial[Any], list[str], tuple[str, ...], bool]:
    from webcompy_server import configure_server_context

    validate_prebuild_manifest(manifest, app, serve_assets=serve_assets)

    resolved_port = _resolve_runtime_resource_port(manifest, resource_port, resources_dir)
    configure_server_context(app, resource_port=resolved_port, root_app=root_app)
    app._server_static_asset_manifest = dict(manifest.static_css_files)

    base_url = app.config.base_url
    base_url_prefix = "/" + base_url.strip("/") if base_url.strip("/") else ""
    mount_entries = _resolve_mounts(app, mounts)

    extra_static_entries = _resolve_static_routes(
        app,
        static_routes,
        manifest.static_files,
        pwa_enabled=manifest.pwa_enabled,
        mount_prefixes=tuple(prefix for prefix, _ in mount_entries),
    )
    virtual_static_routes = _build_dynamic_static_routes(
        extra_static_entries,
        base_url_prefix=base_url_prefix,
        dev_mode=False,
    )

    asset_routes: list[BaseRoute] = []
    static_map_routes: list[BaseRoute] = []
    prerendered_html_files: dict[str, Path] = {}
    html_404_file: Path | None = None

    if serve_assets:
        if manifest.prebuilt_dir is None:
            raise WebComPyException("Cannot serve prebuilt assets without a prebuilt_dir on PrebuildManifest.")
        public_dir = manifest.prebuilt_dir / "public"
        asset_routes, static_map_routes = _build_prebuilt_asset_routes(manifest, public_dir, base_url)
        for route_key, rel_html in manifest.prerendered_routes.items():
            prerendered_html_files[route_key] = public_dir / rel_html
        if manifest.has_404_html:
            html_404_file = public_dir / "404.html"

    extra_wheel_filenames = list(manifest.extra_wheel_filenames) if manifest.extra_wheel_filenames is not None else None
    wasm_asset_keys = set(manifest.wasm_asset_files) if manifest.wasm_serving == "local" else set()
    wasm_local_urls = (
        {pkg: f"{base_url}_webcompy-assets/packages/{wheel}" for pkg, wheel in manifest.wasm_asset_files.items()}
        if manifest.wasm_serving == "local" and manifest.wasm_asset_files
        else None
    )
    main_lockfile_url = (
        manifest.lockfile_url
        if manifest.wasm_serving != "local" or any(pkg in wasm_asset_keys for pkg in manifest.pyodide_package_names)
        else None
    )
    worker_lockfile_url = (
        manifest.lockfile_url
        if manifest.wasm_serving == "local"
        and manifest.runtime_serving != "local"
        and any(pkg in wasm_asset_keys for pkgs in manifest.worker_packages.values() for pkg in pkgs)
        else None
    )
    html_generator = partial(
        generate_html,
        app_package_name=manifest.app_package_name,
        dev_mode=False,
        prerender=True,
        wheel_filename=manifest.wheel_filename,
        pyodide_package_names=list(manifest.pyodide_package_names) if manifest.pyodide_package_names else None,
        wasm_local_urls=wasm_local_urls,
        lockfile_url=main_lockfile_url,
        runtime_serving=manifest.runtime_serving,
        extra_wheel_filenames=extra_wheel_filenames,
        app_package_path=None,
        pwa_enabled=manifest.pwa_enabled,
        ui_css_manifest=dict(manifest.ui_css_files) if manifest.ui_css_files else None,
        static_css_manifest=dict(manifest.static_css_files) if manifest.static_css_files else None,
        resource_version=manifest.resource_version,
        preloaded_loading_template=manifest.loading_template_html,
        runtime_asset_files=manifest.runtime_asset_files if manifest.runtime_serving == "local" else None,
        worker_scripts=manifest.worker_scripts if manifest.worker_scripts else None,
        worker_packages=manifest.worker_packages if manifest.worker_packages else None,
        worker_dep_archives=manifest.worker_dep_archives if manifest.worker_dep_archives else None,
        worker_fw_archives=manifest.worker_fw_archives if manifest.worker_fw_archives else None,
        worker_lockfile_url=worker_lockfile_url,
    )

    hash_cache: list[str] = []
    asgi = _assemble_ssr_asgi(
        app,
        html_generator=html_generator,
        hash_cache=hash_cache,
        asset_routes=asset_routes,
        static_map_routes=static_map_routes,
        virtual_static_routes=virtual_static_routes,
        mount_entries=mount_entries,
        prerendered_html_files=prerendered_html_files,
        html_404_file=html_404_file,
        ssr_enabled=manifest.ssr_enabled,
        serve_prerendered=serve_assets,
        include_html_catchall=serve_assets or manifest.ssr_enabled,
        configure_fetch=root_app is None,
        server_plugins=server_plugins,
    )
    static_route_paths = tuple(
        dict.fromkeys([*(sr.path for sr in manifest.static_routes), *(rel for rel, _ in extra_static_entries)])
    )
    needs_hash_prerender = manifest.ssr_enabled and not (serve_assets and "" in manifest.prerendered_routes)
    return asgi, html_generator, hash_cache, static_route_paths, needs_hash_prerender


def create_prebuilt_asgi_app(
    app: WebComPyApp,
    prebuilt: str | Path | PrebuildManifest | None = None,
    *,
    mounts: Mapping[str, ASGIApp] | Callable[[], Mapping[str, ASGIApp] | None] | None = None,
    static_routes: Sequence[StaticRoute] | Callable[[], Sequence[StaticRoute] | None] | None = None,
    root_app: ASGIApp | None = None,
    serve_assets: bool = True,
    resource_port: ResourcePort | None = None,
    resources_dir: str | Path | None = None,
    server_plugins: Sequence[ServerPlugin] = (),
) -> ASGIApp:
    """Create a production ASGI application from prebuilt artifacts.

    Loads and validates build metadata in O(1) without rewriting lockfiles,
    rebuilding wheels, hashing assets, or pulling CLI/dev dependencies.
    Fails fast with ``WebComPyException`` if ``prebuilt`` is omitted without
    ``WEBCOMPY_PREBUILT_DIR`` set, if manifest validation fails, or if mount,
    static-route, or asset checks detect an invalid configuration.

    Args:
        app: Target ``WebComPyApp`` instance to serve.
        prebuilt: Path to the prebuild directory, an in-memory
            ``PrebuildManifest`` instance, or ``None`` to read from
            ``WEBCOMPY_PREBUILT_DIR``.
        mounts: Optional mapping (or zero-argument callable returning a
            mapping) of path prefixes to sub-mounted ASGI applications.
        static_routes: Optional sequence (or callable returning a sequence)
            of dynamic ``StaticRoute`` overrides registered at runtime.
        root_app: Optional host ASGI application for single-call embedded
            self-site fetch wiring.
        serve_assets: Whether this ASGI app serves files from
            ``<prebuilt_dir>/public``. Set ``False`` when static assets and
            pre-rendered HTML are offloaded to a CDN or edge asset layer.
        resource_port: Optional custom ``ResourcePort`` used during SSR.
        resources_dir: Optional directory overriding where disk-backed
            resources are read from during SSR.
        server_plugins: Optional sequence of server-only :class:`ServerPlugin`
            instances wired into the ASGI lifespan and RPC endpoints.

    Returns:
        Configured Starlette ``ASGIApp`` ready for Uvicorn, Mangum,
        Cloudflare Workers ASGI, or mounting into a host application.

    """
    manifest = _resolve_prebuilt_manifest(prebuilt)
    asgi, _, _, _, _ = _build_prebuilt_serving_components(
        app,
        manifest,
        mounts=mounts,
        static_routes=static_routes,
        root_app=root_app,
        serve_assets=serve_assets,
        resource_port=resource_port,
        resources_dir=resources_dir,
        server_plugins=server_plugins,
    )
    return asgi
