from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest

from webcompy.ui._styles import load_ui_styles_manifest, ui_style_file_names
from webcompy_cli._pwa import (
    SW_FILENAME,
    build_precache_entries,
    generate_sw,
    precache_entries_for_artifacts,
    runtime_entry_urls,
)
from webcompy_cli.config import ManifestConfig, PWAConfig, RuntimeCachingRule
from webcompy_server._html import PYODIDE_CDN_BASE_URL, PYODIDE_VERSION


def _pwa(**kwargs) -> PWAConfig:
    kwargs.setdefault("enabled", True)
    kwargs.setdefault("manifest", ManifestConfig(name="A"))
    return PWAConfig(**kwargs)


def _make_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    files = {
        "index.html": "<html></html>",
        "documents/foo/index.html": "<html></html>",
        "_webcompy-app-package/app-0+sha.deadbeef-py3-none-any.whl": "wheel",
        **{f"_webcompy-ui/{hashed}": "css" for hashed in ui_style_file_names()},
        f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs": "runtime",
        f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.asm.wasm": "runtimewasm",
        f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.asm.mjs": "runtimeasmmjs",
        f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/python_stdlib.zip": "stdlib",
        f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json": "{}",
        "_webcompy-assets/packages/numpy-1.0-py3-none-any.whl": "wasmwheel",
        "manifest.webmanifest": "{}",
        "sw.js": "old",
    }
    for rel, content in files.items():
        target = dist / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return dist


RUNTIME_FILES = {
    "pyodide/pyodide.mjs": Path("pyodide.mjs"),
    "pyodide/pyodide.asm.mjs": Path("pyodide.asm.mjs"),
    "pyodide/pyodide.asm.wasm": Path("pyodide.asm.wasm"),
    "pyodide/python_stdlib.zip": Path("python_stdlib.zip"),
    "pyodide/pyodide-lock.json": Path("pyodide-lock.json"),
}


