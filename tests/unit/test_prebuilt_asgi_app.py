# browser-dualrun: skip

from __future__ import annotations

import asyncio
import importlib.metadata
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy import load_text
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.di import inject
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.ports import COOKIE_PORT_KEY
from webcompy.router import Router, RouterView
from webcompy.rpc import Procedure
from webcompy.ui._styles import load_ui_styles_manifest
from webcompy_server import (
    PREBUILD_MANIFEST_FILENAME,
    PREBUILD_SCHEMA_VERSION,
    WEBCOMPY_PREBUILT_DIR_ENV,
    PrebuildManifest,
    StaticRoute,
    create_prebuilt_asgi_app,
)
from webcompy_server._html import PYODIDE_VERSION, get_runtime_asset_prefix


@dataclass
class _PingParams:
    name: str


def _make_manifest_dict(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema_version": PREBUILD_SCHEMA_VERSION,
        "webcompy_version": importlib.metadata.version("webcompy"),
        "pyodide_version": PYODIDE_VERSION,
        "app_package_name": "my_app",
        "app_version": "0.1.0",
        "base_url": "/",
        "wheel_mode": "bundled",
        "wheel_filename": "my_app-0.1.0-py3-none-any.whl",
        "fw_wheel_filename": "",
        "extra_wheel_filenames": None,
        "pyodide_package_names": [],
        "wasm_serving": "cdn",
        "wasm_asset_files": {},
        "runtime_serving": "cdn",
        "runtime_asset_files": [],
        "lockfile_url": None,
        "resource_allow_list": [],
        "resource_version": None,
        "static_files": [],
        "static_routes": [],
        "ui_css_files": dict(load_ui_styles_manifest()),
        "static_css_files": {"site.css": "_webcompy-static/site.1234abcd.css"},
        "pwa_enabled": False,
        "loading_template_html": None,
        "prerender_mode": "none",
        "prerendered_routes": {},
        "has_404_html": False,
        "ssr_enabled": True,
    }
    data.update(overrides)
    return data


def _write_prebuilt_tree(
    root: Path,
    manifest_overrides: dict[str, Any] | None = None,
    *,
    files: dict[str, bytes] | None = None,
) -> Path:
    data = _make_manifest_dict(**(manifest_overrides or {}))
    root.mkdir(parents=True, exist_ok=True)
    public_dir = root / "public"
    public_dir.mkdir(exist_ok=True)

    wheel_dir = public_dir / "_webcompy-app-package"
    wheel_dir.mkdir(exist_ok=True)
    (wheel_dir / data["wheel_filename"]).write_bytes(b"app-wheel-bytes")
    for extra in data["extra_wheel_filenames"] or ():
        (wheel_dir / extra).write_bytes(b"extra-wheel-bytes")

    ui_dir = public_dir / "_webcompy-ui"
    ui_dir.mkdir(exist_ok=True)
    for hashed_name in data["ui_css_files"].values():
        (ui_dir / hashed_name).write_bytes(b"body{color:black;}")

    for hashed_rel in data["static_css_files"].values():
        static_target = public_dir / hashed_rel
        static_target.parent.mkdir(parents=True, exist_ok=True)
        static_target.write_bytes(b"body{margin:0;}")

    for rel, content in (files or {}).items():
        target = public_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    (root / PREBUILD_MANIFEST_FILENAME).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return root


def _build_demo_app(*, base_url: str = "/", mode: str = "history") -> WebComPyApp:
    @define_component()
    def HomePage(_ctx: Any):
        return html.DIV({"id": "home"}, "Home Page")

    @define_component()
    async def DynamicPage(_ctx: Any):
        inject(COOKIE_PORT_KEY).set("wc_session", "prebuild123", path="/")
        text = await load_text("snippets/hello.txt")
        return html.DIV({"id": "dynamic"}, f"Dyn:{text}")

    @define_component()
    def AppRoot(_ctx: Any):
        return html.DIV({}, RouterView())

    router = Router(
        {"path": "/", "component": HomePage},
        {"path": "/dynamic", "component": DynamicPage},
        mode=cast("Any", mode),
        preload=False,
    )
    return WebComPyApp(
        root_component=AppRoot,
        router=router,
        config=WebComPyAppConfig(base_url=base_url),
    )


