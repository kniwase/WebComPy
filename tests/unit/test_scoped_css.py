from __future__ import annotations

import re
import sys
from typing import Any, cast

import pytest

E2E_DIR = __import__("pathlib").Path(__file__).parent.parent.parent / "e2e" / "core"


@pytest.fixture(autouse=True)
def _add_e2e_path(monkeypatch):
    monkeypatch.setattr(sys, "path", [str(E2E_DIR), *sys.path])


def _import_scoped_style_page():
    from my_app.pages.component_styling import ScopedStylePage, ScopedStylePageStyles

    from webcompy.components._generator import _all_component_generators

    if ScopedStylePage not in _all_component_generators:
        _all_component_generators.append(ScopedStylePage)
    return ScopedStylePage, ScopedStylePageStyles


def _critical_style_text(html_str: str) -> str:
    match = re.search(r'<style data-webcompy-css(?:="")?>(.*?)</style>', html_str, re.DOTALL)
    assert match is not None
    return match.group(1)


class TestScopedCssSSGOutput:
    def test_per_component_style_elements_in_html(self):
        ScopedStylePage, ScopedStylePageStyles = _import_scoped_style_page()

        from webcompy.app import WebComPyApp, WebComPyAppConfig
        from webcompy.router import Router
        from webcompy_testing import render_app_html

        router = Router({"path": "/scoped", "component": ScopedStylePage}, mode="history")
        app = WebComPyApp(
            root_component=cast("Any", ScopedStylePage), router=router, config=WebComPyAppConfig(base_url="/")
        )
        html_str = render_app_html(
            app,
            path="/scoped",
            app_package_name="test",
            dev_mode=False,
            prerender=True,
            wheel_filename="test-0+sha.test-py3-none-any.whl",
        )
        style_text = _critical_style_text(html_str)
        assert "@layer app" in style_text
        assert f".{ScopedStylePageStyles.root}" in style_text
        assert ".styled-text" in style_text
        assert ".media-text" in style_text
        assert "@media (max-width: 768px)" in style_text
        assert "data-webcompy-cid" not in html_str

    def test_hidden_rule_present_in_html(self):
        ScopedStylePage, _ = _import_scoped_style_page()

        from webcompy.app import WebComPyApp, WebComPyAppConfig
        from webcompy.router import Router
        from webcompy_testing import render_app_html

        router = Router({"path": "/scoped", "component": ScopedStylePage}, mode="history")
        app = WebComPyApp(
            root_component=cast("Any", ScopedStylePage), router=router, config=WebComPyAppConfig(base_url="/")
        )
        html_str = render_app_html(
            app,
            path="/scoped",
            app_package_name="test",
            dev_mode=False,
            prerender=True,
            wheel_filename="test-0+sha.test-py3-none-any.whl",
        )
        assert "*[hidden]{display: none;}" in html_str
        assert 'id="webcompy-scoped-styles"' in html_str

    def test_component_default_display_rule_present_in_html(self):
        from my_app.pages.home import HomePage

        from webcompy.app import WebComPyApp, WebComPyAppConfig
        from webcompy.router import Router
        from webcompy_testing import render_app_html

        router = Router({"path": "/", "component": HomePage}, mode="history")
        app = WebComPyApp(root_component=cast("Any", HomePage), router=router, config=WebComPyAppConfig(base_url="/"))
        html_str = render_app_html(
            app,
            path="/",
            app_package_name="test",
            dev_mode=False,
            prerender=True,
            wheel_filename="test-0+sha.test-py3-none-any.whl",
        )
        assert 'id="webcompy-component-defaults"' in html_str
        assert "[webcompy-component] { display: contents; }" in html_str

    def test_component_default_display_rule_follows_index_css_link(self):
        from my_app.pages.home import HomePage

        from webcompy.app import WebComPyApp, WebComPyAppConfig
        from webcompy.router import Router
        from webcompy.ui._styles import ui_style_asset_url
        from webcompy_testing import render_app_html

        router = Router({"path": "/", "component": HomePage}, mode="history")
        app = WebComPyApp(root_component=cast("Any", HomePage), router=router, config=WebComPyAppConfig(base_url="/"))
        html_str = render_app_html(
            app,
            path="/",
            app_package_name="test",
            dev_mode=False,
            prerender=True,
            wheel_filename="test-0+sha.test-py3-none-any.whl",
        )
        link_pos = html_str.find(ui_style_asset_url("/", "index.css"))
        default_pos = html_str.find('id="webcompy-component-defaults"')
        assert link_pos != -1
        assert default_pos != -1
        assert link_pos < default_pos, "Default wrapper rule must follow the index.css layer-order declaration"

    def test_scoped_css_not_present_for_no_style_component(self):
        from my_app.pages.home import HomePage

        from webcompy.app import WebComPyApp, WebComPyAppConfig
        from webcompy.router import Router
        from webcompy_testing import render_app_html

        router = Router({"path": "/", "component": HomePage}, mode="history")
        app = WebComPyApp(root_component=cast("Any", HomePage), router=router, config=WebComPyAppConfig(base_url="/"))
        html_str = render_app_html(
            app,
            path="/",
            app_package_name="test",
            dev_mode=False,
            prerender=True,
            wheel_filename="test-0+sha.test-py3-none-any.whl",
        )
        assert "<style data-webcompy-css" not in html_str
        assert "data-webcompy-cid" not in html_str