class TestBuildPrecacheEntries:
    def test_none_mode_is_empty(self, tmp_path):
        dist = _make_dist(tmp_path)
        assert build_precache_entries(_pwa(precache="none"), dist_dir=dist) == []

    def test_none_mode_keeps_only_fallback(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(precache="none", fallback_path="offline.html"), dist_dir=dist)
        assert entries == ["offline.html"]

    def test_auto_enumerates_pages_and_assets(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(), dist_dir=dist)
        assert "index.html" in entries
        assert "./" in entries
        assert "documents/foo/index.html" in entries
        assert "documents/foo/" in entries
        assert "_webcompy-app-package/app-0+sha.deadbeef-py3-none-any.whl" in entries
        for hashed in ui_style_file_names():
            assert f"_webcompy-ui/{hashed}" in entries
        assert "_webcompy-ui/index.css" not in entries

    def test_pwa_output_files_excluded(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(), dist_dir=dist)
        assert "sw.js" not in entries
        assert "manifest.webmanifest" not in entries

    def test_wasm_packages_count_as_assets(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(), dist_dir=dist, runtime_asset_files=RUNTIME_FILES)
        assert "_webcompy-assets/packages/numpy-1.0-py3-none-any.whl" in entries

    def test_runtime_excluded_by_default(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(), dist_dir=dist, runtime_asset_files=RUNTIME_FILES)
        assert f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs" not in entries
        assert f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.asm.wasm" not in entries

    def test_runtime_opt_in_local_includes_and_warns(self, tmp_path, capsys):
        dist = _make_dist(tmp_path)
        runtime_files = {rel: dist / "_webcompy-assets" / PYODIDE_VERSION / rel for rel in RUNTIME_FILES}
        entries = build_precache_entries(_pwa(precache_runtime=True), dist_dir=dist, runtime_asset_files=runtime_files)
        assert f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs" in entries
        assert f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.asm.wasm" in entries
        err = capsys.readouterr().err
        assert "precache_runtime enabled" in err
        assert "MB" in err

    def test_runtime_opt_in_cdn_warns_partial_coverage(self, tmp_path, capsys):
        dist = _make_dist(tmp_path)
        urls = runtime_entry_urls("https://cdn.example/pyodide-lock.json")
        entries = build_precache_entries(
            _pwa(precache_runtime=True),
            dist_dir=dist,
            runtime_asset_files=None,
            cdn_runtime_urls=urls,
        )
        assert f"{PYODIDE_CDN_BASE_URL}/pyodide.mjs" in entries
        assert "https://cdn.example/pyodide-lock.json" in entries
        err = capsys.readouterr().err
        assert "entry files" in err
        assert "not guaranteed" in err

    def test_no_warning_when_runtime_opt_out(self, tmp_path, capsys):
        dist = _make_dist(tmp_path)
        build_precache_entries(_pwa(), dist_dir=dist, runtime_asset_files=RUNTIME_FILES)
        assert "precache_runtime" not in capsys.readouterr().err

    def test_fallback_path_added(self, tmp_path):
        dist = _make_dist(tmp_path)
        (dist / "offline.html").write_text("<html>off</html>", encoding="utf-8")
        entries = build_precache_entries(_pwa(fallback_path="offline.html"), dist_dir=dist)
        assert "offline.html" in entries

    def test_server_mode_no_pages(self):
        pwa = _pwa(precache_runtime=True)
        urls = runtime_entry_urls(None)
        entries = build_precache_entries(pwa, dist_dir=None, runtime_asset_files=None, cdn_runtime_urls=urls)
        assert all(entry.startswith("https://") for entry in entries)

    def test_entries_are_sorted(self, tmp_path):
        dist = _make_dist(tmp_path)
        entries = build_precache_entries(_pwa(), dist_dir=dist)
        assert entries == sorted(entries)

    def test_runtime_entry_urls_lockfile_optional(self):
        without = runtime_entry_urls(None)
        with_lock = runtime_entry_urls("https://example/lock.json")
        assert len(without) == 5
        assert all(url.startswith(f"{PYODIDE_CDN_BASE_URL}/") for url in without)
        assert with_lock[-1] == "https://example/lock.json"
        assert without == with_lock[:-1]


class TestPrecacheEntriesForArtifacts:
    def _artifacts(self, runtime_asset_files=None, lockfile_url=None):
        from webcompy_cli._build import BuildArtifacts

        return BuildArtifacts(
            app_version="1.2.3",
            wheel_filename="app.whl",
            runtime_asset_files=runtime_asset_files,
            lockfile_url=lockfile_url,
        )

    def test_local_runtime_not_included_without_opt_in(self, tmp_path):
        dist = _make_dist(tmp_path)
        runtime_files = {rel: dist / "_webcompy-assets" / PYODIDE_VERSION / rel for rel in RUNTIME_FILES}
        artifacts = self._artifacts(runtime_asset_files=runtime_files)
        entries = precache_entries_for_artifacts(_pwa(), artifacts, dist_dir=dist)
        assert f"_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs" not in entries

    def test_auto_includes_js_runtime_bundles_and_cdn_urls_only_when_opt_in(self, capsys):
        from webcompy_server._runtime_assets import RUNTIME_URL_PREFIX, load_runtime_manifest

        expected_js = [f"{RUNTIME_URL_PREFIX}/{hashed}" for hashed in sorted(load_runtime_manifest().values())]
        assert len(expected_js) == 3
        expected_ui = [f"_webcompy-ui/{hashed}" for hashed in sorted(load_ui_styles_manifest().values())]
        assert len(expected_ui) == 2
        expected_plain = sorted(expected_js + expected_ui)

        artifacts = self._artifacts(runtime_asset_files=None, lockfile_url="https://cdn/lock.json")
        plain = precache_entries_for_artifacts(_pwa(), artifacts)
        assert plain == expected_plain
        opted = precache_entries_for_artifacts(_pwa(precache_runtime=True), artifacts)
        for js_entry in expected_js:
            assert js_entry in opted
        for ui_entry in expected_ui:
            assert ui_entry in opted
        assert "https://cdn/lock.json" in opted
        assert "not guaranteed" in capsys.readouterr().err


