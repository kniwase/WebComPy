import json
import re

from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.components._generator import define_component
from webcompy_server import configure_server_context
from webcompy_server._html import PYODIDE_VERSION, generate_html
from webcompy_testing._utils import run_sync


@define_component()
def TestRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({}, "test")


def _make_app(**config_kwargs):
    app = WebComPyApp(
        root_component=TestRoot,
        config=WebComPyAppConfig(**config_kwargs),
    )
    configure_server_context(app)
    return app


def _generate_html(app, **kwargs):
    ctx = app.create_render_context()
    try:
        return run_sync(generate_html(ctx, **kwargs))
    finally:
        ctx.dispose()


def _extract_manifest(html_str: str) -> dict:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


class TestRuntimeLocalHtmlIntegration:
    def test_runtime_local_with_wasm_local(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
            pyodide_package_names=["numpy"],
            wasm_local_urls={"numpy": "/_webcompy-assets/packages/numpy.whl"},
            lockfile_url="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide-lock.json",
        )
        pyodide_cfg = _extract_manifest(html_str)["pyodide"]
        assert pyodide_cfg["index_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/"
        assert pyodide_cfg["lockfile_url"] == f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json"
        assert "/_webcompy-assets/packages/numpy.whl" in pyodide_cfg["packages"]

    def test_no_external_cdn_urls_in_runtime_local_html(self):
        app = _make_app()
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            runtime_serving="local",
        )
        assert "pyscript.net" not in html_str
        assert "cdn.jsdelivr.net/pyodide" not in html_str
