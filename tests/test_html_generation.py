import json
import re

import pytest

from webcompy.components._generator import define_component
from webcompy_server._html import PYSCRIPT_VERSION, generate_html
from webcompy_testing import create_test_app, render_app_html


@define_component()
def TestRoot(context):
    from webcompy.elements import html

    return html.DIV({}, "test")


def _make_app(**config_kwargs):
    return create_test_app(root_component=TestRoot, **config_kwargs)


def _generate_html(app, **kwargs):
    return render_app_html(app, **kwargs)


def _extract_py_config(html_str: str) -> dict:
    match = re.search(r'config="([^"]+)"', html_str)
    assert match is not None
    return json.loads(match.group(1).replace("&quot;", '"'))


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
        config = _extract_py_config(html_str)
        assert "numpy" in config["packages"]
        assert "matplotlib" in config["packages"]

    def test_no_lockfile_url_by_default(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        config = _extract_py_config(html_str)
        assert "lockFileURL" not in config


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
        config = _extract_py_config(html_str)
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in config["packages"]
        assert "/_webcompy-assets/packages/matplotlib-3.8.4-cp313-cp313-pyodide_2025_0_wasm32.whl" in config["packages"]
        assert "numpy" not in config["packages"]
        assert "matplotlib" not in config["packages"]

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
        config = _extract_py_config(html_str)
        assert "httpx" in config["packages"]
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in config["packages"]

    def test_lockfile_url_cdn(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            lockfile_url="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json",
        )
        config = _extract_py_config(html_str)
        assert config["lockFileURL"] == "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json"

    def test_lockfile_url_local(self):
        app = _make_app()
        expected = f"/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide-lock.json"
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            lockfile_url=expected,
        )
        config = _extract_py_config(html_str)
        assert config["lockFileURL"] == expected

    def test_combined_wasm_local_and_lockfile_url(self):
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
            pyodide_package_names=["numpy"],
            wasm_local_urls=wasm_local_urls,
            lockfile_url="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json",
        )
        config = _extract_py_config(html_str)
        assert "/_webcompy-assets/packages/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl" in config["packages"]
        assert config["lockFileURL"] == "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json"


def _extract_script_src(html_str: str) -> str | None:
    match = re.search(r'<script[^>]+src="([^"]+)"', html_str)
    return match.group(1) if match else None


def _extract_css_href(html_str: str, *, name: str = "core.css") -> str | None:
    matches = re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', html_str)
    matches += re.findall(r'<link[^>]+href="([^"]+)"[^>]+rel="stylesheet"', html_str)
    for href in matches:
        if href.endswith(name):
            return href
    return matches[0] if matches else None


def _extract_framework_ui_css_href(html_str: str) -> str | None:
    return _extract_css_href(html_str, name="index.css")


