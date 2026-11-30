"""Atomic build-once prebuild pipeline for SSR, hybrid, and SSG deployments."""

from __future__ import annotations

import asyncio
import contextlib
import importlib.metadata
import json
import os
import secrets
import shutil
from collections.abc import Coroutine
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast

import httpx

from webcompy.di._keys import ERROR_POLICY_KEY
from webcompy.router import LazyComponentGenerator
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._generate import _collect_full_text_resources
from webcompy_cli._output import copy_static_files, materialize_build_assets, write_pwa_outputs
from webcompy_cli._server import create_asgi_app
from webcompy_server._html import (
    PYSCRIPT_VERSION,
    _resolve_loading_config,
    _resolve_loading_template,
    _validate_loading_template,
)
from webcompy_server._prebuild import (
    PREBUILD_MANIFEST_FILENAME,
    PREBUILD_SCHEMA_VERSION,
    PrebuildManifest,
    PrebuildStaticRouteMeta,
)

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp
    from webcompy_cli.config._build_config import WebComPyBuildConfig


@dataclass(frozen=True)
class _PrerenderPlan:
    history_mode: bool
    target_route_indices: tuple[int, ...]
    concrete_paths: tuple[str, ...]
    has_404_html: bool
    ssr_enabled: bool


def _resolve_output_dir(app_package_path: Path, prebuild_dir: str, output_dir: str | Path | None) -> Path:
    raw = Path(prebuild_dir) if output_dir is None else Path(output_dir)
    resolved = raw.resolve() if raw.is_absolute() else (app_package_path / raw).resolve()
    cwd = Path.cwd().resolve()
    pkg = app_package_path.resolve()

    if resolved == resolved.parent:
        raise WebComPyCliException(f"Refusing dangerous prebuild output path at filesystem root: {resolved}")
    if resolved == cwd or resolved in cwd.parents:
        raise WebComPyCliException(
            f"Refusing dangerous prebuild output path {resolved}: matches or is an ancestor of CWD ({cwd})."
        )
    if resolved == pkg or resolved in pkg.parents:
        raise WebComPyCliException(
            f"Refusing dangerous prebuild output path {resolved}: matches or is an ancestor of app_package_path ({pkg})."
        )
    return resolved


def _is_path_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _validate_emit_python_path(emit_python_path: str | Path, app_package_path: Path) -> Path:
    raw = Path(emit_python_path)
    resolved = raw.resolve() if raw.is_absolute() else (Path.cwd() / raw).resolve()
    if _is_path_within(resolved, app_package_path):
        raise WebComPyCliException(
            f"Refusing --emit-python target {resolved} inside app_package_path ({app_package_path.resolve()}): "
            "server manifests must remain outside browser wheels."
        )
    return resolved


