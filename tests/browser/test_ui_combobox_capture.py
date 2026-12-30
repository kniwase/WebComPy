"""Real-browser capture-phase Combobox outside interaction tests.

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


@pytest.mark.spec("TEST-UIADV-FLOW-001")
async def test_combobox_capture_phase_outside_click_closes_listbox(app, dom_root) -> None:
    import contextlib

    import js

    import webcompy.ui as ui
    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import Signal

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

    def _listboxes() -> list[Any]:
        nodes = js.document.querySelectorAll('[role="listbox"]')
        return [nodes[i] for i in range(nodes.length)]

    def _comboboxes() -> list[Any]:
        nodes = dom_root.querySelectorAll('[role="combobox"]')
        return [nodes[i] for i in range(nodes.length)]

    def _is_under(node: Any, ancestor: Any) -> bool:
        if node is None or ancestor is None:
            return False
        contains = getattr(ancestor, "contains", None)
        if callable(contains):
            return bool(contains(node))
        current = getattr(node, "parentNode", None)
        while current is not None:
            if current == ancestor:
                return True
            current = getattr(current, "parentNode", None)
        return False

    open_sig = Signal(False)
    value_sig = Signal("")
    closes: list[str] = []
    sibling_clicks: list[str] = []

    def _on_close() -> None:
        closes.append("close")
        open_sig.value = False

    def _on_open_change(value: bool) -> None:
        open_sig.value = bool(value)

    @define_component("wc-combobox-capture-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {},
            ui.Combobox(
                {
                    "options": [
                        {"value": "apple", "label": "Apple"},
                        {"value": "banana", "label": "Banana"},
                        {"value": "cherry", "label": "Cherry"},
                    ],
                    "value": value_sig,
                    "open": open_sig,
                    "on_close": _on_close,
                    "on_open_change": _on_open_change,
                    "aria_label": "Fruit",
                }
            ),
            html.BUTTON(
                {
                    "type": "button",
                    "id": "wc-combobox-sibling",
                    html.event("click"): lambda _event: sibling_clicks.append("click"),
                },
                "Sibling",
            ),
        )

    comp: Any = None
    outside: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        sibling = dom_root.querySelector("#wc-combobox-sibling")
        assert sibling is not None

        outside = js.document.createElement("div")
        outside.setAttribute("id", "wc-combobox-capture-outside")
        js.document.body.appendChild(outside)

        combos = _comboboxes()
        assert len(combos) == 1
        assert str(combos[0].getAttribute("aria-expanded")) == "false"
        assert bool(combos[0].hasAttribute("aria-controls")) is False
        assert len(_listboxes()) == 0

        open_sig.value = True
        await _flush()
        await _wait_until(lambda: len(_listboxes()) == 1, "combobox listbox opens")

        listbox = _listboxes()[0]
        assert _is_under(listbox, js.document.body)
        assert not _is_under(listbox, dom_root)
        combos = _comboboxes()
        assert str(combos[0].getAttribute("aria-expanded")) == "true"
        assert bool(combos[0].hasAttribute("aria-controls")) is True
        assert str(combos[0].getAttribute("aria-controls")) == str(listbox.getAttribute("id"))

        outside.click()
        await _flush()
        await _wait_until(lambda: len(_listboxes()) == 0, "combobox listbox closes on outside click")
        await _flush()
        assert closes == ["close"]
        assert open_sig.value is False
        combos = _comboboxes()
        assert str(combos[0].getAttribute("aria-expanded")) == "false"
        assert bool(combos[0].hasAttribute("aria-controls")) is False

        sibling_clicks.clear()
        sibling_button = dom_root.querySelector("#wc-combobox-sibling")
        assert sibling_button is not None
        sibling_button.click()
        await _flush()
        assert sibling_clicks == ["click"]
        assert len(_listboxes()) == 0
        assert closes == ["close"]
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
        if outside is not None:
            with contextlib.suppress(Exception):
                if outside.parentNode:
                    outside.remove()
