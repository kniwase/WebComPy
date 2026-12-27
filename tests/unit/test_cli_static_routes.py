from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.exception import WebComPyException
from webcompy_cli._build import BuildArtifacts
from webcompy_cli.config import ManifestConfig, PWAConfig, StaticRoute, WebComPyBuildConfig


def _make_build_config(tmp_path: Path, *, static_routes=None, pwa=None) -> WebComPyBuildConfig:
    pkg = tmp_path / "app"
    pkg.mkdir(exist_ok=True)
    mod_path = pkg / "_app_mod.py"
    mod_path.write_text("app = None\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_ephemeral_static_route_app", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    config = WebComPyBuildConfig(app_module=mod, static_routes=static_routes)
    if pwa is not None:
        config.pwa = pwa
    return config


def _make_artifacts(*, dev_mode: bool = False) -> BuildArtifacts:
    return BuildArtifacts(
        app_version="test-version",
        wheel_filename="test.whl",
        app_package_files={"test.whl": (b"x", "application/zip")},
        resource_allow_list=None,
        dev_mode=dev_mode,
    )


def _make_app(router=None, base_url: str = "/"):
    from webcompy.app._app import WebComPyApp
    from webcompy.app._config import WebComPyAppConfig

    return WebComPyApp(
        root_component=cast("Any", lambda _: None),
        router=router,
        config=WebComPyAppConfig(base_url=base_url),
    )


def _make_router(paths: list[str], mode: str = "history"):
    from webcompy.elements import raw as html
    from webcompy.router._router import Router

    def setup(ctx):
        return html.DIV({}, "page")

    setup.__name__ = "Page"
    pages = [{"path": path, "component": setup} for path in paths]
    return Router(*cast("Any", pages), mode=cast("Any", mode), preload=False)


def _create_serving(app, build_config, *, mode: str = "prod", static_files: tuple[str, ...] = ()):
    from webcompy_cli._server import create_asgi_app
    from webcompy_server import configure_server_context

    with (
        patch(
            "webcompy_cli._server.resolve_build_artifacts",
            return_value=_make_artifacts(dev_mode=mode == "dev"),
        ),
        patch("webcompy_cli._server.get_static_files", return_value=static_files),
    ):
        configure_server_context(app)
        return create_asgi_app(app, build_config, mode=cast("Any", mode))


class TestStaticRoutesAsgi:
    @pytest.mark.asyncio
    async def test_exact_routes_return_200_without_redirect_and_utf8_headers(self, tmp_path: Path) -> None:
        async def async_md() -> str:
            return "# Component Guide\n"

        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [
                StaticRoute("/llms.txt", lambda: "# WebComPy\n"),
                StaticRoute("/documents/basic/components.md", async_md, media_type="text/markdown"),
                StaticRoute("/raw.bin", lambda: b"\x00\x01", cache_control="public, max-age=60"),
            ],
        )
        serving = _create_serving(_make_app(), build_config, mode="prod")

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving.asgi),
            base_url="http://test",
            follow_redirects=False,
        ) as client:
            r_llms = await client.get("/llms.txt")
            assert r_llms.status_code == 200
            assert r_llms.headers["content-type"] == "text/plain; charset=utf-8"
            assert r_llms.headers["cache-control"] == "public, max-age=0, must-revalidate"
            assert r_llms.text == "# WebComPy\n"

            r_md = await client.get("/documents/basic/components.md")
            assert r_md.status_code == 200
            assert r_md.headers["content-type"] == "text/markdown; charset=utf-8"
            assert r_md.text == "# Component Guide\n"

            r_bin = await client.get("/raw.bin")
            assert r_bin.status_code == 200
            assert r_bin.headers["content-type"] == "application/octet-stream"
            assert r_bin.headers["cache-control"] == "public, max-age=60"
            assert r_bin.content == b"\x00\x01"

    @pytest.mark.asyncio
    async def test_dev_mode_evaluates_handler_per_request(self, tmp_path: Path) -> None:
        source_file = tmp_path / "dynamic.txt"
        source_file.write_text("v1", encoding="utf-8")

        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/dynamic.txt", lambda: source_file.read_text(encoding="utf-8"))],
        )
        serving = _create_serving(_make_app(), build_config, mode="dev")

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving.asgi),
            base_url="http://test",
        ) as client:
            first = await client.get("/dynamic.txt")
            assert first.status_code == 200
            assert first.text == "v1"
            assert first.headers["cache-control"] == "no-cache, must-revalidate"

            source_file.write_text("v2", encoding="utf-8")
            second = await client.get("/dynamic.txt")
            assert second.status_code == 200
            assert second.text == "v2"

    @pytest.mark.asyncio
    async def test_non_root_base_url_mounts_both_unprefixed_and_prefixed(self, tmp_path: Path) -> None:
        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/llms.txt", lambda: "# Prefixed\n")],
        )
        serving = _create_serving(_make_app(base_url="/sub/"), build_config, mode="prod")

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving.asgi),
            base_url="http://test",
            follow_redirects=False,
        ) as client:
            r_unprefixed = await client.get("/llms.txt")
            r_prefixed = await client.get("/sub/llms.txt")
            assert r_unprefixed.status_code == 200
            assert r_prefixed.status_code == 200
            assert r_prefixed.text == "# Prefixed\n"

    @pytest.mark.asyncio
    async def test_prod_mode_caches_response_bytes_and_runs_sync_handler_in_thread(self, tmp_path: Path) -> None:
        import threading

        caller_thread = threading.get_ident()
        seen_threads: list[int] = []
        calls = 0

        def build_body() -> str:
            nonlocal calls
            calls += 1
            seen_threads.append(threading.get_ident())
            return f"count={calls}"

        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/cached.txt", build_body)],
        )
        serving = _create_serving(_make_app(), build_config, mode="prod")

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving.asgi),
            base_url="http://test",
        ) as client:
            r1 = await client.get("/cached.txt")
            r2 = await client.get("/cached.txt")
            assert r1.status_code == 200 and r1.text == "count=1"
            assert r2.status_code == 200 and r2.text == "count=1"
            assert calls == 1
            assert seen_threads == [seen_threads[0]]
            assert seen_threads[0] != caller_thread


