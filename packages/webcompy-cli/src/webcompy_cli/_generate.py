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
from webcompy_cli._output import copy_static_files, materialize_build_assets, write_pwa_outputs
from webcompy_cli._server import _apply_cli_overrides, create_asgi_app
from webcompy_cli._static_files import get_static_files
from webcompy_cli._utils import discover_config
from webcompy_cli.config._build_config import WebComPyBuildConfig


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

    _apply_cli_overrides(build_config, args)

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

    from webcompy_cli._secret_guard import adapt_allow_patterns_for_subdir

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
    if not build_config.single_file:
        copy_static_files(
            static_files_dir,
            dist_dir,
            relative_paths=static_relative_paths,
            verbose=True,
            allow_secret_like_files=static_allow,
        )

    serving = create_asgi_app(
        app,
        build_config,
        mode="prod",
        single_file=build_config.single_file,
    )
    artifacts = serving.artifacts
    assert artifacts is not None

    if build_config.single_file:
        has_static_files = bool(static_relative_paths)
        has_relative_resources = bool(artifacts.resource_allow_list) or any(
            isinstance(entry, str) and entry.strip() and not entry.startswith(("http://", "https://"))
            for entry in (build_config.resources or ())
        )
        if has_static_files or has_relative_resources:
            print(
                f"Warning: single_file=True does not inline files under '{build_config.static_files_dir}/' "
                "or relative-URL entries in 'resources'; those assets will not resolve when opening "
                "dist/index.html standalone (e.g. over file://).",
                file=sys.stderr,
                flush=True,
            )
        if getattr(serving, "static_route_paths", ()):
            print(
                "Warning: single_file=True skips virtual static_routes; only dist/index.html is emitted.",
                file=sys.stderr,
                flush=True,
            )

    app._ssg_full_text_resources = _collect_full_text_resources(app, build_config, artifacts)

    if not build_config.single_file:
        materialize_build_assets(artifacts, build_config.app_package_path, dist_dir, verbose=True)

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
            if not build_config.single_file and app.router_mode == "history" and app.routes:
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

            if not build_config.single_file:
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
        if artifacts.cdn_temp_dir_obj is not None:
            artifacts.cdn_temp_dir_obj.cleanup()

    if build_config.pwa.enabled and not build_config.single_file:
        write_pwa_outputs(build_config, app, artifacts, dist_dir, precache_dir=dist_dir, verbose=True)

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
