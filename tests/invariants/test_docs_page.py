from __future__ import annotations

import pytest

from docs_app.components.docs_page import _toc_href, examples_page_template

pytestmark = pytest.mark.spec("INV-DOCREF-001")


class TestTocHref:
    def test_preserves_trailing_slash(self) -> None:
        href = _toc_href("/documents/getting-started/installation/", "install-with-uv-recommended")
        assert href == "/documents/getting-started/installation/#install-with-uv-recommended"

    def test_without_trailing_slash(self) -> None:
        href = _toc_href("/documents/getting-started/installation", "install-with-uv-recommended")
        assert href == "/documents/getting-started/installation/#install-with-uv-recommended"

    def test_relative_current_path_normalized(self) -> None:
        href = _toc_href("documents/getting-started/installation", "intro")
        assert href == "/documents/getting-started/installation/#intro"

    def test_root_path(self) -> None:
        assert _toc_href("/", "intro") == "/#intro"


class TestExamplesPageTemplate:
    def _sample_doc(self):
        from webcompy.elements import html
        from webcompy.elements.types._fragment import FragmentElement
        from webcompy.template import HeadingInfo, MarkdownDocument

        content = FragmentElement(
            [
                html.H1({"id": "hello-world"}, "Hello World"),
                html.P({}, "Short lead sentence."),
                html.H2({"id": "what-this-demonstrates"}, "What this demonstrates"),
                html.P({}, "Explanation body."),
            ]
        )
        return MarkdownDocument(
            content=content,
            metadata={"title": "Hello World", "description": "desc"},
            toc=(
                HeadingInfo(level=1, text="Hello World", id="hello-world"),
                HeadingInfo(level=2, text="What this demonstrates", id="what-this-demonstrates"),
            ),
        )

    def test_inserts_demo_between_lead_and_first_h2(self) -> None:
        from webcompy.components import ComponentContext, define_component
        from webcompy_testing import TestRenderer

        doc = self._sample_doc()

        @define_component()
        def ExampleHost(_: ComponentContext[None]):
            return examples_page_template(doc, "/documents/examples/hello-world", demo_app="helloworld")

        with TestRenderer.render(ExampleHost) as result:
            rendered = result.to_html()
            assert "Short lead sentence." in rendered
            assert "demo-display" in rendered
            assert "What this demonstrates" in rendered
            assert rendered.index("Short lead sentence.") < rendered.index("demo-display")
            assert rendered.index("demo-display") < rendered.index("What this demonstrates")
            assert '/documents/examples/hello-world/#what-this-demonstrates"' in rendered
            iframe = result.query_selector("iframe")
            assert iframe is not None
            assert "demo-iframe" in (iframe.getAttribute("class") or "").split()
            assert iframe.getAttribute("data-demo-auto-resize") == "true"

    def test_peer_demo_renders_two_iframes_and_new_tab_link(self) -> None:
        from webcompy.components import ComponentContext, define_component
        from webcompy_testing import TestRenderer

        doc = self._sample_doc()

        @define_component()
        def PeerExampleHost(_: ComponentContext[None]):
            return examples_page_template(
                doc,
                "/documents/examples/storage-sync",
                demo_app="storage_sync",
                demo_title="Storage Sync",
                peer_demo=True,
            )

        with TestRenderer.render(PeerExampleHost) as result:
            rendered = result.to_html()
            iframes = result.query_selector_all("iframe")
            assert len(iframes) == 2
            assert [frame.getAttribute("title") for frame in iframes] == ["Window A", "Window B"]
            assert 'href="/documents/examples/storage-sync"' in rendered
            assert "Open demo in new tab" in rendered