class TestStaticRoutesValidation:
    @pytest.mark.parametrize(
        "bad_path",
        [
            "",
            "/",
            "/llms.txt/",
            "/../secret.txt",
            "/a/../b.txt",
            "/_webcompy/custom.txt",
            "a\\b.txt",
            "/index.html",
            "/404.html",
            "/docs/{slug}.md",
        ],
    )
    def test_invalid_or_reserved_paths_fail_fast(self, tmp_path: Path, bad_path: str) -> None:
        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute(bad_path, lambda: "x")],
        )
        with pytest.raises(WebComPyException):
            _create_serving(_make_app(), build_config)

    def test_duplicate_static_route_path_fails(self, tmp_path: Path) -> None:
        build_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [
                StaticRoute("/llms.txt", lambda: "a"),
                StaticRoute("llms.txt", lambda: "b"),
            ],
        )
        with pytest.raises(WebComPyException, match="duplicate"):
            _create_serving(_make_app(), build_config)

    def test_page_route_collision_fails_while_sibling_extension_succeeds(self, tmp_path: Path) -> None:
        router = _make_router(["/", "/documents/basic/components"])
        app = _make_app(router=router)

        bad_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/documents/basic/components", lambda: "conflict")],
        )
        with pytest.raises(WebComPyException, match="collides with page route"):
            _create_serving(app, bad_config)

        good_config = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/documents/basic/components.md", lambda: "# OK")],
        )
        serving = _create_serving(app, good_config)
        assert serving.static_route_paths == ("documents/basic/components.md",)

    def test_static_file_and_pwa_collisions_fail(self, tmp_path: Path) -> None:
        static_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/robots.txt", lambda: "x")],
        )
        with pytest.raises(WebComPyException, match="collides with static file"):
            _create_serving(_make_app(), static_conflict, static_files=("robots.txt",))

        pwa_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/manifest.webmanifest", lambda: "{}")],
            pwa=PWAConfig(enabled=True, manifest=ManifestConfig(name="TestApp")),
        )
        with pytest.raises(WebComPyException, match="collides with framework-generated PWA output"):
            _create_serving(_make_app(), pwa_conflict)

    def test_directory_prefix_and_mount_collisions_fail(self, tmp_path: Path) -> None:
        router = _make_router(["/", "/documents/basic/components"])
        app = _make_app(router=router)

        ancestor_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/documents/basic", lambda: "x")],
        )
        with pytest.raises(WebComPyException, match="collides with page route"):
            _create_serving(app, ancestor_conflict)

        page_index_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/documents/basic/components/index.html", lambda: "x")],
        )
        with pytest.raises(WebComPyException, match="collides with page route"):
            _create_serving(app, page_index_conflict)

        sibling_prefix_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [
                StaticRoute("/foo", lambda: "a"),
                StaticRoute("/foo/bar.txt", lambda: "b"),
            ],
        )
        with pytest.raises(WebComPyException, match="directory prefix overlaps"):
            _create_serving(_make_app(), sibling_prefix_conflict)

        static_prefix_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/assets", lambda: "x")],
        )
        with pytest.raises(WebComPyException, match="collides with static file"):
            _create_serving(_make_app(), static_prefix_conflict, static_files=("assets/app.css",))

        api_app = Starlette(routes=[Route("/ping", endpoint=lambda _req: JSONResponse({"ok": True}))])
        mount_conflict = _make_build_config(
            tmp_path,
            static_routes=lambda: [StaticRoute("/api/schema.json", lambda: "{}")],
        )
        mount_conflict.server.mounts = lambda: {"/api": api_app}
        with pytest.raises(WebComPyException, match="collides with ASGI mount prefix"):
            _create_serving(_make_app(), mount_conflict)


