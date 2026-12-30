"""Real-browser MenuButton capture, containment, Escape, and keyboard tests.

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


@pytest.mark.spec("TEST-UIEDIT-FLOW-001")
async def test_menu_button_browser_capture_nested_click_escape_handoff_and_keyboard(app, dom_root) -> None:
    import contextlib

    import js
    from pyodide.ffi import create_proxy, to_js

    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.ui.headless import MenuButton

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

    def _all_nodes(node_list: Any) -> list[Any]:
        return [node_list[i] for i in range(node_list.length)]

    def _triggers() -> list[Any]:
        return [node for node in _all_nodes(js.document.querySelectorAll('button[aria-haspopup="menu"]'))]

    def _trigger_by_label(label: str) -> Any:
        for node in _triggers():
            if str(node.textContent).strip() == label:
                return node
        raise AssertionError(f"expected a trigger labelled {label!r}")

    def _open_menus() -> list[Any]:
        return [
            node
            for node in _all_nodes(js.document.querySelectorAll('[role="menu"]'))
            if str(node.getAttribute("data-state")) == "open"
        ]

    def _menu_items(menu: Any) -> list[Any]:
        return _all_nodes(menu.querySelectorAll('[role="menuitem"]'))

    def _click_event() -> Any:
        return js.MouseEvent.new(
            "click",
            to_js({"bubbles": True, "cancelable": True}, dict_converter=js.Object.fromEntries),
        )

    def _key_event(key: str) -> Any:
        return js.KeyboardEvent.new(
            "keydown",
            to_js(
                {"key": key, "bubbles": True, "cancelable": True},
                dict_converter=js.Object.fromEntries,
            ),
        )

    selected: list[str] = []

    def _alpha_items() -> Any:
        return [
            {"label": "Alpha edit", "on_select": lambda: selected.append("alpha-edit")},
            {"label": "Alpha remove", "disabled": True, "on_select": lambda: selected.append("alpha-remove")},
            {"label": "Alpha share", "on_select": lambda: selected.append("alpha-share")},
        ]

    def _beta_items() -> Any:
        return [
            {"label": "Beta edit", "on_select": lambda: selected.append("beta-edit")},
            {"label": "Beta share", "on_select": lambda: selected.append("beta-share")},
        ]

    def _locked_items() -> Any:
        return [
            {"label": "Locked A", "disabled": True, "on_select": lambda: selected.append("locked-a")},
            {"label": "Locked B", "disabled": True, "on_select": lambda: selected.append("locked-b")},
        ]

    @define_component("wc-menu-button-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {"id": "wc-menu-page"},
            html.DIV({"id": "menu-outside"}, "Outside"),
            MenuButton(
                {"items": _alpha_items()},
                slots={"trigger": lambda: html.SPAN({"id": "alpha-label"}, "Alpha")},
            ),
            MenuButton({"label": "Beta", "items": _beta_items()}),
            MenuButton({"label": "Gamma", "items": _locked_items()}),
        )

    enclosing_escapes: list[str] = []

    def _enclosing_keydown(event: Any) -> None:
        if str(event.key) == "Escape":
            enclosing_escapes.append("escape")

    enclosing_proxy = create_proxy(_enclosing_keydown)

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()
        await _wait_until(lambda: len(_triggers()) == 3, "three MenuButton triggers rendered")

        js.document.addEventListener("keydown", enclosing_proxy)

        trigger_ids = [str(trigger.getAttribute("id")) for trigger in _triggers()]
        assert all(trigger_ids)
        assert len(set(trigger_ids)) == 3
        assert len(_open_menus()) == 0

        alpha_trigger = _trigger_by_label("Alpha")
        alpha_trigger.dispatchEvent(_key_event("Escape"))
        await _flush()
        assert enclosing_escapes == ["escape"]
        assert len(_open_menus()) == 0
        enclosing_escapes.clear()

        alpha_trigger.click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "Alpha menu opens")
        alpha_trigger = _trigger_by_label("Alpha")
        alpha_menu = _open_menus()[0]
        alpha_menu_id = str(alpha_menu.getAttribute("id"))
        assert alpha_menu_id
        assert str(alpha_trigger.getAttribute("aria-controls")) == alpha_menu_id
        assert str(alpha_trigger.getAttribute("aria-expanded")) == "true"

        items = _menu_items(alpha_menu)
        assert [str(item.textContent).strip() for item in items] == [
            "Alpha edit",
            "Alpha remove",
            "Alpha share",
        ]
        assert str(items[1].getAttribute("aria-disabled")) == "true"
        assert js.document.activeElement == items[0]

        items[1].dispatchEvent(_click_event())
        await _flush()
        assert len(_open_menus()) == 1
        assert selected == []

        _open_menus()[0].dispatchEvent(_click_event())
        await _flush()
        assert len(_open_menus()) == 1
        assert selected == []

        focused = js.document.activeElement
        focused.dispatchEvent(_key_event("Escape"))
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "Alpha menu closes on open Escape")
        assert enclosing_escapes == []
        assert js.document.activeElement == _trigger_by_label("Alpha")

        _trigger_by_label("Alpha").click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "Alpha menu reopens for nested click")
        nested_span = js.document.querySelector("#alpha-label")
        assert nested_span is not None
        nested_span.dispatchEvent(_click_event())
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "nested span click toggles Alpha closed once")
        await _flush()
        assert len(_open_menus()) == 0
        assert selected == []

        _trigger_by_label("Alpha").click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "Alpha menu reopens for outside click")
        outside = js.document.querySelector("#menu-outside")
        assert outside is not None
        outside.dispatchEvent(_click_event())
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "outside click closes Alpha menu")

        _trigger_by_label("Alpha").click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "Alpha menu opens for sibling handoff")
        previous_alpha_menu_id = str(_open_menus()[0].getAttribute("id"))
        _trigger_by_label("Beta").click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "exactly one menu remains open after handoff")
        beta_trigger = _trigger_by_label("Beta")
        beta_menu = _open_menus()[0]
        beta_menu_id = str(beta_menu.getAttribute("id"))
        assert beta_menu_id
        assert beta_menu_id != previous_alpha_menu_id
        assert str(beta_trigger.getAttribute("aria-controls")) == beta_menu_id
        assert str(_trigger_by_label("Alpha").getAttribute("aria-expanded")) == "false"
        assert not _trigger_by_label("Alpha").hasAttribute("aria-controls")

        beta_trigger.dispatchEvent(_key_event("Enter"))
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "Enter on open Beta trigger toggles closed once")

        beta_trigger = _trigger_by_label("Beta")
        beta_trigger.dispatchEvent(_key_event(" "))
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "Space on closed Beta trigger toggles open once")

        beta_items = _menu_items(_open_menus()[0])
        beta_items[0].focus()
        await _flush()
        beta_items[0].dispatchEvent(_key_event("Enter"))
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "Enter on Beta item activates and closes")
        assert selected == ["beta-edit"]
        assert js.document.activeElement == _trigger_by_label("Beta")

        _trigger_by_label("Gamma").click()
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 1, "all-disabled Gamma menu opens")
        gamma_active = js.document.activeElement
        assert not [item for item in _menu_items(_open_menus()[0]) if item == gamma_active]
        js.document.body.dispatchEvent(_key_event("Escape"))
        await _flush()
        await _wait_until(lambda: len(_open_menus()) == 0, "Gamma menu closes on body Escape")
        assert enclosing_escapes == []
        assert selected == ["beta-edit"]
    finally:
        with contextlib.suppress(Exception):
            js.document.removeEventListener("keydown", enclosing_proxy)
        with contextlib.suppress(Exception):
            enclosing_proxy.destroy()
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
