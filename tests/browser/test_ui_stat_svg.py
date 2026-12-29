"""Real-browser SVG namespace tests for Stat sparklines.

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


@pytest.mark.spec("TEST-UIDATA-005")
async def test_stat_sparkline_uses_svg_namespace_on_csr_and_reactive_updates(app, dom_root) -> None:
    import contextlib

    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import Signal
    from webcompy.ui.headless import Stat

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

    reactive_series: Signal[list[int]] = Signal([])

    @define_component("wc-stat-svg-ns-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {},
            html.DIV({"id": "stat-static"}, Stat({"label": "Static", "value": 42, "sparkline": [10, 20, 15]})),
            html.DIV({"id": "stat-reactive"}, Stat({"label": "Reactive", "value": 7, "sparkline": reactive_series})),
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        static_host = dom_root.querySelector("#stat-static")
        static_svg = static_host.querySelector("svg") or None
        static_polyline = static_host.querySelector("polyline") or None
        assert static_svg is not None
        assert static_polyline is not None
        assert str(static_svg.namespaceURI) == "http://www.w3.org/2000/svg"
        assert str(static_polyline.namespaceURI) == "http://www.w3.org/2000/svg"

        reactive_host = dom_root.querySelector("#stat-reactive")
        assert (reactive_host.querySelector("svg") or None) is None

        reactive_series.value = [5, 15, 10]
        await _flush()
        await _wait_until(
            lambda: (reactive_host.querySelector("svg") or None) is not None,
            "reactive sparkline svg mounted",
        )

        reactive_svg = reactive_host.querySelector("svg") or None
        reactive_polyline = reactive_host.querySelector("polyline") or None
        assert reactive_svg is not None
        assert reactive_polyline is not None
        assert str(reactive_svg.namespaceURI) == "http://www.w3.org/2000/svg"
        assert str(reactive_polyline.namespaceURI) == "http://www.w3.org/2000/svg"
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