class TestHeadElementBrowserPath:
    def _setup(self, monkeypatch):
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.css._collector import CriticalCssCollector
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _CRITICAL_CSS_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        store = ComponentStore()
        collector = CriticalCssCollector()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, store)
        scope.provide(_CRITICAL_CSS_KEY, collector)
        token = _active_di_scope.set(scope)
        return port, collector, HeadElement(HeadPropsStore()), token, _active_di_scope

    @pytest.mark.asyncio
    async def test_hidden_rule_injected_into_head(self, monkeypatch):
        port, _collector, head_element, token, active_scope = self._setup(monkeypatch)
        try:
            await head_element._render()
            head_el = port.query_selector("head")
            assert head_el is not None
            style_el = _find_child_by_id(head_el, "webcompy-scoped-styles")
            assert style_el is not None
            assert "*[hidden]{display: none;}" in (style_el.textContent or "")
            default_el = _find_child_by_id(head_el, "webcompy-component-defaults")
            assert default_el is not None
            assert "[webcompy-component] { display: contents; }" in (default_el.textContent or "")

            await head_element._render()
            head_el = port.query_selector("head")
            defaults = _find_all_children_by_id(head_el, "webcompy-component-defaults")
            assert len(defaults) == 1
        finally:
            active_scope.reset(token)

    @pytest.mark.asyncio
    async def test_critical_styles_injected(self, monkeypatch):
        from webcompy.css import css

        port, collector, head_element, token, active_scope = self._setup(monkeypatch)
        first = css(color="red")
        second = css(color="blue")
        collector.collect_css_class(first)
        collector.collect_css_class(second)
        collector.collect_css_class(first)
        try:
            await head_element._render()
            head_el = port.query_selector("head")
            assert head_el is not None
            style_els = _find_all_children_by_tag_attr(head_el, "style", "data-webcompy-css")
            assert len(style_els) == 1
            content = style_els[0].textContent or ""
            assert "@layer app" in content
            assert f".{first}" in content
            assert f".{second}" in content
            assert content.index(f".{first}") < content.index(f".{second}")
            assert "data-webcompy-cid" not in port.render_html(head_el)
        finally:
            active_scope.reset(token)

    @pytest.mark.asyncio
    async def test_no_style_for_empty_collector(self, monkeypatch):
        port, _collector, head_element, token, active_scope = self._setup(monkeypatch)
        try:
            await head_element._render()
            head_el = port.query_selector("head")
            assert head_el is not None
            assert _find_all_children_by_tag_attr(head_el, "style", "data-webcompy-css") == []
            assert _find_child_by_id(head_el, "webcompy-component-defaults") is not None
        finally:
            active_scope.reset(token)

    @pytest.mark.asyncio
    async def test_reconcile_idempotent_no_duplicates(self, monkeypatch):
        from webcompy.css import css

        port, collector, head_element, token, active_scope = self._setup(monkeypatch)
        collector.collect_css_class(css(color="red"))
        try:
            await head_element._render()
            head_el = port.query_selector("head")
            styles = _find_all_children_by_tag_attr(head_el, "style", "data-webcompy-css")
            assert len(styles) == 1
            initial_count = len(_find_all_children_by_tag(head_el, "style"))
            initial_text = styles[0].textContent

            await head_element._render()
            head_el = port.query_selector("head")
            styles = _find_all_children_by_tag_attr(head_el, "style", "data-webcompy-css")
            assert len(styles) == 1
            assert styles[0].textContent == initial_text
            assert len(_find_all_children_by_tag(head_el, "style")) == initial_count
        finally:
            active_scope.reset(token)

    @pytest.mark.asyncio
    async def test_default_rule_precedes_critical_style(self, monkeypatch):
        from webcompy.css import css

        port, collector, head_element, token, active_scope = self._setup(monkeypatch)
        collector.collect_css_class(css(color="red"))
        try:
            head_el = port.query_selector("head")
            assert head_el is not None
            existing = port.create_element("style")
            existing.setAttribute("data-webcompy-css", "")
            existing.textContent = "@layer app { .preexisting { color: green; } }"
            head_el.appendChild(existing)

            await head_element._render()
            head_el = port.query_selector("head")
            default_idx = _index_of_child_with_id(head_el, "webcompy-component-defaults")
            critical_idx = _index_of_child_with_attr(head_el, "data-webcompy-css", "")
            assert default_idx != -1
            assert critical_idx != -1
            assert default_idx < critical_idx
            assert ".wc-" in (head_el.childNodes[critical_idx].textContent or "")
        finally:
            active_scope.reset(token)

    @pytest.mark.asyncio
    async def test_noop_when_not_browser_main(self, monkeypatch):
        port, _collector, head_element, token, active_scope = self._setup(monkeypatch)
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", False)
        try:
            await head_element._render()
            head_el = port.query_selector("head")
            assert _find_child_by_id(head_el, "webcompy-scoped-styles") is None
            assert _find_child_by_id(head_el, "webcompy-component-defaults") is None
        finally:
            active_scope.reset(token)


