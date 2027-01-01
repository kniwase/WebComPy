from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, cast

import pytest

from docs_app.docs_manifest import (
    DOCS_INDEX,
    DOCS_ROOT,
    DOCS_SECTIONS,
    DocsPageEntry,
    DocsSection,
    flatten_pages,
    page_component_ref,
    prev_next,
    route_children,
    route_pages,
    validate_manifest,
)
from webcompy.components import ComponentGenerator
from webcompy.exception import WebComPyException
from webcompy.router import LazyComponentGenerator

DOCS_APP_DIR = Path(__file__).parent.parent.parent / "docs_app"


def _page(overrides: dict) -> DocsPageEntry:
    entry = {
        "label": "Test",
        "path": "/documents/basic/test",
        "source": "documents/test.md",
    }
    entry.update(overrides)
    return cast("DocsPageEntry", entry)


def _section(pages: list[DocsPageEntry], title: str = "Basic Usage") -> DocsSection:
    return {"title": title, "pages": pages}


def _resolved_component(ref: str) -> ComponentGenerator:
    module_path, attr_name = ref.rsplit(":", 1)
    return cast("ComponentGenerator", getattr(importlib.import_module(module_path), attr_name))


pytestmark = pytest.mark.spec("INV-DOCREF-001")


class TestValidateManifest:
    def test_manifest_paths_are_unique(self) -> None:
        validate_manifest(DOCS_SECTIONS)

    def test_entry_with_both_source_and_component_rejected(self) -> None:
        entry = _page({"component": "docs_app.pages.document.test:TestPage"})
        with pytest.raises(WebComPyException, match="exactly one"):
            validate_manifest([_section([entry])])

    def test_entry_with_neither_shall_rejected(self) -> None:
        entry = {"label": "Test", "path": "/documents/basic/test"}
        with pytest.raises(WebComPyException, match="exactly one"):
            validate_manifest(cast("Any", [_section(cast("Any", [entry]))]))

    def test_entry_without_label_rejected(self) -> None:
        entry = _page({})
        del cast("dict[str, Any]", entry)["label"]
        with pytest.raises(WebComPyException, match="must include 'label'"):
            validate_manifest(cast("Any", [_section(cast("Any", [entry]))]))

    def test_entry_without_path_rejected(self) -> None:
        entry = _page({})
        del cast("dict[str, Any]", entry)["path"]
        with pytest.raises(WebComPyException, match="must include 'path'"):
            validate_manifest(cast("Any", [_section(cast("Any", [entry]))]))

    def test_duplicate_paths_rejected(self) -> None:
        sections = [
            _section(
                [
                    _page({}),
                    {
                        "label": "Other",
                        "path": "/documents/basic/test",
                        "component": "docs_app.pages.document.test:TestPage",
                    },
                ]
            )
        ]
        with pytest.raises(WebComPyException, match="Duplicate"):
            validate_manifest(cast("Any", sections))

    def test_path_outside_docs_root_rejected(self) -> None:
        entry = _page({"path": "/outside"})
        with pytest.raises(WebComPyException, match="must be under"):
            validate_manifest([_section([entry])])

    def test_path_equal_to_docs_root_passes_prefix_check(self) -> None:
        entry = _page({"path": DOCS_ROOT})
        with pytest.raises(WebComPyException, match="Duplicate"):
            validate_manifest([_section([entry])])

    def test_page_path_without_category_prefix_rejected(self) -> None:
        entry = _page({"path": "/documents/test"})
        with pytest.raises(WebComPyException, match="category prefix"):
            validate_manifest([_section([entry])])

    def test_unknown_section_title_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="Unknown docs section title"):
            validate_manifest([_section([_page({})], title="Misc")])

    def test_section_category_order_enforced(self) -> None:
        with pytest.raises(WebComPyException, match="category order"):
            validate_manifest(
                [
                    _section([_page({"path": "/documents/advanced/test"})], title="Advanced Usage"),
                    _section([], title="Basic Usage"),
                ]
            )

    def test_section_without_title_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="must include 'title'"):
            validate_manifest(cast("Any", [{"pages": [_page({})]}]))

    def test_empty_section_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="at least one page"):
            validate_manifest([_section([])])

    def test_entry_with_valid_group_accepted(self) -> None:
        validate_manifest([_section([_page({"group": "Rendering & Performance"})])])

    def test_entry_with_empty_group_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="non-empty string"):
            validate_manifest([_section([_page({"group": "   "})])])

    def test_entry_with_non_string_group_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="non-empty string"):
            validate_manifest([_section([_page({"group": 123})])])

    def test_entry_with_invalid_resources_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="resources"):
            validate_manifest([_section([_page({"resources": []})])])
        with pytest.raises(WebComPyException, match="resources"):
            validate_manifest([_section([_page({"resources": ["/abs.md"]})])])
        with pytest.raises(WebComPyException, match="resources"):
            validate_manifest([_section([_page({"resources": "not-a-list"})])])