class TestHeadingAnchorsAndTemplatePlacement:
    def test_docs_page_template_normalizes_heading_anchor_hrefs(self) -> None:
        from docs_app.components.docs_page import docs_page_template
        from webcompy.components import ComponentContext, define_component
        from webcompy.elements import html
        from webcompy.elements.types._fragment import FragmentElement
        from webcompy.template import HeadingInfo, MarkdownDocument
        from webcompy_testing import TestRenderer

        content = FragmentElement(
            [
                html.H1({"id": "title"}, "Title"),
                html.H2(
                    {"id": "sub-heading"},
                    "Sub Heading",
                    html.A({"class": "heading-anchor", "href": "#sub-heading"}, "#"),
                ),
            ]
        )
        doc = MarkdownDocument(
            content=content,
            metadata={"title": "Title"},
            toc=(
                HeadingInfo(level=1, text="Title", id="title"),
                HeadingInfo(level=2, text="Sub Heading", id="sub-heading"),
            ),
        )

        @define_component()
        def AnchoredHost(_: ComponentContext[None]):
            return docs_page_template(doc, "/documents/basic/components/")

        with TestRenderer.render(AnchoredHost) as result:
            rendered = result.to_html()
            assert 'href="/documents/basic/components/#sub-heading"' in rendered

    def test_normalize_heading_anchors_skips_codeblock_pre_and_paragraphs(self) -> None:
        from docs_app.components.docs_page import _normalize_heading_anchors
        from webcompy.components import define_component
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di import DIScope
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
        from webcompy.di._scope import _active_di_scope
        from webcompy.elements import html
        from webcompy.elements.types._fragment import FragmentElement

        @define_component()
        def DummyComp(_context):
            return html.A({"class": "heading-anchor", "href": "#inside-comp"}, "#")

        scope = DIScope()
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())
        token = _active_di_scope.set(scope)
        try:
            comp = DummyComp({})
            p_link = html.A({"class": "heading-anchor", "href": "#inside-p"}, "#")
            pre_link = html.A({"class": "heading-anchor", "href": "#inside-pre"}, "#")
            wrapped_heading_anchor = html.A({"class": "heading-anchor", "href": "#nested-in-div"}, "#")
            h2_anchor = html.A({"class": "heading-anchor", "href": "#sub"}, "#")
            root = FragmentElement(
                [
                    html.H1({"id": "top"}, "Top"),
                    html.P({}, p_link),
                    html.PRE({}, pre_link),
                    comp,
                    html.SECTION({}, html.H3({"id": "nested-in-div"}, "Nested", wrapped_heading_anchor)),
                    html.H2({"id": "sub"}, "Sub", h2_anchor),
                ]
            )
            _normalize_heading_anchors(root, "/documents/basic/components/")
            assert h2_anchor._attrs["href"] == "/documents/basic/components/#sub"
            assert wrapped_heading_anchor._attrs["href"] == "/documents/basic/components/#nested-in-div"
            assert p_link._attrs["href"] == "#inside-p"
            assert pre_link._attrs["href"] == "#inside-pre"
            assert comp._children[0]._attrs["href"] == "#inside-comp"  # type: ignore[attr-defined]
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_docs_page_template_before_heading_id_places_extra_before_notes_and_next_steps(self) -> None:
        from docs_app.components.docs_page import docs_page_template
        from webcompy.components import ComponentContext, define_component
        from webcompy.elements import html
        from webcompy.elements.types._fragment import FragmentElement
        from webcompy.template import HeadingInfo, MarkdownDocument
        from webcompy_testing import TestRenderer

        content = FragmentElement(
            [
                html.H1({"id": "overlay"}, "Overlay"),
                html.H2({"id": "live-example"}, "Live example"),
                html.H2({"id": "notes--caveats"}, "Notes & caveats"),
                html.H2({"id": "next-steps"}, "Next steps"),
            ]
        )
        doc = MarkdownDocument(
            content=content,
            metadata={"title": "Overlay"},
            toc=(
                HeadingInfo(level=1, text="Overlay", id="overlay"),
                HeadingInfo(level=2, text="Live example", id="live-example"),
                HeadingInfo(level=2, text="Notes & caveats", id="notes--caveats"),
                HeadingInfo(level=2, text="Next steps", id="next-steps"),
            ),
        )

        @define_component()
        def OrderedHost(_: ComponentContext[None]):
            return docs_page_template(
                doc,
                "/documents/basic/overlay",
                extra_content=html.DIV({"class": "overlay-demo"}, "Demo body"),
                before_heading_id="notes--caveats",
            )

        with TestRenderer.render(OrderedHost) as result:
            rendered = result.to_html()
            assert rendered.index("Live example") < rendered.index("Demo body")
            assert rendered.index("Demo body") < rendered.index("Notes &amp; caveats")
            assert rendered.index("Notes &amp; caveats") < rendered.index("Next steps")

    def test_docs_page_components_do_not_duplicate_docs_page_style(self) -> None:
        from docs_app.pages.document.installation import InstallationPage
        from docs_app.pages.document.overlay import OverlayPage
        from docs_app.pages.document.ui_primitives import UiPrimitivesPage

        assert InstallationPage.scoped_style == ""
        assert UiPrimitivesPage.scoped_style == ""
        assert OverlayPage.scoped_style == ""


