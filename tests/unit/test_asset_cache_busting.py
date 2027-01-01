from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import sys
import types
from typing import Any, ClassVar, cast

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig, resolve_static_asset_url
from webcompy.components._generator import define_component
from webcompy.css import StyleSheet
from webcompy.elements import ClassValue
from webcompy.elements import raw as html
from webcompy.ui._styles import (
    UI_STYLES_CACHE_CONTROL,
    build_ui_style_bundles,
    get_styles_files,
    load_ui_styles_manifest,
    read_ui_style_file,
    ui_style_asset_url,
)
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._css_assets import (
    STATIC_CSS_CACHE_CONTROL,
    build_static_css_assets,
    substitute_static_html_placeholders,
)
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._output import copy_static_files, materialize_build_assets
from webcompy_cli._pwa import precache_entries_for_artifacts
from webcompy_cli._server import create_asgi_app
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_cli.config._pwa_config import ManifestConfig, PWAConfig
from webcompy_server import configure_server_context
from webcompy_testing import create_test_app, render_app_html


def _make_static_app(
    tmp_path: pathlib.Path,
    *,
    pkg_name: str = "sample_css_app",
    base_url: str = "/",
    head_links: list[dict[str, str]] | None = None,
    static_files: dict[str, str] | None = None,
    use_prose_style: bool = True,
) -> tuple[pathlib.Path, WebComPyApp, WebComPyBuildConfig]:
    pkg = tmp_path / pkg_name
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")

    static_dir = pkg / "static"
    static_dir.mkdir(exist_ok=True)
    for rel, content in (static_files or {"styles/site.css": "body { color: #111; }"}).items():
        target = static_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    @define_component()
    def SampleRoot(_):
        return html.DIV({"class": "root"}, resolve_static_asset_url("/styles/site.css"))

    app = WebComPyApp(
        root_component=SampleRoot,
        config=WebComPyAppConfig(base_url=base_url, use_prose_style=use_prose_style),
    )
    if head_links:
        app.set_head({"link": head_links})
    configure_server_context(app)

    mod_path = pkg / "app.py"
    mod_path.write_text("app = None\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}.app", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    cast("Any", mod).app = app
    pkg_mod = types.ModuleType(pkg_name)
    pkg_mod.__path__ = [str(pkg)]
    sys.modules[pkg_name] = pkg_mod
    sys.modules[f"{pkg_name}.app"] = mod

    build_config = WebComPyBuildConfig(app_module=mod, dependencies=[], static_files_dir="static")
    return pkg, app, build_config


class TestUiStyleBundlesAndManifest:
    def test_bundle_expands_all_imports_and_preserves_layer_order(self) -> None:
        bundles = build_ui_style_bundles()
        assert set(bundles) == {"index.css", "prose.css"}

        index_text = bundles["index.css"].decode("utf-8")
        assert "@import url(" not in index_text
        assert index_text.lstrip().startswith("@layer reset, tokens, layout, components, prose, app;")
        layer_positions = [
            index_text.index("@layer tokens {"),
            index_text.index("@layer reset {"),
            index_text.index("@layer layout {"),
            index_text.index("@layer components {"),
        ]
        assert layer_positions[0] < layer_positions[1] < layer_positions[2] < layer_positions[3]
        assert ".prose " not in index_text

        prose_text = bundles["prose.css"].decode("utf-8")
        assert "@import url(" not in prose_text
        assert prose_text.lstrip().startswith("@layer reset, tokens, layout, components, prose, app;")
        assert "@layer prose" in prose_text

    def test_manifest_hashes_are_deterministic_sha256_prefixes(self) -> None:
        manifest = load_ui_styles_manifest()
        assert set(manifest) == {"index.css", "prose.css"}
        bundles = build_ui_style_bundles()
        for logical, hashed in manifest.items():
            expected_digest = hashlib.sha256(bundles[logical]).hexdigest()[:8]
            stem = logical.removesuffix(".css")
            assert hashed == f"{stem}.{expected_digest}.css"
            assert read_ui_style_file(hashed) == bundles[logical]
        with pytest.raises(KeyError):
            read_ui_style_file("index.css")

    def test_bundle_detects_missing_and_circular_imports(self) -> None:
        with pytest.raises(ValueError, match="missing file"):
            build_ui_style_bundles(
                {
                    "index.css": b'@import url("./missing.css");',
                    "prose.css": b"@layer prose {}",
                }
            )
        with pytest.raises(ValueError, match="Circular stylesheet import"):
            build_ui_style_bundles(
                {
                    "index.css": b'@import url("./a.css");',
                    "a.css": b'@import url("./b.css");',
                    "b.css": b'@import url("./a.css");',
                    "prose.css": b"@layer prose {}",
                }
            )

    def test_source_styles_files_remain_intact(self) -> None:
        sources = get_styles_files()
        assert "index.css" in sources
        assert "tokens.css" in sources
        assert "prose.css" in sources


class TestGenerateHtmlHashedCss:
    def test_emits_hashed_ui_and_prose_links_across_base_urls(self) -> None:
        @define_component()
        def CacheTestRoot(_):
            return html.DIV({}, "ok")

        manifest = load_ui_styles_manifest()
        for base_url in ("/", "/myapp/"):
            app = create_test_app(root_component=CacheTestRoot, base_url=base_url)
            html_str = render_app_html(
                app,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.12345678.zip",
            )
            assert f'href="{ui_style_asset_url(base_url, "index.css", manifest=manifest)}"' in html_str
            assert f'href="{ui_style_asset_url(base_url, "prose.css", manifest=manifest)}"' in html_str
            assert "?v=" not in html_str

    def test_use_prose_style_false_omits_prose_link_and_validation(self) -> None:
        @define_component()
        def NoProseRoot(_):
            return html.DIV({}, "ok")

        app = WebComPyApp(
            root_component=NoProseRoot,
            config=WebComPyAppConfig(use_prose_style=False),
        )
        configure_server_context(app)
        manifest = load_ui_styles_manifest()
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.12345678.zip",
        )
        assert f'href="/_webcompy-ui/{manifest["index.css"]}"' in html_str
        assert f'href="/_webcompy-ui/{manifest["prose.css"]}"' not in html_str

        with pytest.raises(TypeError, match="use_prose_style"):
            WebComPyAppConfig(use_prose_style=cast("Any", "yes"))

    def test_scoped_styles_follow_hashed_ui_stylesheets_with_escapable_base_url(self) -> None:
        class RootStyles(StyleSheet):
            root: ClassVar[dict[str, str]] = {"color": "red"}

        @define_component(custom_element_name="styled-cache-root", cls=cast("ClassValue", RootStyles.root))
        def StyledRoot(_):
            return html.DIV({"class": "box"}, "styled")

        manifest = load_ui_styles_manifest()
        app = create_test_app(root_component=StyledRoot, base_url="/a&b/")
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.12345678.zip",
        )
        index_pos = html_str.find(f'href="/a&amp;b/_webcompy-ui/{manifest["index.css"]}"')
        prose_pos = html_str.find(f'href="/a&amp;b/_webcompy-ui/{manifest["prose.css"]}"')
        default_pos = html_str.find('id="webcompy-component-defaults"')
        critical_pos = html_str.find("<style data-webcompy-css")
        assert -1 not in (index_pos, prose_pos, default_pos, critical_pos)
        assert index_pos < prose_pos < default_pos < critical_pos

    def test_rewrites_static_css_links_and_preserves_external_urls_without_query_v(self) -> None:
        @define_component()
        def LinkRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=LinkRoot, base_url="/docs/")
        app.set_head(
            {
                "link": [
                    {"rel": "stylesheet", "href": "/styles/site.css"},
                    {"rel": "stylesheet", "href": "./styles/relative.css"},
                    {"rel": "stylesheet", "href": "/styles/site.css?media=screen#top"},
                    {"rel": "stylesheet", "href": "https://cdn.example.com/styles/site.css"},
                    {"rel": "stylesheet", "href": "//cdn.example.com/styles/site.css"},
                    {"rel": "stylesheet", "href": "data:text/css,body{}"},
                    {"rel": "stylesheet", "href": "/styles/unknown.css"},
                ],
                "script": [({"src": "/js/head.js"}, None)],
            }
        )
        static_manifest = {
            "styles/site.css": "_webcompy-static/styles/site.3333cccc.css",
            "styles/relative.css": "_webcompy-static/styles/relative.4444dddd.css",
        }
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.12345678.zip",
            static_css_manifest=static_manifest,
        )
        assert 'href="/docs/_webcompy-static/styles/site.3333cccc.css"' in html_str
        assert 'href="/docs/_webcompy-static/styles/relative.4444dddd.css"' in html_str
        assert 'href="/docs/_webcompy-static/styles/site.3333cccc.css?media=screen#top"' in html_str
        assert 'href="https://cdn.example.com/styles/site.css"' in html_str
        assert 'href="//cdn.example.com/styles/site.css"' in html_str
        assert 'href="data:text/css,body{}"' in html_str
        assert 'href="/styles/unknown.css"' in html_str
        assert 'src="/js/head.js"' in html_str
        assert "?v=" not in html_str
        assert '"static_assets":' in html_str

    def test_single_file_inlines_bundled_index_and_optional_prose_css(self) -> None:
        @define_component()
        def SingleRoot(_):
            return html.DIV({}, "ok")

        app_with_prose = WebComPyApp(root_component=SingleRoot, config=WebComPyAppConfig(use_prose_style=True))
        configure_server_context(app_with_prose)
        html_with = render_app_html(
            app_with_prose,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.12345678.zip",
            single_file=True,
            app_package_files={"test_pkg-0+sha.12345678.zip": (b"PK\x03\x04", "application/zip")},
        )
        assert "<style data-webcompy-index-css>" in html_with
        assert "<style data-webcompy-prose-css>" in html_with
        assert "@import url(" not in html_with

        app_without_prose = WebComPyApp(root_component=SingleRoot, config=WebComPyAppConfig(use_prose_style=False))
        configure_server_context(app_without_prose)
        html_without = render_app_html(
            app_without_prose,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.12345678.zip",
            single_file=True,
            app_package_files={"test_pkg-0+sha.12345678.zip": (b"PK\x03\x04", "application/zip")},
        )
        assert "<style data-webcompy-index-css>" in html_without
        assert "<style data-webcompy-prose-css>" not in html_without


