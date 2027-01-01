from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

from docs_app._llms import (
    OPTIONAL_SECTIONS,
    SMALL_SECTIONS,
    build_llms_static_routes,
    collect_llms_pages,
    render_llms_full_txt,
    render_llms_small_txt,
    render_llms_txt,
    render_page_markdown,
)
from docs_app.docs_manifest import DOCS_SECTIONS
from scripts.check_llms_docs import main as check_llms_main

pytestmark = pytest.mark.spec("INV-DOCREF-003")


class TestLlmsGeneration:
    def test_collects_all_manifest_pages_and_demos(self) -> None:
        pages = collect_llms_pages()
        expected_count = sum(len(section["pages"]) for section in DOCS_SECTIONS)
        assert len(pages) == expected_count == 106
        demos = [page for page in pages if page.demo_rel is not None]
        assert len(demos) == 30

    def test_rendered_outputs_strip_markers_and_inline_demos(self) -> None:
        ui_md = render_page_markdown("/documents/ui/primitives")
        assert ui_md.startswith("# UI Primitives")

        hello_md = render_page_markdown("/documents/examples/hello-world")
        assert "## Complete demo source" in hello_md
        assert "```python\n" in hello_md
        assert "HelloWorld" in hello_md

        sqlite_md = render_page_markdown("/documents/examples/local-sqlite-analytics")
        assert "## Complete demo source" in sqlite_md
        assert "SqliteWorkerConnection" in sqlite_md
        assert "LocalSqliteAnalyticsDemo" in sqlite_md

        flow_md = render_page_markdown("/documents/basic/flow-ui")
        assert "## Complete demo source" in flow_md
        assert "FlowQuickDemo" in flow_md

        flow_step1_md = render_page_markdown("/documents/guides/flow-layout-and-metrics")
        assert "## Complete demo source" in flow_step1_md
        assert "ExperimentStep1App" in flow_step1_md

        api_md = render_page_markdown("/documents/api/app-and-components")
        assert "<!-- author:" not in api_md
        assert "<!-- generated:" not in api_md

    def test_llms_txt_tiers_cover_expected_sections(self) -> None:
        llms_txt = render_llms_txt()
        llms_small = render_llms_small_txt()
        llms_full = render_llms_full_txt()

        assert llms_txt.startswith("# WebComPy\n")
        assert "## Optional\n" in llms_txt
        for section in DOCS_SECTIONS:
            heading = f"## {section['title']}"
            if section["title"] in OPTIONAL_SECTIONS:
                assert heading not in llms_txt
            else:
                assert heading in llms_txt

        for page in collect_llms_pages():
            url = f"https://webcompy.net{page.md_url_path}"
            assert url in llms_txt
            assert url in llms_full
            if page.section in SMALL_SECTIONS:
                assert f"Source: {url}" in llms_small
            else:
                assert f"Source: {url}" not in llms_small
                assert url in llms_small

    def test_check_llms_docs_script_passes(self) -> None:
        assert check_llms_main() == 0

    def test_validate_preamble_checks_per_module_exports_for_code_block(self) -> None:
        from scripts.check_llms_docs import _validate_preamble

        bad_preamble = (
            "# WebComPy\n\n"
            "> Summary\n\n"
            "**Essential API cheat sheet**\n\n"
            "| Area | Module | Core Public Symbols | Purpose |\n"
            "|---|---|---|---|\n"
            "| UI | `webcompy.ui` | `CodeBlock`, `Input` | UI |\n"
        )
        errors: list[str] = []
        _validate_preamble(bad_preamble, errors)
        assert any("CodeBlock" in err and "webcompy.ui" in err for err in errors)

    def test_validate_preamble_ignores_headings_inside_fenced_code_blocks(self) -> None:
        from scripts.check_llms_docs import _validate_preamble

        good_preamble = (
            "# WebComPy\n\n"
            "> Summary\n\n"
            "```python\n"
            "# Python comment inside fence\n"
            "## Double hash comment inside fence\n"
            "```\n\n"
            "**Essential API cheat sheet**\n\n"
            "| Area | Module | Core Public Symbols | Purpose |\n"
            "|---|---|---|---|\n"
            "| App | `webcompy.app` | `WebComPyApp` | App |\n"
        )
        errors: list[str] = []
        _validate_preamble(good_preamble, errors)
        assert errors == []

        bad_preamble = good_preamble + "\n## Disallowed heading outside fence\n"
        bad_errors: list[str] = []
        _validate_preamble(bad_preamble, bad_errors)
        assert any("headings" in err for err in bad_errors)


