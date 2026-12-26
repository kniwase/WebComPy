from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.router import Router
from webcompy.router._pages import RouterPage, WebComPyRouterException


@define_component()
def PageOne(_ctx):
    return html.DIV({}, "one")


@define_component()
def PageTwo(_ctx):
    return html.DIV({}, "two")


@define_component()
def LayoutComp(_ctx):
    return html.DIV({}, "layout")


def test_router_page_prerender_flat_routes():
    router = Router(
        RouterPage(path="/", component=PageOne),
        RouterPage(path="/static-page", component=PageTwo, prerender=True),
        RouterPage(path="/dynamic-page", component=PageTwo, prerender=False),
        mode="history",
    )
    assert router.get_route_prerender(0) is None
    assert router.get_route_prerender(1) is True
    assert router.get_route_prerender(2) is False


def test_router_page_prerender_nested_inheritance_and_override():
    router = Router(
        RouterPage(
            path="/admin",
            component=LayoutComp,
            prerender=False,
            children=[
                RouterPage(path="", component=PageOne),
                RouterPage(path="/users", component=PageTwo),
                RouterPage(path="/help", component=PageOne, prerender=True),
                RouterPage(
                    path="/settings",
                    component=LayoutComp,
                    prerender=True,
                    children=[
                        RouterPage(path="", component=PageOne),
                        RouterPage(path="/tokens", component=PageTwo, prerender=False),
                    ],
                ),
            ],
        ),
        mode="history",
    )
    paths_and_prerenders = [(router.__chains__[i].full_path, router.get_route_prerender(i)) for i in range(5)]
    assert paths_and_prerenders == [
        ("admin", False),
        ("admin/users", False),
        ("admin/help", True),
        ("admin/settings", True),
        ("admin/settings/tokens", False),
    ]


@pytest.mark.parametrize("bad_value", [1, 0, "static", "true", None, []])
def test_router_page_prerender_rejects_non_bool(bad_value: Any):
    bad_page: Any = {"path": "/bad", "component": PageOne, "prerender": bad_value}
    with pytest.raises(WebComPyRouterException, match="must be a bool"):
        Router(bad_page, mode="history")


def test_router_page_prerender_rejects_invalid_parent_in_nested_route():
    bad_parent: Any = {
        "path": "/parent",
        "component": LayoutComp,
        "prerender": "all",
        "children": [{"path": "", "component": PageOne}],
    }
    with pytest.raises(WebComPyRouterException, match="must be a bool"):
        Router(bad_parent, mode="history")