class TestGenerateSW:
    def _sw(self, pwa: PWAConfig | None = None, entries: list[str] | None = None, version: str = "1.2.3") -> str:
        return generate_sw(pwa or _pwa(), version, entries if entries is not None else ["./", "index.html"])

    def test_config_embedded(self):
        pwa = _pwa(
            runtime=[RuntimeCachingRule(pattern="/api/", strategy="network-first", max_entries=10, max_age=60)],
            fallback_path="offline.html",
        )
        sw = self._sw(pwa, ["./", "index.html", "offline.html"])
        assert "__WC_PWA_CONFIG__" not in sw
        assert '"pattern":"/api/"' in sw
        assert '"maxEntries":10' in sw
        assert '"maxAge":60' in sw
        assert '"fallback":"offline.html"' in sw
        assert "You're offline" in sw

    def test_rule_cache_matches_full_url(self):
        sw = self._sw()
        assert sw.count("ignoreSearch") == 1
        assert "cache.match(request, { ignoreSearch" not in sw
        assert "cache.match(request)" in sw

    def test_rule_patterns_normalized(self):
        pwa = _pwa(
            runtime=[
                RuntimeCachingRule(pattern="static/**", strategy="cache-first"),
                RuntimeCachingRule(pattern="*.svg", strategy="stale-while-revalidate"),
                RuntimeCachingRule(pattern="/api/", strategy="network-first"),
            ]
        )
        sw = self._sw(pwa)
        assert '"pattern":"/static/**"' in sw
        assert '"pattern":"/*.svg"' in sw
        assert '"pattern":"/api/"' in sw

    def test_version_embedded_in_cache_names(self):
        sw = self._sw(version="7.7.7")
        match = re.search(r'"version":"([^"]+)"', sw)
        assert match is not None
        version = match.group(1)
        assert version.startswith("7.7.7-")
        assert re.search(r"-[0-9a-f]{12}$", version)
        assert 'PRECACHE_NAME = PREFIX + "v-" + CONFIG.version' in sw

    def test_config_hash_rotates_with_precache(self):
        def version_of(entries: list[str]) -> str:
            sw = self._sw(entries=entries)
            m = re.search(r'"version":"([^"]+)"', sw)
            assert m is not None
            return m.group(1)

        a = version_of(["./", "index.html"])
        b = version_of(["./", "index.html", "page/index.html"])
        assert a.split("-")[1] != b.split("-")[1]
        assert a == version_of(["./", "index.html"])

    def test_template_structure(self):
        sw = self._sw()
        assert 'self.addEventListener("install"' in sw
        assert 'self.addEventListener("activate"' in sw
        assert 'self.addEventListener("fetch"' in sw
        assert "skipWaiting" in sw
        assert "clients.claim" in sw
        assert '"/index.html"' in sw
        assert "scopeRelative" in sw
        assert "no-cors" in sw
        assert "X-WebComPy-Offline" in sw

    def test_script_end_sequences_escaped(self):
        sw = self._sw(entries=["</script>"])
        assert "</script>" not in sw