class TestStaticRoutesSsg:
    def test_ssg_exports_static_routes_before_pwa_precache_and_keeps_mounts_excluded(self, tmp_path: Path) -> None:
        from webcompy_cli._generate import generate_static_site
        from webcompy_server import configure_server_context

        pkg = tmp_path / "app"
        pkg.mkdir()
        mod_path = pkg / "_app_mod.py"
        mod_path.write_text("app = None\n", encoding="utf-8")

        api_app = Starlette(routes=[Route("/ping", endpoint=lambda _req: JSONResponse({"ok": True}))])
        router = _make_router(["/", "/about"])
        app = _make_app(router=router, base_url="/")

        fake_mod = types.ModuleType("fake_static_routes_ssg_mod")
        fake_mod.__file__ = str(mod_path)
        cast("Any", fake_mod).app = app
        sys.modules["fake_static_routes_ssg_mod"] = fake_mod

        build_config = WebComPyBuildConfig(
            fake_mod,
            pwa=PWAConfig(enabled=True, manifest=ManifestConfig(name="TestApp")),
            static_routes=lambda: [
                StaticRoute("/llms.txt", lambda: "# TestApp\n"),
                StaticRoute("/documents/guide.md", lambda: "# Guide\n"),
            ],
        )
        build_config.server.mounts = lambda: {"/api": api_app}

        saved_argv = sys.argv
        sys.argv = ["webcompy", "generate"]
        try:
            with (
                patch("webcompy_cli._generate.discover_config", return_value=build_config),
                patch("webcompy_cli._server.resolve_build_artifacts", return_value=_make_artifacts()),
                patch("webcompy_cli._server.get_static_files", return_value=()),
                patch("webcompy_cli._generate.get_static_files", return_value=()),
                patch("webcompy.ui._styles.get_styles_files", return_value={}, create=True),
            ):

                async def _run() -> None:
                    configure_server_context(app)
                    await generate_static_site()

                asyncio.run(_run())
        finally:
            sys.modules.pop("fake_static_routes_ssg_mod", None)
            sys.argv = saved_argv

        dist_dir = pkg / "dist"
        assert (dist_dir / "llms.txt").read_text(encoding="utf-8") == "# TestApp\n"
        assert (dist_dir / "documents" / "guide.md").read_text(encoding="utf-8") == "# Guide\n"
        assert not (dist_dir / "api").exists()
        sw_text = (dist_dir / "sw.js").read_text(encoding="utf-8")
        assert '"llms.txt"' in sw_text
        assert '"documents/guide.md"' in sw_text
