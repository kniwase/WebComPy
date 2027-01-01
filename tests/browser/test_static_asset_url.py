"""Real-browser tests for resolving static asset URLs from #wc-manifest.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""

from __future__ import annotations

import json
from typing import Any, cast


def test_resolve_static_asset_url_reads_wc_manifest_in_browser(app, dom_root) -> None:
    import js

    from webcompy.app import WebComPyApp, WebComPyAppConfig
    from webcompy.components._component import _active_app_context
    from webcompy.resources import resolve_static_asset_url

    existing = js.document.getElementById("wc-manifest")
    previous_text = str(existing.textContent or "") if existing is not None else None
    created = existing is None
    manifest_el = existing
    if manifest_el is None:
        manifest_el = js.document.createElement("script")
        manifest_el.id = "wc-manifest"
        manifest_el.setAttribute("type", "application/json")
        js.document.head.appendChild(manifest_el)

    manifest_el.textContent = json.dumps(
        {
            "static_assets": {
                "styles/site.css": "_webcompy-static/styles/site.1234abcd.css",
            }
        }
    )

    test_app = WebComPyApp(
        root_component=cast("Any", lambda _: None),
        config=WebComPyAppConfig(base_url="/app/"),
    )
    ctx = test_app.create_render_context()
    token = _active_app_context.set(ctx)
    try:
        with ctx.di_scope:
            assert resolve_static_asset_url("/styles/site.css") == "/app/_webcompy-static/styles/site.1234abcd.css"
            assert resolve_static_asset_url("styles/site.css") == "/app/_webcompy-static/styles/site.1234abcd.css"
            assert resolve_static_asset_url("./styles/site.css") == "/app/_webcompy-static/styles/site.1234abcd.css"
            assert resolve_static_asset_url("/app/styles/site.css") == "/app/_webcompy-static/styles/site.1234abcd.css"
            assert (
                resolve_static_asset_url("/styles/site.css?raw=1#top")
                == "/app/_webcompy-static/styles/site.1234abcd.css?raw=1#top"
            )
            assert resolve_static_asset_url("/images/logo.png") == "/app/images/logo.png"
            assert resolve_static_asset_url("https://cdn.example.com/a.css") == "https://cdn.example.com/a.css"
            assert resolve_static_asset_url("//cdn.example.com/a.css") == "//cdn.example.com/a.css"
            assert resolve_static_asset_url("data:text/css,body{}") == "data:text/css,body{}"
            assert resolve_static_asset_url("#section") == "#section"
    finally:
        _active_app_context.reset(token)
        ctx.dispose()
        if created:
            manifest_el.remove()
        elif previous_text is not None:
            manifest_el.textContent = previous_text