class TestCreatePrebuiltAsgiAppInputModes:
    def test_missing_prebuilt_and_env_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv(WEBCOMPY_PREBUILT_DIR_ENV, raising=False)
        app = _build_demo_app()
        with pytest.raises(WebComPyException, match=WEBCOMPY_PREBUILT_DIR_ENV):
            create_prebuilt_asgi_app(app)

    @pytest.mark.asyncio
    async def test_loads_from_env_var_and_path_str(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        prebuilt_dir = _write_prebuilt_tree(tmp_path / "prebuilt")
        monkeypatch.setenv(WEBCOMPY_PREBUILT_DIR_ENV, str(prebuilt_dir))
        app = _build_demo_app()

        asgi_from_env = create_prebuilt_asgi_app(app)
        asgi_from_str = create_prebuilt_asgi_app(app, str(prebuilt_dir))

        for asgi in (asgi_from_env, asgi_from_str):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=asgi),
                base_url="http://testserver",
            ) as client:
                res = await client.get("/_webcompy-app-package/my_app-0.1.0-py3-none-any.whl")
                assert res.status_code == 200
                assert res.content == b"app-wheel-bytes"


class TestPrebuiltAssetAndStaticRoutes:
    @pytest.mark.asyncio
    async def test_asset_cache_headers_pwa_and_static_map(self, tmp_path: Path) -> None:
        runtime_prefix = get_runtime_asset_prefix(PYODIDE_VERSION)
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "base_url": "/sub/",
                "wheel_mode": "split",
                "fw_wheel_filename": "webcompy-0.1.0-py3-none-any.whl",
                "extra_wheel_filenames": ["webcompy-0.1.0-py3-none-any.whl"],
                "wasm_serving": "local",
                "wasm_asset_files": {"numpy": "numpy-2.0.0-wasm.whl"},
                "runtime_serving": "local",
                "runtime_asset_files": ["core.js"],
                "resource_allow_list": ["data/info.txt"],
                "static_files": ["robots.txt"],
                "static_routes": [
                    {
                        "path": "llms.txt",
                        "media_type": "text/plain; charset=utf-8",
                        "cache_control": "public, max-age=60",
                    }
                ],
                "pwa_enabled": True,
            },
            files={
                "_webcompy-assets/packages/numpy-2.0.0-wasm.whl": b"wasm-whl",
                f"{runtime_prefix}/core.js": b"console.log(1);",
                "_webcompy-resource/data/info.txt": b"resource-body",
                "robots.txt": b"User-agent: *\n",
                "llms.txt": b"# Docs\n",
                "manifest.webmanifest": b'{"name":"demo"}',
                "sw.js": b"self.addEventListener('fetch', () => {});",
            },
        )
        app = _build_demo_app(base_url="/sub/")
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_app_whl = await client.get("/sub/_webcompy-app-package/my_app-0.1.0-py3-none-any.whl")
            r_fw_whl = await client.get("/_webcompy-app-package/webcompy-0.1.0-py3-none-any.whl")
            r_missing_whl = await client.get("/_webcompy-app-package/evil.whl")
            r_wasm = await client.get("/sub/_webcompy-assets/packages/numpy-2.0.0-wasm.whl")
            r_runtime = await client.get(f"/sub/{runtime_prefix}/core.js")
            hashed_index_css = load_ui_styles_manifest()["index.css"]
            r_ui = await client.get(f"/sub/_webcompy-ui/{hashed_index_css}")
            r_ui_unhashed = await client.get("/sub/_webcompy-ui/index.css")
            r_ui_unhashed_root = await client.get("/_webcompy-ui/index.css")
            r_ui_traversal = await client.get("/_webcompy-ui/.hidden.css")
            r_static_css = await client.get("/sub/_webcompy-static/site.1234abcd.css")
            r_static_css_unhashed = await client.get("/_webcompy-static/site.css")
            r_res_versioned = await client.get("/sub/_webcompy-resource/data/info.txt?v=abc123")
            r_res_unversioned = await client.get("/_webcompy-resource/data/info.txt")
            r_res_blocked = await client.get("/_webcompy-resource/secret.txt")
            r_static_file = await client.get("/sub/robots.txt")
            r_static_post = await client.post("/sub/robots.txt")
            r_static_route = await client.get("/llms.txt")
            r_pwa_manifest = await client.get("/sub/manifest.webmanifest")
            r_pwa_sw = await client.get("/sw.js")

        assert r_app_whl.status_code == 200
        assert r_app_whl.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_fw_whl.status_code == 200
        assert r_fw_whl.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_missing_whl.status_code == 404

        assert r_wasm.status_code == 200
        assert r_wasm.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_runtime.status_code == 200
        assert r_runtime.headers["cache-control"] == "public, max-age=31536000, immutable"

        assert r_ui.status_code == 200
        assert "text/css" in r_ui.headers["content-type"]
        assert r_ui.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_ui_unhashed.status_code == 404
        assert r_ui_unhashed_root.status_code == 404
        assert r_ui_traversal.status_code == 404
        assert r_static_css.status_code == 200
        assert r_static_css.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_static_css_unhashed.status_code == 404

        assert r_res_versioned.status_code == 200
        assert r_res_versioned.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r_res_unversioned.status_code == 200
        assert r_res_unversioned.headers["cache-control"] == "public, max-age=3600"
        assert r_res_blocked.status_code == 404

        assert r_static_file.status_code == 200
        assert r_static_file.content == b"User-agent: *\n"
        assert r_static_file.headers["cache-control"] == "public, max-age=0, must-revalidate"
        assert r_static_post.status_code == 405

        assert r_static_route.status_code == 200
        assert r_static_route.headers["cache-control"] == "public, max-age=60"
        assert r_static_route.content == b"# Docs\n"

        assert r_pwa_manifest.status_code == 200
        assert r_pwa_manifest.headers["content-type"].startswith("application/manifest+json")
        assert r_pwa_sw.status_code == 200
        assert r_pwa_sw.headers["cache-control"] == "no-cache"

    @pytest.mark.asyncio
    async def test_runtime_static_route_overrides_prebuilt_static_route_and_missing_file_returns_404(
        self, tmp_path: Path
    ) -> None:
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "static_files": ["gone.txt"],
                "static_routes": [
                    {
                        "path": "llms.txt",
                        "media_type": "text/plain; charset=utf-8",
                        "cache_control": "public, max-age=60",
                    }
                ],
            },
            files={"llms.txt": b"# Built-time"},
        )
        app = _build_demo_app()
        asgi = create_prebuilt_asgi_app(
            app,
            prebuilt_dir,
            static_routes=[StaticRoute("/llms.txt", lambda: "# Runtime Override", cache_control="no-cache")],
        )

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_override = await client.get("/llms.txt")
            r_missing_disk = await client.get("/gone.txt")

        assert r_override.status_code == 200
        assert r_override.text == "# Runtime Override"
        assert r_override.headers["cache-control"] == "no-cache"
        assert r_missing_disk.status_code == 404

    @pytest.mark.asyncio
    async def test_js_runtime_served_from_public_and_falls_back_to_package_data(self, tmp_path: Path) -> None:
        from webcompy_server._runtime_assets import RUNTIME_CACHE_CONTROL, load_runtime_manifest

        custom_name = "main.deadbeef.js"
        prebuilt_custom = _write_prebuilt_tree(
            tmp_path / "prebuilt-custom",
            manifest_overrides={"js_runtime_files": {"main.js": custom_name}},
            files={f"_webcompy-runtime/{custom_name}": b"/*custom-runtime*/"},
        )
        asgi_custom = create_prebuilt_asgi_app(_build_demo_app(), prebuilt_custom)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi_custom),
            base_url="http://testserver",
        ) as client:
            r_ok = await client.get(f"/_webcompy-runtime/{custom_name}")
            r_miss = await client.get("/_webcompy-runtime/main.00000000.js")

        assert r_ok.status_code == 200
        assert r_ok.content == b"/*custom-runtime*/"
        assert r_ok.headers["cache-control"] == RUNTIME_CACHE_CONTROL
        assert r_ok.headers["content-type"].startswith("text/javascript")
        assert r_miss.status_code == 404

        bundled_main = load_runtime_manifest()["main.js"]
        prebuilt_fallback = _write_prebuilt_tree(tmp_path / "prebuilt-fallback")
        asgi_fallback = create_prebuilt_asgi_app(_build_demo_app(), prebuilt_fallback)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi_fallback),
            base_url="http://testserver",
        ) as client:
            r_fb = await client.get(f"/_webcompy-runtime/{bundled_main}")
            r_fb_miss = await client.get("/_webcompy-runtime/unknown.12345678.js")

        assert r_fb.status_code == 200
        assert r_fb.headers["cache-control"] == RUNTIME_CACHE_CONTROL
        assert r_fb.headers["content-type"].startswith("text/javascript")
        assert r_fb_miss.status_code == 404