class TestFakeBrowserDOMPortExtended:
    def test_query_selector_head(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        result = port.query_selector("head")
        assert result is not None
        assert result.nodeName == "HEAD"

    def test_query_selector_body(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        result = port.query_selector("body")
        assert result is not None
        assert result.nodeName == "BODY"

    def test_query_selector_nonexistent(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        result = port.query_selector("footer")
        assert result is None

    def test_get_element_by_id(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head = port.query_selector("head")
        style = port.create_element("style")
        style.setAttribute("id", "test-id")
        assert head is not None
        head.appendChild(style)

        result = port.get_element_by_id("test-id")
        assert result is not None
        assert result.getAttribute("id") == "test-id"

    def test_get_element_by_id_not_found(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        result = port.get_element_by_id("nonexistent")
        assert result is None

    def test_query_selector_attribute(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head = port.query_selector("head")
        style = port.create_element("style")
        style.setAttribute("data-webcompy-css", "")
        assert head is not None
        head.appendChild(style)

        result = port.query_selector("style[data-webcompy-css]")
        assert result is not None
        assert result.getAttribute("data-webcompy-css") == ""

    def test_append_child_persists(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head = port.query_selector("head")
        el = port.create_element("div")
        assert head is not None
        head.appendChild(el)

        head2 = port.query_selector("head")
        divs = _find_all_children_by_tag(head2, "div")
        assert len(divs) == 1

    def test_inherits_render_html(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        div = port.create_element("div")
        div.setAttribute("class", "test")
        div.textContent = "hello"
        html = port.render_html(div)
        assert '<div class="test">hello</div>' in html

    def test_create_element_returns_fake_dom_node(self):
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        el = port.create_element("span")
        assert el.nodeName == "SPAN"
        assert el.__webcompy_prerendered_node__ is False


def _find_child_by_id(node, element_id):
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName != "#text" and child.getAttribute("id") == element_id:
            return child
    return None


def _index_of_child_with_id(node, element_id):
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName != "#text" and child.getAttribute("id") == element_id:
            return i
    return -1


def _index_of_child_with_attr(node, attr_name, attr_value):
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName != "#text" and child.getAttribute(attr_name) == attr_value:
            return i
    return -1


def _find_all_children_by_id(node, element_id):
    results = []
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName != "#text" and child.getAttribute("id") == element_id:
            results.append(child)
    return results


def _find_all_children_by_tag(node, tag):
    results = []
    tag_upper = tag.upper()
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName == tag_upper:
            results.append(child)
    return results


def _find_all_children_by_tag_attr(node, tag, attr_name):
    results = []
    tag_upper = tag.upper()
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName == tag_upper and child.getAttribute(attr_name) is not None:
            results.append(child)
    return results