class TestManifestContent:
    def test_source_files_exist_on_disk(self) -> None:
        for page in flatten_pages():
            if "source" in page:
                resource = DOCS_APP_DIR / page["source"]
                assert resource.is_file(), f"Missing markdown resource: {resource}"

    def test_all_component_references_are_importable(self) -> None:
        for page in route_pages():
            module_path, attr_name = page_component_ref(page).rsplit(":", 1)
            module = importlib.import_module(module_path)
            resolved = getattr(module, attr_name)
            assert isinstance(resolved, ComponentGenerator), f"{page_component_ref(page)} is not a component"

    def test_markdown_source_reference_derived_from_stem(self) -> None:
        for page in flatten_pages():
            if "source" not in page:
                continue
            derived = page_component_ref(page)
            stem = page["source"].rsplit("/", 1)[-1].removesuffix(".md")
            attr = "".join(part.capitalize() for part in stem.split("_")) + "Page"
            assert derived == f"docs_app.pages.document.{stem}:{attr}"

    def test_route_children_match_manifest(self) -> None:
        children = route_children()
        pages = route_pages()
        assert len(children) == len(pages)
        for child, page in zip(children, pages, strict=True):
            expected_path = "" if page["path"] == DOCS_ROOT else page["path"].removeprefix(DOCS_ROOT + "/")
            assert child["path"] == expected_path
            assert isinstance(child["component"], LazyComponentGenerator)
            expected = _resolved_component(page_component_ref(page))
            assert child["component"].custom_element_name == expected.custom_element_name

    def test_route_children_start_with_index_route(self) -> None:
        children = route_children()
        assert children[0]["path"] == ""
        index_ref = DOCS_INDEX.get("component")
        assert isinstance(index_ref, str)
        assert children[0]["component"].custom_element_name == _resolved_component(index_ref).custom_element_name
        assert "resources" not in children[0]

    def test_route_children_declare_existing_markdown_resources(self) -> None:
        children = route_children()
        by_path = {child["path"]: child for child in children}
        assert "resources" not in by_path[""]
        for child in children[1:]:
            resources = child.get("resources")
            assert isinstance(resources, list) and len(resources) >= 1, f"Missing resources on {child['path']}"
            for rel_path in resources:
                assert (DOCS_APP_DIR / rel_path).is_file(), f"Missing declared resource {rel_path} for {child['path']}"

        assert by_path["ui/primitives"]["resources"] == ["documents/ui_primitives.md"]
        assert by_path["ui/layout"]["resources"] == ["documents/ui_layout.md"]
        assert by_path["ui/overlay"]["resources"] == ["documents/overlay.md"]
        assert by_path["ui/disclosure"]["resources"] == ["documents/disclosure.md"]
        assert by_path["ui/inputs"]["resources"] == ["documents/ui_inputs.md"]
        assert by_path["ui/navigation"]["resources"] == ["documents/ui_navigation.md"]
        assert by_path["ui/data"]["resources"] == ["documents/ui_data.md"]
        assert by_path["ui/charts-and-science"]["resources"] == ["documents/ui_charts_and_science.md"]
        assert by_path["ui/media-and-chat"]["resources"] == ["documents/ui_media_and_chat.md"]

    def test_index_excluded_from_nav_and_pager_pages(self) -> None:
        assert DOCS_INDEX["path"] not in [page["path"] for page in flatten_pages()]

    def test_sections_are_categories_in_order(self) -> None:
        assert [section["title"] for section in DOCS_SECTIONS] == [
            "Getting Started",
            "Guides",
            "Basic Usage",
            "UI Components",
            "Advanced Usage",
            "Server & Tooling",
            "Examples",
            "Migration",
            "API Reference",
        ]

    def test_boundary_pages(self) -> None:
        paths = [page["path"] for page in flatten_pages()]
        assert paths[0] == "/documents/getting-started/what-is-webcompy"
        assert paths[-1] == "/documents/api/testing"

    def test_migration_pages_in_order(self) -> None:
        migration = next(section for section in DOCS_SECTIONS if section["title"] == "Migration")
        assert [page["path"] for page in migration["pages"]] == [
            "/documents/migration/from-jinja2-fastapi",
            "/documents/migration/from-streamlit",
            "/documents/migration/compatibility-notes",
        ]
        prev_first, next_first = prev_next("/documents/migration/from-jinja2-fastapi")
        assert prev_first is not None and prev_first["path"] == "/documents/examples/streaming-chat"
        assert next_first is not None and next_first["path"] == "/documents/migration/from-streamlit"
        prev_second, next_second = prev_next("/documents/migration/from-streamlit")
        assert prev_second is not None and prev_second["path"] == "/documents/migration/from-jinja2-fastapi"
        assert next_second is not None and next_second["path"] == "/documents/migration/compatibility-notes"
        prev_third, next_third = prev_next("/documents/migration/compatibility-notes")
        assert prev_third is not None and prev_third["path"] == "/documents/migration/from-streamlit"
        assert next_third is not None and next_third["path"] == "/documents/api/app-and-components"

    def test_api_reference_pages_in_order(self) -> None:
        api = next(section for section in DOCS_SECTIONS if section["title"] == "API Reference")
        assert [page["path"] for page in api["pages"]] == [
            "/documents/api/app-and-components",
            "/documents/api/template-and-markdown",
            "/documents/api/reactivity",
            "/documents/api/elements-and-routing",
            "/documents/api/data",
            "/documents/api/ui",
            "/documents/api/server-and-cli",
            "/documents/api/data-packages",
            "/documents/api/flow",
            "/documents/api/testing",
        ]
        prev_first, next_first = prev_next("/documents/api/app-and-components")
        assert prev_first is not None and prev_first["path"] == "/documents/migration/compatibility-notes"
        assert next_first is not None and next_first["path"] == "/documents/api/template-and-markdown"
        prev_flow, next_flow = prev_next("/documents/api/flow")
        assert prev_flow is not None and prev_flow["path"] == "/documents/api/data-packages"
        assert next_flow is not None and next_flow["path"] == "/documents/api/testing"
        prev_last, next_last = prev_next("/documents/api/testing")
        assert prev_last is not None and prev_last["path"] == "/documents/api/flow"
        assert next_last is None

    def test_examples_pages_in_order(self) -> None:
        examples = next(section for section in DOCS_SECTIONS if section["title"] == "Examples")
        assert [page["path"] for page in examples["pages"]] == [
            "/documents/examples/hello-world",
            "/documents/examples/todo",
            "/documents/examples/forms",
            "/documents/examples/routing",
            "/documents/examples/storage-sync",
            "/documents/examples/transition",
            "/documents/examples/teleport",
            "/documents/examples/i18n-playground",
            "/documents/examples/matplotlib",
            "/documents/examples/http-fetch",
            "/documents/examples/fetch-middleware",
            "/documents/examples/rpc-middleware",
            "/documents/examples/web-workers",
            "/documents/examples/worker-matplotlib",
            "/documents/examples/local-sqlite-analytics",
            "/documents/examples/analytics-workbench",
            "/documents/examples/streaming-chat",
        ]
        prev_first, next_first = prev_next("/documents/examples/hello-world")
        assert prev_first is not None and prev_first["path"] == "/documents/server/deployment-templates"
        assert next_first is not None and next_first["path"] == "/documents/examples/todo"

    def test_server_and_tooling_pages_in_order(self) -> None:
        server = next(section for section in DOCS_SECTIONS if section["title"] == "Server & Tooling")
        assert [page["path"] for page in server["pages"]] == [
            "/documents/server/cli-reference",
            "/documents/server/project-configuration",
            "/documents/server/asgi-integration",
            "/documents/server/serving-modes",
            "/documents/server/testing",
            "/documents/server/database-connections",
            "/documents/server/deployment-templates",
        ]
        prev_cli, next_cli = prev_next("/documents/server/cli-reference")
        assert prev_cli is not None and prev_cli["path"] == "/documents/advanced/local-sqlite-and-sync"
        assert next_cli is not None and next_cli["path"] == "/documents/server/project-configuration"

    def test_realtime_and_rpc_group_order(self) -> None:
        advanced = next(section for section in DOCS_SECTIONS if section["title"] == "Advanced Usage")
        realtime_paths = [page["path"] for page in advanced["pages"] if page.get("group") == "Realtime & RPC"]
        assert realtime_paths == [
            "/documents/advanced/readonly-signal",
            "/documents/advanced/signal-stream",
            "/documents/advanced/event-source",
            "/documents/advanced/websocket",
            "/documents/advanced/typed-realtime",
            "/documents/advanced/rpc-contracts",
            "/documents/advanced/rpc",
            "/documents/advanced/rpc-websocket",
            "/documents/advanced/rpc-streaming",
        ]

    def test_rendering_and_performance_group_order(self) -> None:
        advanced = next(section for section in DOCS_SECTIONS if section["title"] == "Advanced Usage")
        rendering_paths = [page["path"] for page in advanced["pages"] if page.get("group") == "Rendering & Performance"]
        expected_prefix = [
            "/documents/advanced/ssr-and-ssg",
            "/documents/advanced/hydration-and-transfer",
            "/documents/advanced/async-rendering-and-boundaries",
            "/documents/advanced/transition",
            "/documents/advanced/teleport",
            "/documents/advanced/loading-screen",
            "/documents/advanced/styling-deep-dive",
        ]
        assert rendering_paths[: len(expected_prefix)] == expected_prefix
        assert rendering_paths[-2:] == [
            "/documents/advanced/pwa",
            "/documents/advanced/web-workers",
        ]

    def test_architecture_and_integration_group_order(self) -> None:
        advanced = next(section for section in DOCS_SECTIONS if section["title"] == "Advanced Usage")
        integration_paths = [
            page["path"] for page in advanced["pages"] if page.get("group") == "Architecture & Integration"
        ]
        expected_prefix = [
            "/documents/advanced/dependency-injection-deep-dive",
            "/documents/advanced/middleware",
            "/documents/advanced/routing-deep-dive",
            "/documents/advanced/plugins",
            "/documents/advanced/typed-api-deep-dive",
            "/documents/advanced/ui-headless-contract",
            "/documents/advanced/custom-elements",
            "/documents/advanced/persistence-patterns",
        ]
        assert integration_paths[: len(expected_prefix)] == expected_prefix
        assert integration_paths[-1] == "/documents/advanced/i18n"

    def test_data_and_databases_group_order(self) -> None:
        advanced = next(section for section in DOCS_SECTIONS if section["title"] == "Advanced Usage")
        data_paths = [page["path"] for page in advanced["pages"] if page.get("group") == "Data & Databases"]
        assert data_paths == [
            "/documents/advanced/data-contracts-and-cache",
            "/documents/advanced/local-sqlite-and-sync",
        ]

    def test_guides_two_track_groups_and_prev_next_order(self) -> None:
        guides = next(section for section in DOCS_SECTIONS if section["title"] == "Guides")
        declarative_paths = [
            page["path"] for page in guides["pages"] if page.get("group") == "Web App Tutorial (Declarative)"
        ]
        assert declarative_paths == [
            "/documents/guides/todo-app-shell",
            "/documents/guides/todo-components",
            "/documents/guides/todo-navigation",
            "/documents/guides/todo-forms",
            "/documents/guides/todo-remote-data",
            "/documents/guides/todo-deploy",
        ]
        flow_paths = [page["path"] for page in guides["pages"] if page.get("group") == "Data App Tutorial (Flow UI)"]
        assert flow_paths == [
            "/documents/guides/flow-layout-and-metrics",
            "/documents/guides/flow-tables-and-charts",
            "/documents/guides/flow-forms-and-editing",
            "/documents/guides/flow-custom-components-and-deploy",
        ]

        prev_deploy, next_deploy = prev_next("/documents/guides/todo-deploy")
        assert prev_deploy is not None and prev_deploy["path"] == "/documents/guides/todo-remote-data"
        assert next_deploy is not None and next_deploy["path"] == "/documents/guides/flow-layout-and-metrics"

        prev_flow1, next_flow1 = prev_next("/documents/guides/flow-layout-and-metrics")
        assert prev_flow1 is not None and prev_flow1["path"] == "/documents/guides/todo-deploy"
        assert next_flow1 is not None and next_flow1["path"] == "/documents/guides/flow-tables-and-charts"

        prev_flow2, next_flow2 = prev_next("/documents/guides/flow-tables-and-charts")
        assert prev_flow2 is not None and prev_flow2["path"] == "/documents/guides/flow-layout-and-metrics"
        assert next_flow2 is not None and next_flow2["path"] == "/documents/guides/flow-forms-and-editing"

        prev_flow3, next_flow3 = prev_next("/documents/guides/flow-forms-and-editing")
        assert prev_flow3 is not None and prev_flow3["path"] == "/documents/guides/flow-tables-and-charts"
        assert next_flow3 is not None and next_flow3["path"] == "/documents/guides/flow-custom-components-and-deploy"

        prev_flow4, next_flow4 = prev_next("/documents/guides/flow-custom-components-and-deploy")
        assert prev_flow4 is not None and prev_flow4["path"] == "/documents/guides/flow-forms-and-editing"
        assert next_flow4 is not None and next_flow4["path"] == "/documents/basic/components"

    def test_routes_and_prev_next_ignore_groups(self) -> None:
        children = route_children()
        pages = route_pages()
        assert len(children) == len(pages)

        prev_p, next_p = prev_next("/documents/advanced/ssr-and-ssg")
        assert prev_p is not None and prev_p["path"] == "/documents/advanced/rpc-streaming"
        assert next_p is not None and next_p["path"] == "/documents/advanced/hydration-and-transfer"

        prev_pwa, next_pwa = prev_next("/documents/advanced/pwa")
        assert prev_pwa is not None and prev_pwa["path"] == "/documents/advanced/styling-deep-dive"
        assert next_pwa is not None and next_pwa["path"] == "/documents/advanced/web-workers"

        prev_ww, next_ww = prev_next("/documents/advanced/web-workers")
        assert prev_ww is not None and prev_ww["path"] == "/documents/advanced/pwa"
        assert next_ww is not None and next_ww["path"] == "/documents/advanced/dependency-injection-deep-dive"

    def test_sidebar_renders_group_subheaders(self) -> None:
        from bs4 import BeautifulSoup

        from docs_app.app import app
        from webcompy_testing import render_app_html

        html_str = render_app_html(
            app,
            path="/documents",
            app_package_name="docs_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
        )
        soup = BeautifulSoup(html_str, "html.parser")
        group_items = soup.select("li.docs-sidebar-group")
        assert [li.get_text(strip=True) for li in group_items] == [
            "Web App Tutorial (Declarative)",
            "Data App Tutorial (Flow UI)",
            "Realtime & RPC",
            "Rendering & Performance",
            "Architecture & Integration",
            "Data & Databases",
        ]
        assert all(li.get("role") == "presentation" for li in group_items)


class TestPrevNext:
    def _paths(self) -> list[str]:
        return [page["path"] for page in flatten_pages()]

    def test_first_page_has_no_prev(self) -> None:
        prev, next_page = prev_next(self._paths()[0])
        assert prev is None
        assert next_page is not None
        assert next_page["path"] == self._paths()[1]

    def test_middle_page_has_both(self) -> None:
        prev, next_page = prev_next(self._paths()[1])
        assert prev is not None
        assert prev["path"] == self._paths()[0]
        assert next_page is not None
        assert next_page["path"] == self._paths()[2]

    def test_last_page_has_no_next(self) -> None:
        prev, next_page = prev_next(self._paths()[-1])
        assert prev is not None
        assert prev["path"] == self._paths()[-2]
        assert next_page is None

    def test_trailing_slash_normalized(self) -> None:
        path = self._paths()[1]
        prev, next_page = prev_next(path + "/")
        assert prev is not None
        assert prev["path"] == self._paths()[0]
        assert next_page is not None
        assert next_page["path"] == self._paths()[2]

    def test_unknown_path_yields_no_neighbors(self) -> None:
        assert prev_next("/documents") == (None, None)
        assert prev_next("/outside") == (None, None)