class TestStaticCssPipeline:
    def test_rewrites_relative_urls_and_preserves_external_data_and_comments(self, tmp_path: pathlib.Path) -> None:
        static_dir = tmp_path / "static"
        (static_dir / "styles").mkdir(parents=True)
        (static_dir / "styles" / "site.css").write_text(
            "/* url(../ignored.png) @import './nope.css'; */\n"
            "@font-face { src: url('../fonts/font.woff2?w=1#a'); }\n"
            ".bg { background: url(data:image/png;base64,AA); }\n"
            ".ext { background: url(https://cdn.example.com/a.png); }\n"
            ".hash { fill: url(#grad); }\n",
            encoding="utf-8",
        )
        files, manifest = build_static_css_assets(
            static_dir,
            base_url="/sub/",
            relative_paths=("styles/site.css",),
        )
        hashed_rel = manifest["styles/site.css"]
        assert hashed_rel.startswith("_webcompy-static/styles/site.")
        assert hashed_rel.endswith(".css")
        content = files[hashed_rel.removeprefix("_webcompy-static/")][0].decode("utf-8")
        assert "/* url(../ignored.png) @import './nope.css'; */" in content
        assert "url('/sub/fonts/font.woff2?w=1#a')" in content
        assert "url(data:image/png;base64,AA)" in content
        assert "url(https://cdn.example.com/a.png)" in content
        assert "url(#grad)" in content

    def test_static_css_import_cascades_hash_and_rejects_cycles(self, tmp_path: pathlib.Path) -> None:
        static_dir = tmp_path / "static"
        (static_dir / "styles").mkdir(parents=True)
        base_file = static_dir / "styles" / "base.css"
        main_file = static_dir / "styles" / "main.css"
        base_file.write_text("body { margin: 0; }", encoding="utf-8")
        main_file.write_text('@import "./base.css";\n.a { color: red; }\n', encoding="utf-8")

        files1, manifest1 = build_static_css_assets(
            static_dir,
            base_url="/",
            relative_paths=("styles/base.css", "styles/main.css"),
        )
        main_css_1 = files1[manifest1["styles/main.css"].removeprefix("_webcompy-static/")][0].decode("utf-8")
        assert f'@import "/{manifest1["styles/base.css"]}"' in main_css_1

        base_file.write_text("body { margin: 4px; }", encoding="utf-8")
        _files2, manifest2 = build_static_css_assets(
            static_dir,
            base_url="/",
            relative_paths=("styles/base.css", "styles/main.css"),
        )
        assert manifest2["styles/base.css"] != manifest1["styles/base.css"]
        assert manifest2["styles/main.css"] != manifest1["styles/main.css"]

        base_file.write_text('@import "./main.css";', encoding="utf-8")
        with pytest.raises(WebComPyCliException, match="Circular static CSS @import"):
            build_static_css_assets(
                static_dir,
                base_url="/",
                relative_paths=("styles/base.css", "styles/main.css"),
            )

    def test_html_placeholder_substitution_and_css_exclusion(self, tmp_path: pathlib.Path) -> None:
        static_dir = tmp_path / "static"
        out_dir = tmp_path / "dist"
        (static_dir / "styles").mkdir(parents=True)
        (static_dir / "styles" / "site.css").write_text("body{}", encoding="utf-8")
        (static_dir / "demo.html").write_text(
            '<link rel="stylesheet" href="__WEBCOMPY_UI_INDEX_CSS__">\n'
            '<link rel="stylesheet" href="__WEBCOMPY_UI_PROSE_CSS__">\n',
            encoding="utf-8",
        )
        copied = copy_static_files(static_dir, out_dir, base_url="/docs/")
        assert copied == ("demo.html",)
        assert not (out_dir / "styles" / "site.css").exists()
        demo_html = (out_dir / "demo.html").read_text(encoding="utf-8")
        manifest = load_ui_styles_manifest()
        assert f"/docs/_webcompy-ui/{manifest['index.css']}" in demo_html
        assert f"/docs/_webcompy-ui/{manifest['prose.css']}" in demo_html
        assert "__WEBCOMPY_UI_" not in demo_html
        assert substitute_static_html_placeholders(b"<p>plain</p>", base_url="/") == b"<p>plain</p>"