class TestServiceWorkerSourceValidity:
    def test_generated_worker_is_valid_javascript(self, tmp_path):
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            pytest.skip("node executable not available")
        pwa = _pwa(
            runtime=[
                RuntimeCachingRule(pattern="/api/", strategy="network-first", max_entries=5, max_age=30),
                RuntimeCachingRule(pattern="static/**", strategy="cache-first"),
                RuntimeCachingRule(pattern="*.svg", strategy="stale-while-revalidate"),
            ],
            fallback_path="offline.html",
        )
        sw = generate_sw(pwa, "1.0.0", ["./", "index.html", "offline.html", "https://cdn.example/core.js"])
        target = tmp_path / "sw.js"
        target.write_text(sw, encoding="utf-8")
        result = subprocess.run([node, "--check", str(target)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def _make_app(base_url: str = "/"):
    from webcompy.app import WebComPyApp, WebComPyAppConfig

    return WebComPyApp(root_component=cast("Any", lambda _: None), config=WebComPyAppConfig(base_url=base_url))


def _make_build_config(tmp_path: Path, pwa: PWAConfig) -> object:
    pkg = tmp_path / "app"
    pkg.mkdir()
    mod_path = pkg / "_app_mod.py"
    mod_path.write_text("app = None\n", encoding="utf-8")
    import importlib.util

    spec = importlib.util.spec_from_file_location("_ephemeral_sw", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from webcompy_cli.config import WebComPyBuildConfig

    return WebComPyBuildConfig(app_module=mod, pwa=pwa)


def _run_generate(build_config) -> Path:
    import asyncio
    import sys

    app = _make_app()
    build_config.app = app

    async def _trivial_asgi(scope, receive, send):
        if scope["type"] != "http":
            return
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"text/html")],
            }
        )
        await send({"type": "http.response.body", "body": b"<html></html>"})

    from webcompy_cli._build import BuildArtifacts

    class _FakeServingApp:
        def __init__(self) -> None:
            self.artifacts = BuildArtifacts(
                app_version="test-version",
                wheel_filename="test.whl",
                app_package_files={"test.whl": (b"x", "application/zip")},
            )
            self.asgi = None
            self.html_generator = None
            self.hash_cache: list[str] = []

    serving = _FakeServingApp()
    serving.asgi = _trivial_asgi

    saved_argv = sys.argv
    sys.argv = ["webcompy", "generate"]
    try:
        with (
            patch("webcompy_cli._generate.create_asgi_app", return_value=serving),
            patch("webcompy_cli._generate.discover_config", return_value=build_config),
            patch("webcompy_cli._generate.get_static_files", return_value=()),
            patch("webcompy.ui._styles.get_styles_files", return_value={}, create=True),
        ):
            from webcompy_cli._generate import generate_static_site

            asyncio.run(generate_static_site())
    finally:
        sys.argv = saved_argv
    return build_config.app_package_path / build_config.dist


class TestSSGServiceWorkerEmission:
    def test_sw_written_to_dist_with_precache(self, tmp_path):
        build_config = _make_build_config(tmp_path, _pwa())
        dist = _run_generate(build_config)
        sw_path = dist / SW_FILENAME
        assert sw_path.is_file()
        sw = sw_path.read_text(encoding="utf-8")
        assert '"index.html"' in sw
        assert '"./"' in sw
        assert '"test-version-' in sw

    def test_no_sw_when_disabled(self, tmp_path):
        build_config = _make_build_config(tmp_path, PWAConfig())
        dist = _run_generate(build_config)
        assert not (dist / SW_FILENAME).exists()


def _create_serving(app, build_config):
    from webcompy_cli._build import BuildArtifacts
    from webcompy_cli._server import create_asgi_app

    artifacts = BuildArtifacts(
        app_version="1.2.3",
        wheel_filename="test.whl",
        app_package_files={"test.whl": (b"x", "application/zip")},
    )
    with (
        patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
        patch("webcompy_cli._server.get_static_files", return_value=()),
    ):
        return create_asgi_app(app, build_config, mode="prod")


