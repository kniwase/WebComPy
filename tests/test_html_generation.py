import json
import re

import pytest

from webcompy.components._generator import define_component
from webcompy_server._html import PYODIDE_CDN_BASE_URL, PYODIDE_VERSION, generate_html
from webcompy_server._runtime_assets import runtime_asset_url
from webcompy_testing import create_test_app, render_app_html


@define_component()
def TestRoot(context):
    from webcompy.elements import html

    return html.DIV({}, "test")


def _make_app(**config_kwargs):
    return create_test_app(root_component=TestRoot, **config_kwargs)


def _generate_html(app, **kwargs):
    return render_app_html(app, **kwargs)


def _extract_manifest(html_str: str) -> dict:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


class TestGenerateHtmlDefaultMode:
    def test_packages_include_cdn_names(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            pyodide_package_names=["numpy", "matplotlib"],
        )
        manifest = _extract_manifest(html_str)
        assert manifest["v"] == 2
        assert "numpy" in manifest["pyodide"]["packages"]
        assert "matplotlib" in manifest["pyodide"]["packages"]

    def test_no_lockfile_url_by_default(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        manifest = _extract_manifest(html_str)
        assert "lockfile_url" not in manifest["pyodide"]


class TestGenerateHtmlWasmLocalServing:
    def test_wasm_replaced_with_local_urls(self):
        app = _make_app()
        wasm_local_urls = {
            "numpy": "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
            "matplotlib": "/_webcompy-assets/packages/matplotlib-3.8.4-cp313-cp313-pyodide_2025_0_wasm32.whl",
        }
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            pyodide_package_names=["numpy", "matplotlib"],
            wasm_local_urls=wasm_local_urls,
        )
        pkgs = _extract_manifest(html_str)["pyodide"]["packages"]
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in pkgs
        assert "/_webcompy-assets/packages/matplotlib-3.8.4-cp313-cp313-pyodide_2025_0_wasm32.whl" in pkgs
        assert "numpy" not in pkgs
        assert "matplotlib" not in pkgs

    def test_cdn_packages_not_replaced(self):
        app = _make_app()
        wasm_local_urls = {
            "numpy": "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
        }
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            pyodide_package_names=["numpy", "httpx"],
            wasm_local_urls=wasm_local_urls,
        )
        pkgs = _extract_manifest(html_str)["pyodide"]["packages"]
        assert "httpx" in pkgs
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in pkgs

    def test_lockfile_url_cdn(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            lockfile_url=f"{PYODIDE_CDN_BASE_URL}/pyodide-lock.json",
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["lockfile_url"] == f"{PYODIDE_CDN_BASE_URL}/pyodide-lock.json"

    def test_lockfile_url_local(self):
        app = _make_app()
        expected = f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json"
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            lockfile_url=expected,
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["lockfile_url"] == expected

    def test_combined_wasm_local_and_lockfile_url(self):
        app = _make_app()
        wasm_local_urls = {
            "numpy": "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
        }
        expected_lock = f"{PYODIDE_CDN_BASE_URL}/pyodide-lock.json"
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            pyodide_package_names=["numpy"],
            wasm_local_urls=wasm_local_urls,
            lockfile_url=expected_lock,
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in pyodide_cfg["packages"]
        assert pyodide_cfg["lockfile_url"] == expected_lock


def _extract_module_scripts(html_str: str) -> list[str]:
    return re.findall(r'<script[^>]+type="module"[^>]+src="([^"]+)"', html_str)


class TestGenerateHtmlRuntimeLocalServing:
    def test_runtime_emits_hashed_main_module_and_no_pyscript_artifacts(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        expected_main = runtime_asset_url("/", "main.js")
        assert _extract_module_scripts(html_str) == [expected_main]
        assert "core.js" not in html_str
        assert "core.css" not in html_str
        assert '<script type="py"' not in html_str

    def test_runtime_local_manifest_includes_index_url_and_lockfile(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["index_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/"
        assert pyodide_cfg["lockfile_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json"

    def test_runtime_cdn_uses_cdn_index_url_and_no_lockfile(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["index_url"] == f"{PYODIDE_CDN_BASE_URL}/"
        assert "lockfile_url" not in pyodide_cfg
        assert "pyscript.net" not in html_str

    def test_runtime_local_with_base_url(self):
        app = _make_app(base_url="/myapp/")
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        manifest = _extract_manifest(html_str)
        assert manifest["pyodide"]["index_url"] == f"/myapp/_webcompy-assets/{PYODIDE_VERSION}/pyodide/"
        assert (
            manifest["pyodide"]["lockfile_url"]
            == f"/myapp/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json"
        )
        assert manifest["workers"]["default_entry_url"] == runtime_asset_url("/myapp/", "worker-entry.js")
        assert _extract_module_scripts(html_str) == [runtime_asset_url("/myapp/", "main.js")]

    def test_runtime_local_overrides_lockfile_url(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
            lockfile_url=f"{PYODIDE_CDN_BASE_URL}/pyodide-lock.json",
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["lockfile_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json"
        assert pyodide_cfg["index_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/"

    def test_runtime_cdn_wasm_local_lockfile_url(self):
        app = _make_app()
        expected_lock = f"{PYODIDE_CDN_BASE_URL}/pyodide-lock.json"
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
            lockfile_url=expected_lock,
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["index_url"] == f"{PYODIDE_CDN_BASE_URL}/"
        assert pyodide_cfg["lockfile_url"] == expected_lock
        assert _extract_module_scripts(html_str) == [runtime_asset_url("/", "main.js")]

    def test_no_inline_executable_scripts_and_pre_paint_external(self):
        from bs4 import BeautifulSoup

        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=True,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            pwa_enabled=True,
        )
        soup = BeautifulSoup(html_str, "html.parser")
        for script in soup.find_all("script"):
            script_type = script.get("type")
            has_src = script.get("src") is not None
            if script_type in ("application/json", "application/ld+json"):
                continue
            assert has_src, f"Unexpected inline executable script: {script}"
        pre_paint_src = runtime_asset_url("/", "pre-paint.js")
        assert soup.find("script", attrs={"src": pre_paint_src}) is not None
        manifest = _extract_manifest(html_str)
        assert manifest["pwa"] == {"sw_url": "/sw.js", "scope": "/"}
        assert manifest["dev_reload_url"] == "/_webcompy_reload"


class TestHtmlAttrsInSsgOutput:
    @pytest.mark.asyncio
    async def test_html_attrs_in_static_generation(self):
        app = _make_app()
        ctx = app.create_render_context()
        ctx.set_html_attr("data-theme", "dark")
        html_str = await generate_html(
            ctx,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        ctx.dispose()
        assert '<html data-theme="dark">' in html_str

    @pytest.mark.asyncio
    async def test_multiple_html_attrs_in_static_generation(self):
        app = _make_app()
        ctx = app.create_render_context()
        ctx.set_html_attr("lang", "ja")
        ctx.set_html_attr("class", "dark")
        html_str = await generate_html(
            ctx,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        ctx.dispose()
        assert '<html lang="ja" class="dark">' in html_str or '<html class="dark" lang="ja">' in html_str

    @pytest.mark.asyncio
    async def test_computed_html_attr_in_static_generation(self):
        from webcompy.signal import Signal, use_computed

        app = _make_app()
        ctx = app.create_render_context()
        theme = Signal("light")
        ctx.set_html_attr("class", use_computed(lambda: theme.value))
        html_str = await generate_html(
            ctx,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        ctx.dispose()
        assert '<html class="light">' in html_str


def _extract_head_html(html_str: str) -> str:
    match = re.search(r"<head>(.*?)</head>", html_str, re.DOTALL)
    assert match is not None
    return match.group(1)


class TestGenerateHtmlPreloadHints:
    def test_local_runtime_emits_modulepreload_and_fetch_preloads(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            extra_wheel_filenames=["webcompy-0+sha.11223344-py3-none-any.whl"],
            runtime_serving="local",
            runtime_asset_files=(
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.mjs",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ),
        )
        head = _extract_head_html(html_str)
        prefix = f"/_webcompy-assets/{PYODIDE_VERSION}"
        expected_links = [
            f'<link rel="modulepreload" href="{runtime_asset_url("/", "main.js")}">',
            f'<link rel="modulepreload" href="{prefix}/pyodide/pyodide.mjs">',
            f'<link rel="modulepreload" href="{prefix}/pyodide/pyodide.asm.mjs">',
            f'<link rel="preload" href="{prefix}/pyodide/pyodide.asm.wasm" as="fetch" crossorigin="anonymous">',
            f'<link rel="preload" href="{prefix}/pyodide/python_stdlib.zip" as="fetch" crossorigin="anonymous">',
            '<link rel="preload" href="/_webcompy-app-package/webcompy-0+sha.11223344-py3-none-any.whl" as="fetch" crossorigin="anonymous">',
            '<link rel="preload" href="/_webcompy-app-package/test_pkg-0+sha.abcdef12-py3-none-any.whl" as="fetch" crossorigin="anonymous">',
        ]
        for tag in expected_links:
            assert tag in head

    def test_legacy_pyodide_below_0_30_emits_script_preload_for_asm_js(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
            runtime_asset_files=(
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.js",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ),
        )
        head = _extract_head_html(html_str)
        prefix = f"/_webcompy-assets/{PYODIDE_VERSION}"
        assert f'<link rel="preload" href="{prefix}/pyodide/pyodide.asm.js" as="script">' in head
        assert f"{prefix}/pyodide/pyodide.asm.mjs" not in head

    def test_cdn_runtime_emits_main_modulepreload_and_wheel_preload_only(self):
        app = _make_app(base_url="/sub/")
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
            runtime_asset_files=("core-7nKZylPm.js",),
        )
        head = _extract_head_html(html_str)
        assert f'<link rel="modulepreload" href="{runtime_asset_url("/sub/", "main.js")}">' in head
        assert (
            '<link rel="preload" href="/sub/_webcompy-app-package/test_pkg-0+sha.abcdef12-py3-none-any.whl" '
            'as="fetch" crossorigin="anonymous">'
        ) in head
        assert "pyscript.net" not in head
        assert "core-7nKZylPm.js" not in head
        assert "python_stdlib.zip" not in head


class TestGenerateHtmlFilesZipMode:
    def test_bundled_zip_uses_files_without_packages(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            pyodide_package_names=[],
        )
        manifest = _extract_manifest(html_str)
        assert "packages" not in manifest["pyodide"]
        assert manifest["pyodide"]["files"] == {"/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./"}
        assert "sys_path_prepend" not in manifest["app"]

    def test_split_zip_uses_isolated_dirs_and_sys_path_with_profile(self):
        app = _make_app(profile=True)
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            extra_wheel_filenames=["webcompy-0+sha.11223344.zip"],
            pyodide_package_names=[],
        )
        manifest = _extract_manifest(html_str)
        assert "packages" not in manifest["pyodide"]
        assert manifest["pyodide"]["files"] == {
            "/_webcompy-app-package/webcompy-0+sha.11223344.zip": "./_wc_fw",
            "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./_wc_app",
        }
        files_keys = list(manifest["pyodide"]["files"].keys())
        assert files_keys.index("/_webcompy-app-package/webcompy-0+sha.11223344.zip") < files_keys.index(
            "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip"
        )
        assert manifest["app"]["profile"] is True
        assert manifest["app"]["sys_path_prepend"] == ["./_wc_app", "./_wc_fw"]
        assert manifest["app"]["module"] == "test_pkg.app"
        assert manifest["app"]["attr"] == "app"

    def test_zip_filename_with_external_packages_falls_back_to_packages(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            pyodide_package_names=["numpy"],
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert "files" not in pyodide_cfg
        assert "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip" in pyodide_cfg["packages"]
        assert "numpy" in pyodide_cfg["packages"]


class TestGenerateHtmlWorkerConfigs:
    def test_emits_worker_entries_in_manifest_and_keeps_main_preload_isolated(self):
        from bs4 import BeautifulSoup

        app = _make_app(base_url="/sub/")
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            pyodide_package_names=[],
            wasm_local_urls={"numpy": "/sub/_webcompy-assets/packages/numpy.whl"},
            lockfile_url="https://cdn.example/pyodide-lock.json",
            worker_scripts={"chart": "chart-1234abcd.py"},
            worker_packages={"chart": ["numpy", "scipy"], "custom": ["pandas"]},
            worker_dep_archives={
                "chart": "worker_chart_deps-0+sha.99887766.zip",
                "pure": "worker_pure_deps-0+sha.11223344.zip",
            },
            worker_lockfile_url="https://cdn.example/pyodide-lock.json",
        )

        manifest = _extract_manifest(html_str)
        assert "packages" not in manifest["pyodide"]
        assert "lockfile_url" not in manifest["pyodide"]
        assert manifest["pyodide"]["files"] == {"/sub/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./"}

        soup = BeautifulSoup(html_str, "html.parser")
        preload_hrefs = [str(link.get("href", "")) for link in soup.find_all("link", attrs={"rel": "preload"})]
        assert not any("worker_chart_deps" in href or "worker_pure_deps" in href for href in preload_hrefs)
        assert soup.find("meta", attrs={"name": "webcompy-workers"}) is None
        assert soup.find("meta", attrs={"name": "webcompy-worker-configs"}) is None

        assert manifest["workers"]["entries"] == {
            "__webcompy_executor__": {"role": "executor"},
            "chart": {
                "role": "compute",
                "script_url": "/sub/_webcompy-worker/chart-1234abcd.py",
                "config": {
                    "packages": ["/sub/_webcompy-assets/packages/numpy.whl", "scipy"],
                    "lockfile_url": "https://cdn.example/pyodide-lock.json",
                    "files": {"/sub/_webcompy-app-package/worker_chart_deps-0+sha.99887766.zip": "./_wc_worker_deps"},
                },
            },
            "custom": {
                "role": "compute",
                "config": {
                    "packages": ["pandas"],
                },
            },
            "pure": {
                "role": "compute",
                "config": {
                    "files": {"/sub/_webcompy-app-package/worker_pure_deps-0+sha.11223344.zip": "./_wc_worker_deps"},
                },
            },
        }

    def test_omits_empty_worker_config_and_omits_worker_lockfile_when_runtime_local(self):
        app = _make_app()
        empty_html = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            worker_packages={"empty": []},
        )
        empty_entries = _extract_manifest(empty_html)["workers"]["entries"]
        assert empty_entries == {
            "__webcompy_executor__": {"role": "executor"},
            "empty": {"role": "compute"},
        }

        local_rt_html = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            runtime_serving="local",
            runtime_asset_files=["pyodide/pyodide.mjs"],
            wasm_local_urls={"numpy": "/_webcompy-assets/packages/numpy.whl"},
            worker_packages={"chart": ["numpy"]},
            worker_lockfile_url="https://cdn.example/pyodide-lock.json",
        )
        local_entries = _extract_manifest(local_rt_html)["workers"]["entries"]
        assert local_entries == {
            "__webcompy_executor__": {"role": "executor"},
            "chart": {
                "role": "compute",
                "config": {
                    "packages": ["/_webcompy-assets/packages/numpy.whl"],
                },
            },
        }
