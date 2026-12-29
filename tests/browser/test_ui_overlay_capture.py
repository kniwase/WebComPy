"""Real-browser capture-phase Popover outside interaction tests.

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


@pytest.mark.spec("TEST-UIOVERLAY-FLOW-001")
async def test_popover_capture_phase_outside_own_and_sibling_handoff(app, dom_root) -> None:
    import contextlib

    import js

    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import Signal
    from webcompy.ui.headless import Popover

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

    def _dialog_panels() -> list[Any]:
        nodes = js.document.querySelectorAll('[role="dialog"]')
        return [nodes[i] for i in range(nodes.length)]

    def _open_panels() -> list[Any]:
        return [panel for panel in _dialog_panels() if str(panel.getAttribute("data-state")) == "open"]

    def _triggers() -> list[Any]:
        nodes = dom_root.querySelectorAll('[aria-haspopup="dialog"]')
        return [nodes[i] for i in range(nodes.length)]

    sig_a = Signal(False)
    sig_b = Signal(False)

    def _a_on_open_change(value: bool) -> None:
        sig_a.value = bool(value)

    def _a_on_close() -> None:
        sig_a.value = False

    def _b_on_open_change(value: bool) -> None:
        sig_b.value = bool(value)

    def _b_on_close() -> None:
        sig_b.value = False

    @define_component("wc-overlay-capture-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {},
            Popover(
                {
                    "open": sig_a,
                    "on_close": _a_on_close,
                    "on_open_change": _a_on_open_change,
                    "aria_label": "Popover A",
                },
                slots={
                    "trigger": lambda: "Trigger A",
                    "default": lambda: html.DIV({}, "Panel A body"),
                },
            ),
            Popover(
                {
                    "open": sig_b,
                    "on_close": _b_on_close,
                    "on_open_change": _b_on_open_change,
                    "aria_label": "Popover B",
                },
                slots={
                    "trigger": lambda: "Trigger B",
                    "default": lambda: html.DIV(
                        {},
                        "Panel B body",
                        html.BUTTON({"type": "button", "id": "wc-popover-b-inner-btn"}, "Inner action"),
                    ),
                },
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

        outside = js.document.createElement("div")
        outside.setAttribute("id", "wc-overlay-capture-outside")
        js.document.body.appendChild(outside)

        triggers = _triggers()
        assert len(triggers) == 2
        assert len(_dialog_panels()) == 0
        assert sig_a.value is False
        assert sig_b.value is False

        # Outside click closes the open popover exactly once: the capture
        # phase document handler closes it and nothing reopens it.
        sig_a.value = True
        await _flush()
        await _wait_until(lambda: len(_open_panels()) == 1, "popover A opens")
        assert len(_open_panels()) <= 1

        outside.click()
        await _flush()
        await _wait_until(lambda: len(_open_panels()) == 0, "popover A closes on outside click")
        await _flush()
        assert sig_a.value is False
        assert len(_open_panels()) == 0
        triggers = _triggers()
        assert str(triggers[0].getAttribute("aria-expanded")) == "false"
        assert bool(triggers[0].hasAttribute("aria-controls")) is False

        # Own-trigger click toggles exactly once per click: the capture
        # phase handler must exclude the own trigger so the target
        # toggle is the only state change.
        triggers = _triggers()
        triggers[0].click()
        await _flush()
        await _wait_until(lambda: len(_open_panels()) == 1, "popover A opens on own trigger click")
        assert sig_a.value is True
        assert "Panel A" in str(_open_panels()[0].textContent)
        assert len(_open_panels()) <= 1

        triggers = _triggers()
        triggers[0].click()
        await _flush()
        await _wait_until(lambda: len(_open_panels()) == 0, "popover A closes on own trigger click")
        await _flush()
        assert sig_a.value is False
        assert len(_open_panels()) == 0

        # Sibling-trigger click hands off: the capture phase closes the
        # open popover A before the target toggle opens sibling B, so
        # at most one panel is open at the end.
        sig_a.value = True
        await _flush()
        await _wait_until(
            lambda: len(_open_panels()) == 1 and "Panel A" in str(_open_panels()[0].textContent),
            "popover A reopens before sibling handoff",
        )

        triggers = _triggers()
        triggers[1].click()
        await _flush()
        await _wait_until(
            lambda: sig_b.value is True and len(_open_panels()) == 1,
            "popover B opens on sibling trigger click",
        )
        await _flush()
        assert sig_a.value is False
        assert sig_b.value is True
        open_panels = _open_panels()
        assert len(open_panels) == 1
        assert len(_open_panels()) <= 1
        assert "Panel B" in str(open_panels[0].textContent)

        triggers = _triggers()
        assert str(triggers[0].getAttribute("aria-expanded")) == "false"
        assert bool(triggers[0].hasAttribute("aria-controls")) is False
        assert str(triggers[1].getAttribute("aria-expanded")) == "true"
        assert str(triggers[1].getAttribute("aria-controls")) == str(open_panels[0].getAttribute("id"))

        # Clicking a nested descendant inside the open panel must keep it open.
        inner_btn = js.document.querySelector("#wc-popover-b-inner-btn")
        assert inner_btn is not None
        inner_btn.click()
        await _flush()
        assert sig_b.value is True
        assert len(_open_panels()) == 1
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
        if outside is not None:
            with contextlib.suppress(Exception):
                if outside.parentNode:
                    outside.remove()