class TestServerServiceWorkerServing:
    @pytest.mark.asyncio
    async def test_serves_sw_with_no_cache_header(self, tmp_path):
        import httpx

        app = _make_app()
        build_config = _make_build_config(tmp_path, _pwa())
        serving = _create_serving(app, build_config)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=serving.asgi), base_url="http://test") as client:
            response = await client.get(f"/{SW_FILENAME}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/javascript")
        assert response.headers["cache-control"] == "no-cache"
        assert '"1.2.3-' in response.text

    @pytest.mark.asyncio
    async def test_serves_sw_under_prefix(self, tmp_path):
        import httpx

        app = _make_app(base_url="/pwa/")
        build_config = _make_build_config(tmp_path, _pwa())
        serving = _create_serving(app, build_config)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=serving.asgi), base_url="http://test") as client:
            response = await client.get("/pwa/sw.js")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_server_precache_contains_only_js_runtime_without_runtime_opt_in(self, tmp_path):
        import httpx

        from webcompy_server._runtime_assets import RUNTIME_URL_PREFIX, load_runtime_manifest

        expected_js = [f"{RUNTIME_URL_PREFIX}/{hashed}" for hashed in sorted(load_runtime_manifest().values())]
        expected_ui = [f"_webcompy-ui/{hashed}" for hashed in ui_style_file_names()]
        expected_precache = sorted(expected_js + expected_ui)
        app = _make_app()
        build_config = _make_build_config(tmp_path, _pwa())
        serving = _create_serving(app, build_config)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=serving.asgi), base_url="http://test") as client:
            response = await client.get(f"/{SW_FILENAME}")
        config_line = response.text.splitlines()[0]
        config = json.loads(config_line.split(" = ", 1)[1].rstrip(";"))
        assert config["precache"] == expected_precache

    @pytest.mark.asyncio
    async def test_disabled_returns_404(self, tmp_path):
        import httpx

        app = _make_app()
        build_config = _make_build_config(tmp_path, PWAConfig())
        serving = _create_serving(app, build_config)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=serving.asgi), base_url="http://test") as client:
            response = await client.get(f"/{SW_FILENAME}")
        assert response.status_code == 404