class TestHybridPrerenderAndSsrDisabled:
    @pytest.mark.asyncio
    async def test_hybrid_prerendered_route_bypasses_ssr_and_fallback_uses_cookie_and_loading_template(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "resource_allow_list": ["snippets/hello.txt"],
                "loading_template_html": '<div id="webcompy-loading"><span data-wc-status="">CustomBooting</span></div>',
                "prerender_mode": "static",
                "prerendered_routes": {"": "index.html"},
                "ssr_enabled": True,
            },
            files={
                "index.html": b"<!doctype html><html><body>PRERENDERED_HOME</body></html>",
                "_webcompy-resource/snippets/hello.txt": b"from-disk",
            },
        )
        app = _build_demo_app()
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            orig_create_ctx = app.create_render_context

            def _fail_if_called(*_a: Any, **_kw: Any) -> Any:
                raise AssertionError("SSR should not run for pre-rendered routes")

            monkeypatch.setattr(app, "create_render_context", _fail_if_called)
            r_home = await client.get("/")
            assert r_home.status_code == 200
            assert "PRERENDERED_HOME" in r_home.text

            monkeypatch.setattr(app, "create_render_context", orig_create_ctx)
            r_dyn = await client.get("/dynamic")
            assert r_dyn.status_code == 200
            assert "Dyn:from-disk" in r_dyn.text
            assert 'id="webcompy-loading"' in r_dyn.text
            assert "CustomBooting" in r_dyn.text
            assert "wc_session=prebuild123" in r_dyn.headers.get("set-cookie", "")

    @pytest.mark.asyncio
    async def test_prerender_all_serves_404_html_and_never_runs_ssr(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "prerender_mode": "all",
                "prerendered_routes": {"": "index.html", "dynamic": "dynamic/index.html"},
                "has_404_html": True,
                "ssr_enabled": False,
            },
            files={
                "index.html": b"<html><body>STATIC_HOME</body></html>",
                "dynamic/index.html": b"<html><body>STATIC_DYNAMIC</body></html>",
                "404.html": b"<html><body>CUSTOM_404_PAGE</body></html>",
            },
        )
        app = _build_demo_app()

        def _fail_if_called(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("SSR must never run when ssr_enabled=False")

        monkeypatch.setattr(app, "create_render_context", _fail_if_called)
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_ok = await client.get("/dynamic")
            r_missing_html = await client.get("/missing", headers={"Accept": "text/html;q=0.9,application/xhtml+xml"})
            r_missing_json = await client.get("/missing", headers={"Accept": "application/json"})

        assert r_ok.status_code == 200
        assert "STATIC_DYNAMIC" in r_ok.text
        assert r_missing_html.status_code == 404
        assert "CUSTOM_404_PAGE" in r_missing_html.text
        assert r_missing_json.status_code == 404
        assert "CUSTOM_404_PAGE" not in r_missing_json.text

    @pytest.mark.asyncio
    async def test_hash_mode_ssr_disabled_serves_prerendered_root(self, tmp_path: Path) -> None:
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "prerender_mode": "all",
                "prerendered_routes": {"": "index.html"},
                "ssr_enabled": False,
            },
            files={"index.html": b"<html><body>HASH_ROOT</body></html>"},
        )
        app = _build_demo_app(mode="hash")
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_root = await client.get("/")
            r_other = await client.get("/other")

        assert r_root.status_code == 200
        assert "HASH_ROOT" in r_root.text
        assert r_other.status_code == 404

    @pytest.mark.asyncio
    async def test_hash_mode_ssr_enabled_awaits_scheduler_without_emitting_set_cookie(self, tmp_path: Path) -> None:
        @define_component()
        async def HashRoot(_ctx: Any):
            inject(COOKIE_PORT_KEY).set("hash_c", "ok", path="/")
            text = await load_text("snippets/hello.txt")
            return html.DIV({}, f"HashSSR:{text}")

        app = WebComPyApp(
            root_component=HashRoot,
            config=WebComPyAppConfig(base_url="/sub/"),
        )
        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={
                "base_url": "/sub/",
                "resource_allow_list": ["snippets/hello.txt"],
                "prerender_mode": "none",
                "ssr_enabled": True,
            },
            files={"_webcompy-resource/snippets/hello.txt": b"hash-res"},
        )
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_sub = await client.get("/sub/")

        assert r_sub.status_code == 200
        assert "HashSSR:hash-res" in r_sub.text
        assert "set-cookie" not in r_sub.headers