class TestDocsSearch:
    def test_search_filters_descriptions_and_headings(self) -> None:
        from docs_app.components.docs_search import _filter_entries

        assert any(entry["path"] == "/documents/basic/routing" for entry in _filter_entries("router"))
        assert any(entry["path"] == "/documents/basic/overlay" for entry in _filter_entries("modal"))
        assert any(entry["path"] == "/documents/basic/disclosure" for entry in _filter_entries("tabs"))
        assert any(entry["path"] == "/documents/api/reactivity" for entry in _filter_entries("use_state"))
        assert len(_filter_entries("signal")) > 2

    def test_search_index_module_matches_generator(self) -> None:
        import scripts.generate_docs_search_index as gen

        assert gen.main(["--check"]) == 0

    def test_search_close_button_uses_svg_icon(self, monkeypatch) -> None:
        import webcompy.elements.types._teleport as _tp
        from docs_app.components.docs_search import DocsSearch
        from webcompy.di import DIScope
        from webcompy.di._keys import _ROUTER_KEY
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
        from webcompy.router import Router, RouterKey
        from webcompy_server.ports._dom import ServerDOMPort
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent
        from webcompy_testing import FakeHistoryPort, TestRenderer, run_sync

        monkeypatch.setattr(_tp, "is_live_client", lambda: True)
        history = FakeHistoryPort()
        scope = DIScope()
        router = Router(history=history)
        scope.provide(HISTORY_PORT_KEY, history)
        scope.provide(RouterKey, router)
        scope.provide(_ROUTER_KEY, router)

        with TestRenderer.render(DocsSearch, parent_scope=scope) as res:
            trigger = res.query_selector("button")
            assert trigger is not None
            trigger.dispatchEvent(VirtualDOMEvent("click"))
            run_sync(res._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())
            assert res.body_node is not None
            body_html = ServerDOMPort().render_html(res.body_node)
            assert 'class="docs-search-close"' in body_html
            assert 'aria-label="Close search"' in body_html
            assert "<svg" in body_html
            assert ">Esc<" not in body_html


class TestDocsRootInlineSkipLinkAndHeaders:
    def test_skip_link_styles_inlined_on_docs_root_and_removed_from_external_css(self) -> None:
        from pathlib import Path

        from docs_app.app import app
        from docs_app.layout import DocsRoot
        from webcompy.components._generator import _all_component_generators
        from webcompy_testing import render_app_html

        assert ".skip-link" in DocsRoot.scoped_style
        assert ".skip-link:focus" in DocsRoot.scoped_style
        assert ".skip-link:focus-visible" in DocsRoot.scoped_style

        components_css = Path("docs_app/static/styles/components.css").read_text(encoding="utf-8")
        assert ".skip-link" not in components_css

        if DocsRoot not in _all_component_generators:
            _all_component_generators.append(DocsRoot)
        html_str = render_app_html(
            app,
            path="/",
            app_package_name="docs_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
        )
        assert f'data-webcompy-cid="{DocsRoot._id}"' in html_str
        assert f".skip-link[webcompy-cid-{DocsRoot._id}]" in html_str

    def test_cloudflare_headers_file_marks_immutable_prefixes(self) -> None:
        from pathlib import Path

        headers_path = Path("docs_app/static/_headers")
        assert headers_path.is_file()
        content = headers_path.read_text(encoding="utf-8")
        assert "/_webcompy-assets/*" in content
        assert "/_webcompy-app-package/*" in content
        assert "/_webcompy-resource/*" in content
        assert content.count("Cache-Control: public, max-age=31536000, immutable") >= 3