class TestPwaWorkerPrecacheFiltering:
    def test_precache_auto_keeps_worker_bootstrap_and_defers_worker_deps_and_wasm(self, tmp_path):
        from webcompy_cli._build import BuildArtifacts

        dist = _make_dist(tmp_path)
        (dist / "_webcompy-worker").mkdir(parents=True, exist_ok=True)
        (dist / "_webcompy-worker" / "chart-1234abcd.py").write_text("run_worker(w)\n", encoding="utf-8")
        (dist / "_webcompy-app-package" / "worker_chart_deps-0+sha.1234abcd.zip").write_bytes(b"a" * 250_000)
        main_wasm = dist / "_webcompy-assets" / "packages" / "mainpkg-1.0-py3-none-any.whl"
        main_wasm.write_bytes(b"m" * 100)
        worker_wasm = dist / "_webcompy-assets" / "packages" / "numpy-1.0-py3-none-any.whl"
        worker_wasm.write_bytes(b"n" * 350_000)

        artifacts = BuildArtifacts(
            app_version="1.0.0",
            wheel_filename="app-0+sha.deadbeef-py3-none-any.whl",
            pyodide_package_names=["mainpkg"],
            wasm_local_urls={
                "mainpkg": "/_webcompy-assets/packages/mainpkg-1.0-py3-none-any.whl",
                "numpy": "/_webcompy-assets/packages/numpy-1.0-py3-none-any.whl",
            },
            wasm_asset_files={
                "mainpkg-1.0-py3-none-any.whl": main_wasm,
                "numpy-1.0-py3-none-any.whl": worker_wasm,
            },
            app_package_files={
                "app-0+sha.deadbeef-py3-none-any.whl": (b"wheel", "application/octet-stream"),
                "worker_chart_deps-0+sha.1234abcd.zip": (b"a" * 250_000, "application/zip"),
            },
            worker_script_map={"chart": "chart-1234abcd.py"},
            worker_packages={"chart": ["numpy"]},
            worker_dep_archives={"chart": "worker_chart_deps-0+sha.1234abcd.zip"},
        )

        entries = precache_entries_for_artifacts(
            _pwa(precache="auto", precache_runtime=False), artifacts, dist_dir=dist
        )
        assert "_webcompy-worker/chart-1234abcd.py" in entries
        assert "_webcompy-app-package/app-0+sha.deadbeef-py3-none-any.whl" in entries
        assert "_webcompy-assets/packages/mainpkg-1.0-py3-none-any.whl" in entries
        assert "_webcompy-app-package/worker_chart_deps-0+sha.1234abcd.zip" not in entries
        assert "_webcompy-assets/packages/numpy-1.0-py3-none-any.whl" not in entries

    def test_precache_runtime_true_includes_worker_archives_wasm_and_logs_size(self, tmp_path, capsys):
        from webcompy_cli._build import BuildArtifacts

        dist = _make_dist(tmp_path)
        archive_path = dist / "_webcompy-app-package" / "worker_chart_deps-0+sha.1234abcd.zip"
        archive_path.write_bytes(b"a" * 500_000)
        worker_wasm = dist / "_webcompy-assets" / "packages" / "numpy-1.0-py3-none-any.whl"
        worker_wasm.write_bytes(b"n" * 700_000)

        artifacts = BuildArtifacts(
            app_version="1.0.0",
            wheel_filename="app-0+sha.deadbeef-py3-none-any.whl",
            pyodide_package_names=[],
            wasm_local_urls={"numpy": "/_webcompy-assets/packages/numpy-1.0-py3-none-any.whl"},
            wasm_asset_files={"numpy-1.0-py3-none-any.whl": worker_wasm},
            app_package_files={
                "app-0+sha.deadbeef-py3-none-any.whl": (b"wheel", "application/octet-stream"),
                "worker_chart_deps-0+sha.1234abcd.zip": (b"a" * 500_000, "application/zip"),
            },
            worker_packages={"chart": ["numpy"]},
            worker_dep_archives={"chart": "worker_chart_deps-0+sha.1234abcd.zip"},
            worker_lockfile_url="https://cdn.example/pyodide-lock.json",
        )

        entries = precache_entries_for_artifacts(_pwa(precache="auto", precache_runtime=True), artifacts, dist_dir=dist)
        assert "_webcompy-app-package/worker_chart_deps-0+sha.1234abcd.zip" in entries
        assert "_webcompy-assets/packages/numpy-1.0-py3-none-any.whl" in entries
        err = capsys.readouterr().err
        assert "1.2 MB" in err
        assert "offline startup is not guaranteed" in err

    def test_precache_auto_defers_zero_dep_external_worker_archive(self, tmp_path):
        from webcompy_cli._build import BuildArtifacts

        dist = _make_dist(tmp_path)
        (dist / "_webcompy-app-package" / "app-0+sha.deadbeef.zip").write_bytes(b"appzip")
        worker_script = dist / "_webcompy-worker" / "calc-abcdef01.py"
        worker_script.parent.mkdir(parents=True, exist_ok=True)
        worker_script.write_text("# bootstrap", encoding="utf-8")
        ext_archive = dist / "_webcompy-app-package" / "worker_calc_deps-0+sha.1234abcd.zip"
        ext_archive.write_bytes(b"z" * 4096)

        artifacts = BuildArtifacts(
            app_version="1.0.0",
            wheel_filename="app-0+sha.deadbeef.zip",
            pyodide_package_names=[],
            app_package_files={
                "app-0+sha.deadbeef.zip": (b"appzip", "application/zip"),
                "worker_calc_deps-0+sha.1234abcd.zip": (b"z" * 4096, "application/zip"),
            },
            worker_script_map={"calc": "calc-abcdef01.py"},
            worker_dep_archives={"calc": "worker_calc_deps-0+sha.1234abcd.zip"},
        )

        entries = precache_entries_for_artifacts(
            _pwa(precache="auto", precache_runtime=False),
            artifacts,
            dist_dir=dist,
        )
        assert "_webcompy-app-package/app-0+sha.deadbeef.zip" in entries
        assert "_webcompy-worker/calc-abcdef01.py" in entries
        assert "_webcompy-app-package/worker_calc_deps-0+sha.1234abcd.zip" not in entries