class TestDocsAppLlmsWiring:
    def test_docs_app_config_excludes_llms_preamble_from_resources(self) -> None:
        from docs_app.webcompy_config import config

        assert config.resource_exclude is not None
        assert "llms_preamble.md" in config.resource_exclude
        assert "static/**" in config.resource_exclude
        assert "dist/**" in config.resource_exclude
        assert Path(config.app_package_path, "llms_preamble.md").is_file()
        assert Path(config.app_package_path, "documents/what_is_webcompy.md").is_file()
        assert "documents/what_is_webcompy.md" not in config.resource_exclude

    @pytest.mark.asyncio
    async def test_docs_app_asgi_serves_llms_and_mirrored_md_without_redirects(self) -> None:
        from docs_app.app import app
        from docs_app.webcompy_config import config
        from webcompy_cli import create_asgi_app
        from webcompy_server import configure_server_context

        routes = build_llms_static_routes()
        assert len(routes) == 3 + 106

        fake_artifacts = SimpleNamespace(
            app_version="test-version",
            wheel_filename="docs_app.whl",
            fw_wheel_filename="",
            extra_wheel_filenames=None,
            pyodide_package_names=[],
            wasm_local_urls=None,
            lockfile_url=None,
            runtime_serving="cdn",
            app_package_files={"docs_app.whl": (b"x", "application/zip")},
            wasm_asset_files=None,
            runtime_asset_files=None,
            resource_allow_list=frozenset(),
            resource_version=None,
            asset_hashes=None,
            framework_ui_index_css=None,
            worker_script_files=None,
            worker_script_map=None,
            worker_packages=None,
            worker_dep_archives=None,
            worker_fw_archives=None,
            worker_lockfile_url=None,
            dist_dir=None,
            dev_mode=False,
            cdn_temp_dir_obj=None,
        )
        prev_dev = config.server.dev
        try:
            with (
                patch("webcompy_cli._server.resolve_build_artifacts", return_value=fake_artifacts),
                patch("webcompy_cli._server.get_static_files", return_value=()),
            ):
                configure_server_context(app)
                serving = create_asgi_app(app, config, mode="prod")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=serving.asgi),
                base_url="http://test",
                follow_redirects=False,
            ) as client:
                for path in ("/llms.txt", "/llms-small.txt", "/llms-full.txt"):
                    resp = await client.get(path)
                    assert resp.status_code == 200
                    assert resp.headers["content-type"] == "text/plain; charset=utf-8"
                    assert resp.text.startswith("# WebComPy\n")

                for md_path in (
                    "/documents/getting-started/what-is-webcompy.md",
                    "/documents/ui/primitives.md",
                    "/documents/advanced/data-contracts-and-cache.md",
                    "/documents/server/database-connections.md",
                    "/documents/examples/hello-world.md",
                    "/documents/examples/local-sqlite-analytics.md",
                    "/documents/api/app-and-components.md",
                    "/documents/api/data-packages.md",
                ):
                    resp = await client.get(md_path)
                    assert resp.status_code == 200
                    assert resp.headers["content-type"] == "text/markdown; charset=utf-8"
        finally:
            config.server.dev = prev_dev

        assert Path("docs_app/llms_preamble.md").is_file()