def _plan_prerender(
    app: WebComPyApp,
    prerender_mode: Literal["none", "static", "all"],
) -> _PrerenderPlan:
    router = app.router
    if app.router_mode == "history" and app.routes:
        target_indices: list[int] = []
        concrete_paths: list[str] = []
        seen_paths: set[str] = set()
        any_omitted = False

        for i, (pattern, _, _, _, _) in enumerate(app.routes):
            effective = router.get_route_prerender(i) if router is not None else None
            variants = router.__route_variants__[i] if router is not None else None
            is_enumerable = ("{" not in pattern) or (variants is not None)
            display_path = "/" + pattern.lstrip("/")

            if prerender_mode == "none":
                if effective is True:
                    if not is_enumerable:
                        raise WebComPyCliException(
                            f"Cannot prerender route '{display_path}': dynamic route requires 'path_params' when prerender=True."
                        )
                else:
                    any_omitted = True
                    continue
            elif prerender_mode == "static":
                if effective is False:
                    any_omitted = True
                    continue
                if not is_enumerable:
                    if effective is True:
                        raise WebComPyCliException(
                            f"Cannot prerender route '{display_path}': dynamic route requires 'path_params' when prerender=True."
                        )
                    any_omitted = True
                    continue
            else:
                if effective is False:
                    raise WebComPyCliException(
                        f"Route '{display_path}' sets prerender=False, which conflicts with prerender='all'. "
                        "Remove prerender=False or use prerender='static'/'none'."
                    )
                if not is_enumerable:
                    raise WebComPyCliException(
                        f"Cannot prerender route '{display_path}' with prerender='all': dynamic route lacks 'path_params'. "
                        "Add 'path_params' or use prerender='static'/'none'."
                    )

            target_indices.append(i)
            expanded = [pattern] if variants is None else [pattern.format(**params) for params in variants]
            for cpath in expanded:
                norm = cpath.strip("/")
                if norm not in seen_paths:
                    seen_paths.add(norm)
                    concrete_paths.append(norm)

        has_404_html = prerender_mode in ("static", "all")
        if prerender_mode == "none":
            ssr_enabled = True
        elif prerender_mode == "static":
            ssr_enabled = any_omitted
        else:
            ssr_enabled = False
        return _PrerenderPlan(
            history_mode=True,
            target_route_indices=tuple(target_indices),
            concrete_paths=tuple(concrete_paths),
            has_404_html=has_404_html,
            ssr_enabled=ssr_enabled,
        )

    if prerender_mode in ("static", "all") and router is not None and app.routes:
        for i, (pattern, _, _, _, _) in enumerate(app.routes):
            if router.get_route_prerender(i) is False:
                display_path = "/" + pattern.lstrip("/")
                raise WebComPyCliException(
                    f"Route '{display_path}' sets prerender=False, which cannot remain dynamic in hash mode when prerender='{prerender_mode}'."
                )

    if prerender_mode == "none":
        return _PrerenderPlan(
            history_mode=False,
            target_route_indices=(),
            concrete_paths=(),
            has_404_html=False,
            ssr_enabled=True,
        )
    return _PrerenderPlan(
        history_mode=False,
        target_route_indices=(),
        concrete_paths=("",),
        has_404_html=False,
        ssr_enabled=False,
    )


def _preload_target_routes(app: WebComPyApp, plan: _PrerenderPlan) -> None:
    if not plan.history_mode or not app.routes or not plan.target_route_indices:
        return
    router = app.router
    if (
        router is not None
        and len(plan.target_route_indices) == len(app.routes)
        and getattr(router, "preload_lazy_routes", None) is not None
    ):
        router.preload_lazy_routes(force=True)
        return
    for idx in plan.target_route_indices:
        if router is not None:
            for node in router.__chains__[idx].chain:
                component = node.page["component"]
                if isinstance(component, LazyComponentGenerator):
                    component._preload()
        else:
            component = app.routes[idx][4]["component"]
            if isinstance(component, LazyComponentGenerator):
                component._preload()