class TestDocsSiteLlmsDiscovery:
    def test_shared_footer_renders_once_on_home_and_docs_with_llms_link(self) -> None:
        from bs4 import BeautifulSoup

        from docs_app.app import app
        from webcompy_testing import render_app_html

        for route_path in ("/", "/documents"):
            html_str = render_app_html(
                app,
                path=route_path,
                app_package_name="docs_app",
                dev_mode=False,
                prerender=True,
                wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
            )
            soup = BeautifulSoup(html_str, "html.parser")
            shared_footers = soup.select("footer.footer-strip")
            assert len(shared_footers) == 1
            llms_links = shared_footers[0].select('a[href="/llms.txt"]')
            assert len(llms_links) == 1
            assert llms_links[0].get_text(strip=True) == "llms.txt"

    def test_documents_index_includes_llm_card_and_sequential_headings(self) -> None:
        import itertools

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
        assert "For LLMs & AI Coding Agents" in soup.get_text()
        for href in ("/llms.txt", "/llms-small.txt", "/llms-full.txt"):
            assert soup.select_one(f'.docs-llm-card a[href="{href}"]') is not None
        headings = [int(h.name[1]) for h in soup.select("h1, h2, h3, h4, h5, h6")]
        assert headings and headings[0] == 1
        for prev, curr in itertools.pairwise(headings):
            assert curr <= prev + 1

    def test_head_alternate_link_stays_unhashed_in_prod_ssr(self) -> None:
        from unittest.mock import patch

        from docs_app.app import app
        from docs_app.webcompy_config import config
        from webcompy_cli._build import _compute_asset_hashes
        from webcompy_testing import render_app_html

        asset_hashes, _ = _compute_asset_hashes(config.app_package_path / config.static_files_dir)
        with patch("webcompy_server._html.PYODIDE_VERSION", "314.0.3"):
            html_str = render_app_html(
                app,
                path="/",
                app_package_name="docs_app",
                dev_mode=False,
                prerender=True,
                wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
                asset_hashes=asset_hashes,
            )
        assert (
            '<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">' in html_str
        )
        assert "/llms.txt?v=" not in html_str


class TestDocsRootDevBanner:
    def test_release_build_omits_dev_banner_and_noindex(self, monkeypatch) -> None:
        from bs4 import BeautifulSoup

        from docs_app.app import create_docs_app
        from docs_app.layout import DocsRoot
        from webcompy_testing import render_app_html

        monkeypatch.delenv("WEBCOMPY_DOCS_VARIANT", raising=False)
        release_app = create_docs_app()

        assert ".dev-banner" not in DocsRoot.scoped_style
        html_str = render_app_html(
            release_app,
            path="/",
            app_package_name="docs_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
        )
        assert "dev-banner" not in html_str
        soup = BeautifulSoup(html_str, "html.parser")
        assert soup.select_one('meta[name="robots"]') is None
        assert soup.select_one('meta[name="google-site-verification"]') is not None

    def test_dev_variant_renders_banner_after_skip_link_and_sets_noindex(self, monkeypatch) -> None:
        from bs4 import BeautifulSoup

        from docs_app.app import create_docs_app
        from webcompy_testing import render_app_html

        monkeypatch.setenv("WEBCOMPY_DOCS_VARIANT", "dev")
        dev_app = create_docs_app()
        html_str = render_app_html(
            dev_app,
            path="/",
            app_package_name="docs_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="docs_app-0+sha.12345678-py3-none-any.whl",
        )

        soup = BeautifulSoup(html_str, "html.parser")
        robots = soup.select_one('meta[name="robots"]')
        assert robots is not None
        assert robots.get("content") == "noindex, nofollow"
        assert soup.select_one('meta[name="google-site-verification"]') is None

        banner = soup.select_one('div.dev-banner[role="note"]')
        assert banner is not None
        link = banner.select_one('a[href="https://webcompy.net"]')
        assert link is not None
        assert "--color-accent" not in str(link.get("style", ""))

        skip_pos = html_str.index('class="skip-link"')
        banner_pos = html_str.index('class="dev-banner"')
        nav_pos = html_str.index("<nav")
        assert skip_pos < banner_pos < nav_pos
