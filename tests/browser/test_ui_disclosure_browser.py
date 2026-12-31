"""Real-browser Tabs keyboard navigation tests.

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


@pytest.mark.spec("TEST-UIDISC-FLOW-001")
async def test_tabs_browser_arrow_home_end_navigation(app, dom_root) -> None:
    import contextlib

    import js
    from pyodide.ffi import to_js

    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import use_state
    from webcompy.ui import Tabs
    from webcompy.ui.headless._tabs import TabItem

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)

    async def _flush() -> None:
        await scheduler.await_pending()
        await asyncio.sleep(0)
        await scheduler.await_pending()

    def _all_nodes(node_list: Any) -> list[Any]:
        return [node_list[i] for i in range(node_list.length)]

    def _key_event(key: str) -> Any:
        return js.KeyboardEvent.new(
            "keydown",
            to_js(
                {"key": key, "bubbles": True, "cancelable": True},
                dict_converter=js.Object.fromEntries,
            ),
        )

    def _make_tabs() -> list[TabItem]:
        return [
            {"key": "a", "label": "Profile", "content": lambda: html.P({}, "Profile panel")},
            {"key": "b", "label": "Settings", "content": lambda: html.P({}, "Settings panel")},
            {"key": "c", "label": "Advanced", "content": lambda: html.P({}, "Advanced panel")},
        ]

    @define_component("wc-tabs-flow-page")
    def Page(context: ComponentContext[None]):
        active_tab = use_state(lambda: "a")
        return html.DIV(
            {"id": "wc-tabs-page"},
            Tabs(
                {
                    "tabs": _make_tabs(),
                    "active": active_tab,
                    "on_select": lambda key: setattr(active_tab, "value", key),
                }
            ),
            Tabs({"tabs": _make_tabs()}),
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        tablists = _all_nodes(dom_root.querySelectorAll('[role="tablist"]'))
        assert len(tablists) == 2

        for tablist in tablists:
            tabs = _all_nodes(tablist.querySelectorAll('[role="tab"]'))
            assert len(tabs) == 3
            panel_ids = [str(tab.getAttribute("aria-controls")) for tab in tabs]
            panels = [js.document.getElementById(pid) for pid in panel_ids]
            assert all(panel is not None for panel in panels)

            def _assert_active(
                expected_idx: int,
                cur_tabs: list[Any] = tabs,
                cur_panels: list[Any] = panels,
            ) -> None:
                for idx, (tab, panel) in enumerate(zip(cur_tabs, cur_panels, strict=True)):
                    is_active = idx == expected_idx
                    assert str(tab.getAttribute("aria-selected")) == ("true" if is_active else "false")
                    assert str(tab.getAttribute("tabindex")) == ("0" if is_active else "-1")
                    assert panel.hidden is (not is_active)
                assert js.document.activeElement == cur_tabs[expected_idx]

            tabs[0].focus()
            await _flush()
            assert js.document.activeElement == tabs[0]

            tabs[0].dispatchEvent(_key_event("ArrowRight"))
            await _flush()
            _assert_active(1)

            tabs[1].dispatchEvent(_key_event("ArrowRight"))
            await _flush()
            _assert_active(2)

            tabs[2].dispatchEvent(_key_event("ArrowRight"))
            await _flush()
            _assert_active(0)

            tabs[0].dispatchEvent(_key_event("ArrowLeft"))
            await _flush()
            _assert_active(2)

            tabs[2].dispatchEvent(_key_event("Home"))
            await _flush()
            _assert_active(0)

            tabs[0].dispatchEvent(_key_event("End"))
            await _flush()
            _assert_active(2)
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