def _run_coro_sync[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


async def _render_http_outputs(
    app: WebComPyApp,
    serving_asgi: Any,
    public_dir: Path,
    plan: _PrerenderPlan,
    static_route_paths: tuple[str, ...],
) -> tuple[dict[str, str], tuple[PrebuildStaticRouteMeta, ...]]:
    base_url_path = app.config.base_url.strip("/")
    url_prefix = f"/{base_url_path}" if base_url_path else ""
    prerendered_routes: dict[str, str] = {}
    static_route_metas: list[PrebuildStaticRouteMeta] = []

    if not plan.concrete_paths and not plan.has_404_html and not static_route_paths:
        return prerendered_routes, ()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=serving_asgi),
        base_url="http://testserver",
    ) as client:
        if plan.history_mode:
            for norm in plan.concrete_paths:
                req_url = f"{url_prefix}/{norm}" if norm else f"{url_prefix}/"
                response = await client.get(req_url, headers={"Accept": "text/html"})
                if response.status_code != 200:
                    raise WebComPyCliException(f"Failed to prerender route '/{norm}': HTTP {response.status_code}")
                rel_html = f"{norm}/index.html" if norm else "index.html"
                html_path = public_dir / rel_html
                html_path.parent.mkdir(parents=True, exist_ok=True)
                html_path.write_text(response.text, encoding="utf-8")
                prerendered_routes[norm] = rel_html

            if plan.has_404_html:
                response_404 = await client.get(f"{url_prefix}/_webcompy_404", headers={"Accept": "text/html"})
                html_404_path = public_dir / "404.html"
                html_404_path.write_text(response_404.text, encoding="utf-8")
        elif plan.concrete_paths:
            response = await client.get(f"{url_prefix}/", headers={"Accept": "text/html"})
            if response.status_code != 200:
                raise WebComPyCliException(f"Failed to prerender hash root '/': HTTP {response.status_code}")
            html_path = public_dir / "index.html"
            html_path.write_text(response.text, encoding="utf-8")
            prerendered_routes[""] = "index.html"

        for rel_path in static_route_paths:
            resp = await client.get(f"{url_prefix}/{rel_path}")
            if resp.status_code != 200:
                raise WebComPyCliException(
                    f"Failed to materialize virtual static route '/{rel_path}': HTTP {resp.status_code}"
                )
            dst = public_dir / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(resp.content)
            static_route_metas.append(
                PrebuildStaticRouteMeta(
                    path=rel_path,
                    media_type=resp.headers.get("content-type", "application/octet-stream"),
                    cache_control=resp.headers.get("cache-control", "public, max-age=0, must-revalidate"),
                )
            )

    return prerendered_routes, tuple(static_route_metas)


def _atomic_swap_directory(staging_dir: Path, target_dir: Path) -> None:
    backup_dir: Path | None = None
    try:
        if target_dir.exists() or target_dir.is_symlink():
            backup_dir = target_dir.parent / f".{target_dir.name}.backup-{os.getpid()}-{secrets.token_hex(4)}"
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            os.replace(target_dir, backup_dir)
        os.replace(staging_dir, target_dir)
    except BaseException:
        if backup_dir is not None and backup_dir.exists() and not target_dir.exists():
            with contextlib.suppress(OSError):
                os.replace(backup_dir, target_dir)
        raise
    else:
        if backup_dir is not None and backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)


