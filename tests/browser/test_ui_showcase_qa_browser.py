"""Real-browser regression tests for UI showcase QA bug fixes.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""

from __future__ import annotations

import asyncio
from typing import Any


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


async def _make_flush_and_wait():
    from webcompy.di import inject
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)

    async def _flush() -> None:
        await scheduler.await_pending()
        await asyncio.sleep(0)
        await scheduler.await_pending()

    async def _wait_until(check, description: str) -> None:
        for _ in range(100):
            if check():
                return
            await _flush()
            await asyncio.sleep(0.01)
        assert check(), description

    return _flush, _wait_until


def _node_list(nodes: Any) -> list[Any]:
    return [nodes[i] for i in range(nodes.length)]


async def test_breadcrumb_prevent_default_and_modifier_bypass(app, dom_root) -> None:
    import contextlib

    import js
    from pyodide.ffi import to_js

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component

    _flush, _wait_until = await _make_flush_and_wait()
    navigated: list[str] = []

    @define_component("wc-qa-breadcrumb-page")
    def Page(context: ComponentContext[None]):
        return ui.Breadcrumb(
            {
                "items": [
                    {"label": "Home", "href": "#home"},
                    {"label": "Docs", "href": "#docs"},
                    {"label": "Current"},
                ],
                "on_navigate": navigated.append,
            }
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        links = _node_list(dom_root.querySelectorAll("nav a"))
        assert len(links) == 2

        normal_ev = js.MouseEvent.new(
            "click",
            to_js({"bubbles": True, "cancelable": True}, dict_converter=js.Object.fromEntries),
        )
        links[1].dispatchEvent(normal_ev)
        await _flush()
        assert bool(normal_ev.defaultPrevented) is True
        assert navigated == ["#docs"]

        ctrl_ev = js.MouseEvent.new(
            "click",
            to_js({"bubbles": True, "cancelable": True, "ctrlKey": True}, dict_converter=js.Object.fromEntries),
        )
        links[0].dispatchEvent(ctrl_ev)
        await _flush()
        assert bool(ctrl_ev.defaultPrevented) is False
        assert navigated == ["#docs"]
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()


async def test_treeview_click_selection_disabled_and_toggle(app, dom_root) -> None:
    import contextlib

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component
    from webcompy.signal import Signal

    _flush, _wait_until = await _make_flush_and_wait()
    selected: Signal[str] = Signal("")
    calls: list[str] = []

    @define_component("wc-qa-treeview-page")
    def Page(context: ComponentContext[None]):
        return ui.TreeView(
            {
                "items": [
                    {
                        "id": "docs",
                        "label": "Docs",
                        "children": [
                            {"id": "readme", "label": "Readme"},
                            {"id": "locked", "label": "Locked", "disabled": True},
                        ],
                    }
                ],
                "selected": selected,
                "default_expanded": ["docs"],
                "on_select": calls.append,
            }
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        readme = dom_root.querySelector('[data-node-id="readme"]')
        docs = dom_root.querySelector('[data-node-id="docs"]')
        locked = dom_root.querySelector('[data-node-id="locked"]')
        toggle = docs.querySelector("button")

        readme.click()
        await _flush()
        await _wait_until(lambda: str(readme.getAttribute("aria-selected")) == "true", "readme selected")
        assert selected.value == "readme"
        assert calls == ["readme"]

        locked.click()
        await _flush()
        assert selected.value == "readme"
        assert calls == ["readme"]
        assert str(locked.getAttribute("aria-selected")) == "false"

        toggle.click()
        await _flush()
        await _wait_until(lambda: str(docs.getAttribute("aria-expanded")) == "false", "docs collapsed")
        assert selected.value == "readme"
        assert calls == ["readme"]
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()


async def test_math_and_markdown_signal_live_updates(app, dom_root) -> None:
    import contextlib

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import raw as html
    from webcompy.signal import Signal

    _flush, _wait_until = await _make_flush_and_wait()
    latex_sig: Signal[str] = Signal(r"E = mc^2")
    md_sig: Signal[str] = Signal("# Initial")

    @define_component("wc-qa-science-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {},
            html.DIV({"id": "qa-math"}, ui.Math({"latex": latex_sig, "display": True})),
            html.DIV({"id": "qa-md"}, ui.Markdown({"content": md_sig, "heading_ids": True, "code_blocks": True})),
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        math_root = dom_root.querySelector("#qa-math .webcompy-math")
        assert str(math_root.getAttribute("data-state")) == "rendered"
        latex_sig.value = r"\frac{1}{2"
        await _flush()
        await _wait_until(lambda: str(math_root.getAttribute("data-state")) == "fallback", "math fallback")
        latex_sig.value = r"E = mc^2"
        await _flush()
        await _wait_until(lambda: str(math_root.getAttribute("data-state")) == "rendered", "math recovered")

        md_host = dom_root.querySelector("#qa-md")
        assert md_host.querySelector("h1") is not None
        md_sig.value = "## Updated\n\n- bullet"
        await _flush()
        await _wait_until(lambda: (md_host.querySelector("h2") or None) is not None, "markdown updated")
        assert "Updated" in str(md_host.querySelector("h2").textContent)
        assert "bullet" in str(md_host.textContent)
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()


async def test_appshell_sidebar_collapse_updates_aria_and_layout_width(app, dom_root) -> None:
    import contextlib

    import js

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import raw as html
    from webcompy.signal import Signal

    _flush, _wait_until = await _make_flush_and_wait()
    collapsed: Signal[bool] = Signal(False)
    style_el = js.document.createElement("style")
    style_el.textContent = (
        "@layer reset, tokens, layout, components, prose, app;\n"
        "@layer layout {\n"
        ".webcompy-app-shell { display: grid; grid-template-columns: 16rem 1fr; "
        "grid-template-areas: 'sidebar main'; }\n"
        ".webcompy-app-shell-sidebar { grid-area: sidebar; }\n"
        ".webcompy-app-shell-main { grid-area: main; min-width: 0; }\n"
        ".webcompy-sidebar { width: 16rem; }\n"
        ".webcompy-sidebar[data-state='closed'] { width: 3rem; }\n"
        ".webcompy-app-shell:has(> .webcompy-app-shell-sidebar "
        ".webcompy-sidebar[data-state='closed']:not([data-drawer='true'])) "
        "{ grid-template-columns: 3rem 1fr; }\n"
        "}\n"
    )
    js.document.head.appendChild(style_el)

    @define_component("wc-qa-shell-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {"style": "width: 800px;"},
            ui.AppShell(
                {},
                slots={
                    "sidebar": lambda: ui.Sidebar({"collapsed": collapsed}, slots={"default": lambda: "Nav"}),
                    "main": lambda: html.DIV({}, "Main"),
                },
            ),
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        toggle = dom_root.querySelector(".webcompy-sidebar-toggle")
        sidebar = dom_root.querySelector(".webcompy-sidebar")
        main = dom_root.querySelector(".webcompy-app-shell-main")
        assert str(toggle.getAttribute("aria-expanded")) == "true"
        width_before = float(main.getBoundingClientRect().width)

        toggle.click()
        await _flush()
        await _wait_until(lambda: str(sidebar.getAttribute("data-state")) == "closed", "sidebar closed")
        assert str(toggle.getAttribute("aria-expanded")) == "false"
        width_after = float(main.getBoundingClientRect().width)
        assert width_after > width_before
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
        with contextlib.suppress(Exception):
            style_el.remove()


async def test_combobox_single_select_displays_label_and_reverts(app, dom_root) -> None:
    import contextlib

    import js
    from pyodide.ffi import to_js

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component
    from webcompy.signal import Signal

    _flush, _wait_until = await _make_flush_and_wait()
    value_sig: Signal[str] = Signal("tokyo")

    @define_component("wc-qa-combobox-page")
    def Page(context: ComponentContext[None]):
        return ui.Combobox(
            {
                "options": [
                    {"value": "tokyo", "label": "Tokyo"},
                    {"value": "kyoto", "label": "Kyoto"},
                    {"value": "osaka", "label": "Osaka"},
                ],
                "value": value_sig,
                "aria_label": "City",
            }
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        inp = dom_root.querySelector('[role="combobox"]')
        assert str(inp.value) == "Tokyo"

        inp.click()
        await _flush()
        await _wait_until(lambda: (js.document.querySelector('[role="listbox"]') or None) is not None, "listbox opened")
        assert len(_node_list(js.document.querySelectorAll('[role="option"]'))) == 3

        inp.value = "os"
        inp.dispatchEvent(js.Event.new("input", to_js({"bubbles": True}, dict_converter=js.Object.fromEntries)))
        await _flush()
        await _wait_until(
            lambda: len(_node_list(js.document.querySelectorAll('[role="option"]'))) == 1,
            "options filtered",
        )

        inp.dispatchEvent(
            js.KeyboardEvent.new(
                "keydown",
                to_js({"key": "Escape", "bubbles": True, "cancelable": True}, dict_converter=js.Object.fromEntries),
            )
        )
        await _flush()
        await _wait_until(
            lambda: (js.document.querySelector('[role="listbox"]') or None) is None,
            "listbox closed on Escape",
        )
        assert str(inp.value) == "Tokyo"

        inp.click()
        await _flush()
        await _wait_until(
            lambda: len(_node_list(js.document.querySelectorAll('[role="option"]'))) == 3,
            "all options restored on reopen",
        )
        options = _node_list(js.document.querySelectorAll('[role="option"]'))
        osaka = next(opt for opt in options if str(opt.textContent).strip() == "Osaka")
        osaka.click()
        await _flush()
        await _wait_until(lambda: value_sig.value == "osaka", "osaka selected")
        await _wait_until(lambda: str(inp.value) == "Osaka", "input displays Osaka")
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
