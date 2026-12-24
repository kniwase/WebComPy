"""Direct Pyodide browser tests for the HTML expression DSL and unified slots."""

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


@pytest.mark.asyncio
async def test_html_dsl_reactive_cls_style_events_bind_and_ref(app, dom_root) -> None:
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import DomNodeRef
    from webcompy.html import button, div, input_, span
    from webcompy.signal import Signal

    active = Signal(False)
    color = Signal("red")
    text_val = Signal("init")
    node_ref = DomNodeRef()
    clicks: list[str] = []

    def on_toggle(_ev: Any) -> None:
        active.value = not active.value
        color.value = "blue" if active.value else "red"
        clicks.append("clicked")

    @define_component("dsl-browser-widget")
    def DslWidget(context: ComponentContext[None]):
        return div(
            id="dsl-root",
            cls={"box": True, "is-active": active},
            style={"margin_top": 0, "--accent-fg": color},
        )[
            button(id="dsl-btn", on_click=on_toggle)["Toggle"],
            input_(id="dsl-inp", ref=node_ref, bind=text_val),
            span(id="dsl-echo")[text_val],
        ]

    comp: Any = DslWidget()
    comp._parent = _wrap_dom_parent(dom_root)
    comp._node_idx = 0
    await comp._render()

    root = dom_root.querySelector("#dsl-root")
    btn = dom_root.querySelector("#dsl-btn")
    inp = dom_root.querySelector("#dsl-inp")
    assert root is not None and btn is not None and inp is not None
    assert str(root.getAttribute("class")) == "box"
    assert "--accent-fg: red;" in str(root.getAttribute("style"))
    assert node_ref.element is not None

    btn.click()
    assert clicks == ["clicked"]
    assert str(root.getAttribute("class")) == "box is-active"
    assert "--accent-fg: blue;" in str(root.getAttribute("style"))

    text_val.value = "updated"
    assert str(inp.value) == "updated"
    assert str(dom_root.querySelector("#dsl-echo").textContent) == "updated"


@pytest.mark.asyncio
async def test_html_dsl_slots_and_deferred_setup_in_browser(app, dom_root) -> None:
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import switch
    from webcompy.html import div, h2, p, slot, span
    from webcompy.signal import Signal

    setup_calls: list[str] = []
    lazy_calls: list[str] = []
    open_sig = Signal(True)

    @define_component("dsl-browser-modal")
    def DslModal(context: ComponentContext[Any]):
        setup_calls.append("modal")
        return div[
            switch(
                {
                    "case": context.props["open"],
                    "generator": lambda: div(id="modal-body")[
                        context.slots("header"),
                        context.slots("default"),
                    ],
                },
                default=lambda: span(id="modal-closed")["closed"],
            )
        ]

    modal_gen: Any = DslModal

    @define_component("dsl-browser-host")
    def DslHost(context: ComponentContext[None]):
        return modal_gen(open=open_sig)[
            slot("header")[h2["Header"], p["Sub"]],
            slot(lambda: (lazy_calls.append("lazy"), span["lazy-body"])[1]),
        ]

    host: Any = DslHost()
    host._parent = _wrap_dom_parent(dom_root)
    host._node_idx = 0
    await host._render()

    assert setup_calls == ["modal"]
    assert lazy_calls == ["lazy"]
    assert "Header" in str(dom_root.textContent)

    open_sig.value = False
    await asyncio.sleep(0)
    assert dom_root.querySelector("#modal-closed") is not None

    open_sig.value = True
    await asyncio.sleep(0)
    assert "Header" in str(dom_root.textContent)
    assert len(lazy_calls) == 2