def prebuild_app(
    app: WebComPyApp,
    build_config: WebComPyBuildConfig,
    *,
    output_dir: str | Path | None = None,
    emit_python_path: str | Path | None = None,
    embed_resources: bool = True,
) -> Path:
    """Resolve build artifacts once and materialize an atomic prebuild directory.

    Writes a self-contained directory containing ``.gitignore``, ``public/``
    (wheels, local WASM/runtime assets, allow-listed resources, hash-rewritten
    framework CSS, static files, materialized virtual static routes,
    pre-rendered HTML pages, and optional PWA assets), and ``prebuild.json``
    written last inside a staging directory before swapping atomically into
    place.

    Args:
        app: Target ``WebComPyApp`` instance to prebuild.
        build_config: Build configuration describing packaging, resources,
            ``prebuild_dir``, and ``prerender`` depth.
        output_dir: Optional output directory override. Relative paths resolve
            against ``build_config.app_package_path``.
        emit_python_path: Optional output path for a standalone Python manifest
            module. Must resolve outside ``build_config.app_package_path``.
        embed_resources: Whether allow-listed resources are embedded in-memory
            when emitting a standalone Python manifest module.

    Returns:
        Resolved path to the materialized prebuild directory.

    """
    target_dir = _resolve_output_dir(build_config.app_package_path, build_config.prebuild_dir, output_dir)
    if emit_python_path is not None:
        _validate_emit_python_path(emit_python_path, build_config.app_package_path)

    plan = _plan_prerender(app, build_config.prerender)

    loading_cfg = _resolve_loading_config(app.config.loading)
    resolved_loading_template = _resolve_loading_template(loading_cfg["template"], build_config.app_package_path)
    if resolved_loading_template is not None:
        _validate_loading_template(resolved_loading_template)

    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = target_dir.parent / f".{target_dir.name}.staging-{os.getpid()}-{secrets.token_hex(4)}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    saved_ops = list(app._deferred_ops)
    prev_dev = build_config.server.dev
    artifacts = None
    succeeded = False

    try:
        (staging_dir / ".gitignore").write_text("*\n", encoding="utf-8")
        public_dir = staging_dir / "public"
        public_dir.mkdir(exist_ok=True)

        app.provide(ERROR_POLICY_KEY, "ssg")
        serving = create_asgi_app(app, build_config, mode="prod")
        artifacts = serving.artifacts
        assert artifacts is not None

        static_files_dir = (build_config.app_package_path / build_config.static_files_dir).absolute()
        static_files = copy_static_files(static_files_dir, public_dir)
        materialize_build_assets(artifacts, build_config.app_package_path, public_dir)

        _preload_target_routes(app, plan)
        app._ssg_full_text_resources = _collect_full_text_resources(app, build_config, artifacts)
        try:
            prerendered_routes, static_route_metas = _run_coro_sync(
                _render_http_outputs(app, serving.asgi, public_dir, plan, serving.static_route_paths)
            )
        finally:
            app._ssg_full_text_resources = None

        if build_config.pwa.enabled:
            has_html_or_virtual = bool(prerendered_routes or static_route_metas or plan.has_404_html)
            write_pwa_outputs(
                build_config,
                app,
                artifacts,
                public_dir,
                precache_dir=public_dir if has_html_or_virtual else None,
            )

        wasm_asset_files = {pkg: url.rsplit("/", 1)[-1] for pkg, url in (artifacts.wasm_local_urls or {}).items()}
        runtime_asset_files = tuple(sorted((artifacts.runtime_asset_files or {}).keys()))
        resource_allow_list = tuple(sorted(artifacts.resource_allow_list or ()))

        manifest = PrebuildManifest(
            schema_version=PREBUILD_SCHEMA_VERSION,
            webcompy_version=importlib.metadata.version("webcompy"),
            pyscript_version=PYSCRIPT_VERSION,
            app_package_name=build_config.app_package_path.name,
            app_version=artifacts.app_version,
            base_url=app.config.base_url,
            wheel_mode=build_config.wheel_mode,
            wheel_filename=artifacts.wheel_filename,
            fw_wheel_filename=artifacts.fw_wheel_filename,
            extra_wheel_filenames=(
                tuple(artifacts.extra_wheel_filenames) if artifacts.extra_wheel_filenames is not None else None
            ),
            pyodide_package_names=tuple(artifacts.pyodide_package_names),
            wasm_serving=build_config.wasm_serving or "cdn",
            wasm_asset_files=wasm_asset_files,
            runtime_serving=cast("Literal['cdn', 'local']", artifacts.runtime_serving),
            runtime_asset_files=runtime_asset_files,
            lockfile_url=artifacts.lockfile_url,
            resource_allow_list=resource_allow_list,
            resource_version=artifacts.resource_version,
            static_files=static_files,
            static_routes=static_route_metas,
            asset_hashes=dict(artifacts.asset_hashes) if artifacts.asset_hashes else {},
            pwa_enabled=build_config.pwa.enabled,
            loading_template_html=resolved_loading_template,
            prerender_mode=build_config.prerender,
            prerendered_routes=prerendered_routes,
            has_404_html=plan.has_404_html,
            ssr_enabled=plan.ssr_enabled,
        )
        (staging_dir / PREBUILD_MANIFEST_FILENAME).write_text(
            json.dumps(manifest.to_dict(), indent=2) + "\n",
            encoding="utf-8",
        )
        _atomic_swap_directory(staging_dir, target_dir)
        succeeded = True
    finally:
        if not succeeded:
            shutil.rmtree(staging_dir, ignore_errors=True)
        app._deferred_ops = saved_ops
        app._ssg_full_text_resources = None
        build_config.server.dev = prev_dev
        if artifacts is not None and artifacts.cdn_temp_dir_obj is not None:
            artifacts.cdn_temp_dir_obj.cleanup()

    return target_dir