class TestServingHeadersAnd404:
    @pytest.mark.parametrize("mode", ["prod", "dev"])
    def test_hashed_css_served_with_expected_headers_and_unhashed_404(
        self,
        tmp_path: pathlib.Path,
        mode: str,
    ) -> None:
        pkg_name = f"serve_css_{mode}"
        _pkg, app, build_config = _make_static_app(
            tmp_path,
            pkg_name=pkg_name,
            head_links=[{"rel": "stylesheet", "href": "/styles/site.css"}],
            static_files={
                "styles/site.css": "body { color: #222; }",
                "demo.html": '<link rel="stylesheet" href="__WEBCOMPY_UI_INDEX_CSS__">',
            },
        )
        try:
            serving = create_asgi_app(app, build_config, mode=cast("Any", mode))
            assert serving.artifacts is not None
            ui_manifest = serving.artifacts.ui_css_manifest or {}
            static_manifest = serving.artifacts.static_css_manifest or {}
            expected_cc = UI_STYLES_CACHE_CONTROL if mode == "prod" else "no-cache, must-revalidate"
            expected_static_cc = STATIC_CSS_CACHE_CONTROL if mode == "prod" else "no-cache, must-revalidate"

            async def _exercise() -> None:
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=serving.asgi),
                    base_url="http://testserver",
                ) as client:
                    page_res = await client.get("/")
                    assert page_res.status_code == 200
                    assert f"/_webcompy-ui/{ui_manifest['index.css']}" in page_res.text
                    assert f"/_webcompy-ui/{ui_manifest['prose.css']}" in page_res.text
                    assert f"/{static_manifest['styles/site.css']}" in page_res.text
                    assert "?v=" not in page_res.text

                    idx_res = await client.get(f"/_webcompy-ui/{ui_manifest['index.css']}")
                    assert idx_res.status_code == 200
                    assert idx_res.headers["cache-control"] == expected_cc
                    assert "@import url(" not in idx_res.text

                    prose_res = await client.get(f"/_webcompy-ui/{ui_manifest['prose.css']}")
                    assert prose_res.status_code == 200
                    assert prose_res.headers["cache-control"] == expected_cc

                    static_css_res = await client.get(f"/{static_manifest['styles/site.css']}")
                    assert static_css_res.status_code == 200
                    assert static_css_res.headers["cache-control"] == expected_static_cc

                    for forbidden in (
                        "/_webcompy-ui/index.css",
                        "/_webcompy-ui/prose.css",
                        "/_webcompy-ui/tokens.css",
                        "/_webcompy-ui/layout.css",
                        "/styles/site.css",
                    ):
                        assert (await client.get(forbidden)).status_code == 404

                    demo_res = await client.get("/demo.html")
                    assert demo_res.status_code == 200
                    assert f"/_webcompy-ui/{ui_manifest['index.css']}" in demo_res.text
                    assert "__WEBCOMPY_UI_" not in demo_res.text

            import asyncio

            asyncio.run(_exercise())
        finally:
            sys.modules.pop(f"{pkg_name}.app", None)
            sys.modules.pop(pkg_name, None)

    def test_materialize_and_pwa_precache_include_hashed_css(self, tmp_path: pathlib.Path) -> None:
        pkg_name = "pwa_css_app"
        pkg, app, build_config = _make_static_app(
            tmp_path,
            pkg_name=pkg_name,
            static_files={"styles/site.css": "body { color: #333; }"},
        )
        try:
            artifacts = resolve_build_artifacts(app, build_config, dev_mode=False)
            out_dir = tmp_path / "dist"
            materialize_build_assets(artifacts, pkg, out_dir)
            ui_manifest = load_ui_styles_manifest()
            assert (out_dir / "_webcompy-ui" / ui_manifest["index.css"]).is_file()
            assert (out_dir / "_webcompy-ui" / ui_manifest["prose.css"]).is_file()
            assert not (out_dir / "_webcompy-ui" / "index.css").exists()
            assert not (out_dir / "_webcompy-ui" / "tokens.css").exists()
            assert artifacts.static_css_manifest is not None
            hashed_static = artifacts.static_css_manifest["styles/site.css"]
            assert (out_dir / hashed_static).is_file()

            pwa = PWAConfig(enabled=True, manifest=ManifestConfig(name="Test"), precache="auto")
            entries = precache_entries_for_artifacts(pwa, artifacts, dist_dir=None)
            assert f"_webcompy-ui/{ui_manifest['index.css']}" in entries
            assert f"_webcompy-ui/{ui_manifest['prose.css']}" in entries
            assert hashed_static in entries
        finally:
            sys.modules.pop(f"{pkg_name}.app", None)
            sys.modules.pop(pkg_name, None)

    def test_css_parser_edge_cases_and_escaping(self, tmp_path: pathlib.Path) -> None:
        static_dir = tmp_path / "static"
        styles_dir = static_dir / "styles"
        styles_dir.mkdir(parents=True)
        (styles_dir / "self.css").write_text(
            ".note::before { content: '@import \"./self.css\";'; }\n"
            ".keep { --custom-url: data-url(foo.png); }\n"
            '@import "../../external.css";\n'
            '.dots { background: url("..logo.png"); }\n',
            encoding="utf-8",
        )
        (styles_dir / "Site.CSS").write_text("body { color: navy; }\n", encoding="utf-8")

        files, manifest = build_static_css_assets(
            static_dir,
            base_url="/app/",
            relative_paths=("styles/self.css", "styles/Site.CSS"),
        )
        self_rel = manifest["styles/self.css"].removeprefix("_webcompy-static/")
        rewritten = files[self_rel][0].decode("utf-8")
        assert "content: '@import \"./self.css\";'" in rewritten
        assert "data-url(foo.png)" in rewritten
        assert '@import "../../external.css";' in rewritten
        assert 'url("/app/styles/..logo.png")' in rewritten
        assert manifest["styles/Site.CSS"].startswith("_webcompy-static/styles/Site.")
        assert manifest["styles/Site.CSS"].endswith(".CSS")

        from webcompy_server._prebuild import _is_safe_static_css_rel

        assert _is_safe_static_css_rel(manifest["styles/Site.CSS"]) is True

        escaped = substitute_static_html_placeholders(
            b'<link rel="stylesheet" href="__WEBCOMPY_UI_INDEX_CSS__">'
            b'<link rel="stylesheet" href="__WEBCOMPY_UI_PROSE_CSS__">',
            base_url="/a&b/",
            ui_css_manifest={"index.css": "index.11111111.css", "prose.css": "prose.22222222.css"},
        )
        assert b'href="/a&amp;b/_webcompy-ui/index.11111111.css"' in escaped
        assert b'href="/a&amp;b/_webcompy-ui/prose.22222222.css"' in escaped
