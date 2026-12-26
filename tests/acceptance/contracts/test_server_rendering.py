from __future__ import annotations

import pytest

from webcompy.components import define_component
from webcompy.signal import ReactiveList, Signal
from webcompy_testing import create_test_app, render_app_html


@define_component()
def AttrTestRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({"class": "container", "id": "main", "data-value": "42"}, "hello")


@define_component()
def EventTestRoot(context):
    from webcompy.elements import raw as html

    return html.BUTTON({"@click": lambda e: None}, "click me")


@define_component()
def ConditionalTestRoot(context):
    from webcompy.elements import raw as html

    show = Signal(True)
    return html.DIV(
        {},
        html.DIV({"data-branch": "true"}) if show.value else html.DIV({"data-branch": "false"}),
    )


@define_component()
def ListTestRoot(context):
    from webcompy.elements import raw as html

    items = ReactiveList(["a", "b", "c"])
    return html.UL(
        {},
        *(html.LI({}, item) for item in items),
    )


@define_component()
def NestedTestRoot(context):
    from webcompy.elements import raw as html

    return html.SECTION(
        {},
        html.H1({}, "title"),
        html.DIV(
            {"class": "content"},
            html.P({}, "paragraph 1"),
            html.P({}, "paragraph 2"),
        ),
    )


def _generate(root, **kwargs):
    app = create_test_app(root_component=root)
    return render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        **kwargs,
    )


class TestServerRenderingAttributes:
    @pytest.mark.spec("TEST-SSG-001")
    def test_multiple_attributes_rendered(self):
        html_str = _generate(AttrTestRoot)
        assert 'class="container"' in html_str
        assert 'id="main"' in html_str
        assert 'data-value="42"' in html_str

    @pytest.mark.spec("TEST-SSG-001")
    def test_text_content_rendered(self):
        html_str = _generate(AttrTestRoot)
        assert "hello" in html_str


class TestServerRenderingEventHandlers:
    @pytest.mark.spec("TEST-SSG-002")
    def test_button_with_event_handler(self):
        html_str = _generate(EventTestRoot)
        assert "<button" in html_str
        assert "click me" in html_str


class TestServerRenderingConditional:
    @pytest.mark.spec("TEST-SSG-006")
    def test_conditional_true_branch(self):
        html_str = _generate(ConditionalTestRoot)
        assert 'data-branch="true"' in html_str


class TestServerRenderingList:
    @pytest.mark.spec("TEST-SSG-001")
    def test_list_items_rendered(self):
        html_str = _generate(ListTestRoot)
        assert "<ul" in html_str
        assert "<li" in html_str
        assert ">a<" in html_str
        assert ">b<" in html_str
        assert ">c<" in html_str


class TestServerRenderingNested:
    @pytest.mark.spec("TEST-SSG-001")
    def test_nested_structure(self):
        html_str = _generate(NestedTestRoot)
        assert "<section" in html_str
        assert "<h1" in html_str
        assert ">title<" in html_str
        assert 'class="content"' in html_str
        assert ">paragraph 1<" in html_str
        assert ">paragraph 2<" in html_str