class TestServeAssetsFalseAndZeroFs:
    @pytest.mark.asyncio
    async def test_serve_assets_false_with_ssr_disabled_keeps_mounts_rpc_and_static_routes_only(self) -> None:
        ping = Procedure("ping", _PingParams, str)

        async def _ping_impl(params: _PingParams) -> str:
            return f"pong:{params.name}"

        app = _build_demo_app()
        app.rpc.bind(ping, _ping_impl)

        api_app = Starlette(routes=[Route("/hello", lambda _req: JSONResponse({"ok": True}))])
        manifest = PrebuildManifest.from_dict(
            _make_manifest_dict(prerender_mode="all", ssr_enabled=False),
            prebuilt_dir=None,
            embedded_resources={},
        )
        asgi = create_prebuilt_asgi_app(
            app,
            manifest,
            mounts={"/api": api_app},
            static_routes=[StaticRoute("/healthz", lambda: "ok")],
            serve_assets=False,
        )

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_api = await client.get("/api/hello")
            r_health = await client.get("/healthz")
            r_rpc = await client.post(
                "/_webcompy-rpc",
                json={"jsonrpc": "2.0", "method": "ping", "params": {"name": "wc"}, "id": 1},
            )
            r_page = await client.get("/", headers={"Accept": "text/html"})

        assert r_api.status_code == 200
        assert r_api.json() == {"ok": True}
        assert r_health.status_code == 200
        assert r_health.text == "ok"
        assert r_rpc.status_code == 200
        assert r_rpc.json()["result"] == "pong:wc"
        assert r_page.status_code == 404

    @pytest.mark.asyncio
    async def test_serve_assets_false_with_in_memory_embedded_resources_runs_ssr(self) -> None:
        app = _build_demo_app()
        manifest = PrebuildManifest.from_dict(
            _make_manifest_dict(
                resource_allow_list=["snippets/hello.txt"],
                prerender_mode="none",
                ssr_enabled=True,
            ),
            prebuilt_dir=None,
            embedded_resources={"snippets/hello.txt": b"in-memory-zero-fs"},
        )
        asgi = create_prebuilt_asgi_app(app, manifest, serve_assets=False)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_dyn = await client.get("/dynamic")
            r_asset = await client.get("/_webcompy-ui/index.css")

        assert r_dyn.status_code == 200
        assert "Dyn:in-memory-zero-fs" in r_dyn.text
        assert r_asset.status_code == 404


