"""Real-browser SVG chart namespace, geometry, and tooltip isolation tests.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest


def _wrap_dom_parent(dom_root: Any) -> Any:
    return type(
        "_DomParent",
        (),
        {
            "_get_node": lambda s: dom_root,
            "_get_belonging_component": lambda s: "",
            "_get_belonging_components": lambda s: (),
            "_re_index_children": lambda s, r: None,
        },
    )()


@pytest.mark.spec("TEST-UICHART-FLOW-001")
async def test_charts_svg_namespace_geometry_tooltip_ids_and_hover_escape_isolation(app, dom_root) -> None:
    import contextlib
    from typing import cast

    import js
    from pyodide.ffi import create_proxy, to_js

    from webcompy.aio import AsyncState
    from webcompy.components import ComponentContext, define_component
    from webcompy.data import QueryResult
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import Signal
    from webcompy.ui.headless import AreaChart, BarChart, LineChart, ScatterChart

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)

    async def _flush() -> None:
        await scheduler.await_pending()
        await asyncio.sleep(0)
        await scheduler.await_pending()

    async def _wait_until(check, description) -> None:
        for _ in range(100):
            if check():
                return
            await _flush()
            await asyncio.sleep(0.01)
        assert check(), description

    async def _refetch() -> None:
        return None

    def _all_nodes(node_list: Any) -> list[Any]:
        return [node_list[i] for i in range(node_list.length)]

    def _host(host_id: str) -> Any:
        host = dom_root.querySelector(f"#{host_id}") or None
        assert host is not None, host_id
        return host

    def _first_marker(host: Any) -> Any:
        for node in _all_nodes(host.querySelectorAll("circle")):
            if str(node.getAttribute("tabindex")) == "0":
                return node
        raise AssertionError("expected a focusable circle marker")

    def _tooltips_in(host: Any) -> list[Any]:
        return _all_nodes(host.querySelectorAll('[role="tooltip"]'))

    rows = [{"x": 1, "v": 10}, {"x": 2, "v": 20}, {"x": 3, "v": 15}]
    query_result = cast("Any", QueryResult)(
        data=Signal(None),
        error=Signal(None),
        state=Signal(AsyncState.LOADING),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        from_cache=Signal(False),
        refetch_fn=_refetch,
    )
    props: Any = {"data": query_result, "x": "x", "y": "v"}
    host_style = "width: 640px; height: 360px;"

    @define_component("wc-charts-svg-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {"id": "wc-charts-overlay"},
            html.DIV({"id": "chart-line", "style": host_style}, LineChart(props)),
            html.DIV({"id": "chart-bar", "style": host_style}, BarChart(props)),
            html.DIV({"id": "chart-area", "style": host_style}, AreaChart(props)),
            html.DIV({"id": "chart-scatter", "style": host_style}, ScatterChart(props)),
            html.DIV({"id": "chart-line-a", "style": host_style}, LineChart(props)),
            html.DIV({"id": "chart-line-b", "style": host_style}, LineChart(props)),
        )

    overlay_escapes: list[str] = []

    def _overlay_keydown(event: Any) -> None:
        if str(event.key) == "Escape":
            overlay_escapes.append("escape")

    overlay_proxy = create_proxy(_overlay_keydown)

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        assert (_host("chart-line").querySelector("svg") or None) is None

        js.document.addEventListener("keydown", overlay_proxy)

        query_result.data.value = rows
        query_result.state.value = AsyncState.SUCCESS
        await _flush()
        await _wait_until(
            lambda: (_host("chart-line").querySelector("svg") or None) is not None,
            "line chart svg ready after QueryResult transition",
        )

        svg_ns = "http://www.w3.org/2000/svg"
        for host_id, tag in (
            ("chart-line", "path"),
            ("chart-bar", "rect"),
            ("chart-area", "path"),
            ("chart-scatter", "circle"),
        ):
            host = _host(host_id)
            svg = host.querySelector("svg") or None
            assert svg is not None, host_id
            assert str(svg.namespaceURI) == svg_ns, host_id
            element = host.querySelector(tag) or None
            assert element is not None, host_id
            assert str(element.namespaceURI) == svg_ns, host_id
            for node in (svg, element):
                rect = node.getBoundingClientRect()
                assert float(rect.width) > 0, host_id
                assert float(rect.height) > 0, host_id

        marker_a = _first_marker(_host("chart-line-a"))
        marker_a.focus()
        await _flush()
        await _wait_until(
            lambda: len(_tooltips_in(_host("chart-line-a"))) == 1,
            "Chart A tooltip opens on focus",
        )
        tooltip_a = _tooltips_in(_host("chart-line-a"))[0]
        id_a = str(tooltip_a.getAttribute("id"))
        assert id_a
        assert str(marker_a.getAttribute("aria-describedby")) == id_a
        assert str(marker_a.getAttribute("data-chart-id")) == id_a

        marker_b = _first_marker(_host("chart-line-b"))
        assert str(marker_b.getAttribute("data-chart-id"))
        assert str(marker_b.getAttribute("data-chart-id")) != id_a
        marker_b.focus()
        await _flush()
        await _wait_until(
            lambda: len(_tooltips_in(_host("chart-line-a"))) == 0 and len(_tooltips_in(_host("chart-line-b"))) == 1,
            "focusing Chart B closes Chart A tooltip",
        )
        assert len(_all_nodes(dom_root.querySelectorAll('[role="tooltip"]'))) == 1
        tooltip_b = _tooltips_in(_host("chart-line-b"))[0]
        id_b = str(tooltip_b.getAttribute("id"))
        assert id_b
        assert id_a != id_b
        assert str(marker_b.getAttribute("aria-describedby")) == id_b
        assert str(marker_b.getAttribute("data-chart-id")) == id_b

        marker_b.blur()
        await _flush()
        await _wait_until(
            lambda: len(_all_nodes(dom_root.querySelectorAll('[role="tooltip"]'))) == 0,
            "tooltips closed after blur",
        )

        host_a = _host("chart-line-a")
        host_b = _host("chart-line-b")
        hover_marker = _first_marker(host_a)
        hover_marker.dispatchEvent(
            js.MouseEvent.new(
                "mouseenter",
                to_js({"bubbles": False, "cancelable": False}, dict_converter=js.Object.fromEntries),
            )
        )
        await _flush()
        await _wait_until(
            lambda: len(_tooltips_in(host_a)) == 1,
            "hover-only tooltip opens",
        )

        _first_marker(host_b).focus()
        await _flush()
        await _wait_until(
            lambda: len(_tooltips_in(host_a)) == 1 and len(_tooltips_in(host_b)) == 1,
            "hover and focus tooltips active simultaneously",
        )
        simultaneous_id_a = str(_tooltips_in(host_a)[0].getAttribute("id"))
        simultaneous_id_b = str(_tooltips_in(host_b)[0].getAttribute("id"))
        assert simultaneous_id_a
        assert simultaneous_id_b
        assert simultaneous_id_a != simultaneous_id_b
        focus_marker_b = _first_marker(host_b)
        assert str(hover_marker.getAttribute("aria-describedby")) == simultaneous_id_a
        assert str(focus_marker_b.getAttribute("aria-describedby")) == simultaneous_id_b
        assert str(hover_marker.getAttribute("data-chart-id")) == simultaneous_id_a
        assert str(focus_marker_b.getAttribute("data-chart-id")) == simultaneous_id_b

        js.document.body.dispatchEvent(
            js.KeyboardEvent.new(
                "keydown",
                to_js(
                    {"key": "Escape", "bubbles": True, "cancelable": True},
                    dict_converter=js.Object.fromEntries,
                ),
            )
        )
        await _flush()
        await _wait_until(
            lambda: len(_tooltips_in(host_a)) == 0 and len(_tooltips_in(host_b)) == 0,
            "Escape dismisses both tooltips",
        )

        assert overlay_escapes == []
        assert (dom_root.querySelector("#wc-charts-overlay") or None) is not None
    finally:
        with contextlib.suppress(Exception):
            js.document.removeEventListener("keydown", overlay_proxy)
        with contextlib.suppress(Exception):
            overlay_proxy.destroy()
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