class TestGenerateHtmlRuntimeLocalServing:
    def test_runtime_local_script_src(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        script_src = _extract_script_src(html_str)
        assert script_src == f"/_webcompy-assets/{PYSCRIPT_VERSION}/core.js"

    def test_runtime_local_css_href(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        css_href = _extract_css_href(html_str)
        assert css_href == f"/_webcompy-assets/{PYSCRIPT_VERSION}/core.css"

    def test_runtime_local_py_config_includes_interpreter_and_lockfile(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        config = _extract_py_config(html_str)
        assert config["interpreter"] == f"/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide.mjs"
        assert config["lockFileURL"] == f"/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide-lock.json"

    def test_runtime_cdn_no_interpreter_no_lockfile(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
        )
        config = _extract_py_config(html_str)
        assert "interpreter" not in config
        assert "lockFileURL" not in config

    def test_runtime_cdn_script_and_css_use_cdn(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
        )
        script_src = _extract_script_src(html_str)
        css_href = _extract_css_href(html_str)
        assert "pyscript.net" in script_src
        assert "pyscript.net" in css_href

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
        config = _extract_py_config(html_str)
        assert config["interpreter"] == f"/myapp/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide.mjs"
        assert config["lockFileURL"] == f"/myapp/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide-lock.json"
        script_src = _extract_script_src(html_str)
        css_href = _extract_css_href(html_str)
        assert script_src == f"/myapp/_webcompy-assets/{PYSCRIPT_VERSION}/core.js"
        assert css_href == f"/myapp/_webcompy-assets/{PYSCRIPT_VERSION}/core.css"

    def test_runtime_local_overrides_lockfile_url(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
            lockfile_url="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json",
        )
        config = _extract_py_config(html_str)
        assert config["lockFileURL"] == f"/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide-lock.json"
        assert config["interpreter"] == f"/_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide.mjs"

    def test_runtime_cdn_wasm_local_lockfile_url(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="cdn",
            lockfile_url="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json",
        )
        config = _extract_py_config(html_str)
        assert "interpreter" not in config
        assert config["lockFileURL"] == "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json"
        script_src = _extract_script_src(html_str)
        assert "pyscript.net" in script_src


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
    def test_local_runtime_emits_modulepreload_chunks_and_fetch_preloads_before_core_js(self):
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
                "core.js",
                "core-7nKZylPm.js",
                "core.css",
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.mjs",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ),
        )
        head = _extract_head_html(html_str)
        prefix = f"/_webcompy-assets/{PYSCRIPT_VERSION}"
        expected_links = [
            f'<link rel="modulepreload" href="{prefix}/core.js">',
            f'<link rel="modulepreload" href="{prefix}/core-7nKZylPm.js">',
            f'<link rel="modulepreload" href="{prefix}/pyodide/pyodide.mjs">',
            f'<link rel="modulepreload" href="{prefix}/pyodide/pyodide.asm.mjs">',
            f'<link rel="preload" href="{prefix}/pyodide/pyodide.asm.wasm" as="fetch" crossorigin="anonymous">',
            f'<link rel="preload" href="{prefix}/pyodide/python_stdlib.zip" as="fetch" crossorigin="anonymous">',
            '<link rel="preload" href="/_webcompy-app-package/webcompy-0+sha.11223344-py3-none-any.whl" as="fetch" crossorigin="anonymous">',
            '<link rel="preload" href="/_webcompy-app-package/test_pkg-0+sha.abcdef12-py3-none-any.whl" as="fetch" crossorigin="anonymous">',
        ]
        core_script = f'<script type="module" src="{prefix}/core.js">'
        core_pos = head.index(core_script)
        for tag in expected_links:
            assert tag in head
            assert head.index(tag) < core_pos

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
                "core.js",
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.js",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ),
        )
        head = _extract_head_html(html_str)
        prefix = f"/_webcompy-assets/{PYSCRIPT_VERSION}"
        assert f'<link rel="preload" href="{prefix}/pyodide/pyodide.asm.js" as="script">' in head
        assert f"{prefix}/pyodide/pyodide.asm.mjs" not in head

    def test_cdn_runtime_emits_safe_preloads_without_hashed_core_chunks(self):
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
        assert f'<link rel="modulepreload" href="https://pyscript.net/releases/{PYSCRIPT_VERSION}/core.js">' in head
        assert (
            '<link rel="preload" href="/sub/_webcompy-app-package/test_pkg-0+sha.abcdef12-py3-none-any.whl" '
            'as="fetch" crossorigin="anonymous">'
        ) in head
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
        config = _extract_py_config(html_str)
        assert "packages" not in config
        assert config["files"] == {"/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./*"}
        assert "sys.path[:0]" not in html_str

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
        config = _extract_py_config(html_str)
        assert "packages" not in config
        assert config["files"] == {
            "/_webcompy-app-package/webcompy-0+sha.11223344.zip": "./_wc_fw/*",
            "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./_wc_app/*",
        }
        files_keys = list(config["files"].keys())
        assert files_keys.index("/_webcompy-app-package/webcompy-0+sha.11223344.zip") < files_keys.index(
            "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip"
        )
        profile_pos = html_str.index("_pyscript_ready = time.perf_counter()")
        sys_path_pos = html_str.index('sys.path[:0] = ["./_wc_app", "./_wc_fw"]')
        import_pos = html_str.index("from test_pkg.app import app")
        assert profile_pos < sys_path_pos < import_pos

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
        config = _extract_py_config(html_str)
        assert "files" not in config
        assert "/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip" in config["packages"]
        assert "numpy" in config["packages"]


class TestGenerateHtmlWorkerConfigs:
    def test_emits_worker_configs_and_keeps_main_zero_micropip_and_preload_isolated(self):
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

        config = _extract_py_config(html_str)
        assert "packages" not in config
        assert "lockFileURL" not in config
        assert config["files"] == {"/sub/_webcompy-app-package/test_pkg-0+sha.abcdef12.zip": "./*"}

        soup = BeautifulSoup(html_str, "html.parser")
        preload_hrefs = [str(link.get("href", "")) for link in soup.find_all("link", attrs={"rel": "preload"})]
        assert not any("worker_chart_deps" in href or "worker_pure_deps" in href for href in preload_hrefs)

        meta = soup.find("meta", attrs={"name": "webcompy-worker-configs"})
        assert meta is not None
        parsed = json.loads(str(meta.get("content", "")))
        assert parsed == {
            "chart": {
                "packages": ["/sub/_webcompy-assets/packages/numpy.whl", "scipy"],
                "lockFileURL": "https://cdn.example/pyodide-lock.json",
                "files": {"/sub/_webcompy-app-package/worker_chart_deps-0+sha.99887766.zip": "./_wc_worker_deps/*"},
            },
            "custom": {
                "packages": ["pandas"],
                "lockFileURL": "https://cdn.example/pyodide-lock.json",
            },
            "pure": {
                "files": {"/sub/_webcompy-app-package/worker_pure_deps-0+sha.11223344.zip": "./_wc_worker_deps/*"},
            },
        }

    def test_omits_meta_when_empty_and_omits_worker_lockfile_when_runtime_local(self):
        from bs4 import BeautifulSoup

        app = _make_app()
        empty_html = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            worker_packages={"empty": []},
        )
        assert 'name="webcompy-worker-configs"' not in empty_html

        local_rt_html = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12.zip",
            runtime_serving="local",
            runtime_asset_files=["core.js", "pyodide/pyodide.mjs"],
            wasm_local_urls={"numpy": "/_webcompy-assets/packages/numpy.whl"},
            worker_packages={"chart": ["numpy"]},
            worker_lockfile_url="https://cdn.example/pyodide-lock.json",
        )
        soup = BeautifulSoup(local_rt_html, "html.parser")
        meta = soup.find("meta", attrs={"name": "webcompy-worker-configs"})
        assert meta is not None
        parsed = json.loads(str(meta.get("content", "")))
        assert parsed == {
            "chart": {
                "packages": ["/_webcompy-assets/packages/numpy.whl"],
            },
        }