class TestRootAppAndEmscriptenRuntimeConstraints:
    def test_root_app_fetch_wiring(self, tmp_path: Path) -> None:
        prebuilt_dir = _write_prebuilt_tree(tmp_path / "prebuilt")
        app = _build_demo_app()
        host_app = Starlette()
        sub_asgi = create_prebuilt_asgi_app(app, prebuilt_dir, root_app=host_app)
        host_app.mount("/web", sub_asgi)

        assert app._server_fetch_port is not None
        assert app._server_fetch_port._asgi_app is host_app

    @pytest.mark.asyncio
    async def test_emscripten_mode_avoids_file_response_and_to_thread(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        import webcompy.utils._environment as env_mod
        import webcompy_server._asgi as asgi_mod

        prebuilt_dir = _write_prebuilt_tree(
            tmp_path / "prebuilt",
            manifest_overrides={"static_files": ["note.txt"]},
            files={"note.txt": b"hello-wasm"},
        )
        app = _build_demo_app()
        asgi = create_prebuilt_asgi_app(
            app,
            prebuilt_dir,
            static_routes=[StaticRoute("/sync.txt", lambda: "sync-inline")],
        )

        def _forbid_file_response(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("FileResponse must not be constructed when IS_EMSCRIPTEN=True")

        async def _forbid_to_thread(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("asyncio.to_thread must not be called when IS_EMSCRIPTEN=True")

        monkeypatch.setattr(env_mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(asgi_mod, "FileResponse", _forbid_file_response)
        monkeypatch.setattr(asyncio, "to_thread", _forbid_to_thread)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_static = await client.get("/note.txt")
            r_dyn_static = await client.get("/sync.txt")

        assert r_static.status_code == 200
        assert r_static.content == b"hello-wasm"
        assert r_dyn_static.status_code == 200
        assert r_dyn_static.text == "sync-inline"

    def test_subprocess_does_not_import_webcompy_cli(self, tmp_path: Path) -> None:
        prebuilt_dir = _write_prebuilt_tree(tmp_path / "prebuilt")
        script = (
            "import sys\n"
            "from webcompy.app import WebComPyApp, WebComPyAppConfig\n"
            "from webcompy.components import define_component\n"
            "from webcompy.elements import raw as html\n"
            "from webcompy_server import create_prebuilt_asgi_app\n"
            "@define_component()\n"
            "def SubRoot(_ctx):\n"
            "    return html.DIV({}, 'ok')\n"
            "app = WebComPyApp(root_component=SubRoot)\n"
            f"create_prebuilt_asgi_app(app, {str(prebuilt_dir)!r})\n"
            "assert 'webcompy_cli' not in sys.modules, [k for k in sys.modules if 'webcompy_cli' in k]\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr or proc.stdout
