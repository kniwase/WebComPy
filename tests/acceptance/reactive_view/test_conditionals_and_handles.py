"""Acceptance tests for reactive_view modes, scoped slot handles, and conditionals."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, WebComPyComponentException, define_component
from webcompy.elements import div, h1, p, section, span
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal
from webcompy_testing import TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


def _el_text(result: Any, el_id: str) -> str:
    el = result.find_by_attribute("id", el_id)
    assert el is not None, f"Missing element #{el_id}"
    return el.textContent or ""


@pytest.mark.spec("TEST-RVIEW-001")
def test_component_setup_runs_once_and_standalone_helpers_react() -> None:
    setup_calls: list[int] = []
    helper_setup_calls: list[int] = []
    flag = Signal(False)
    label = Signal("alpha")

    @reactive_view
    def status_blockless(sig: Signal[bool]):
        return p(id="status-b")["On" if sig.value else "Off"]

    @reactive_view
    def status_with_block(sig: Signal[bool]):
        helper_setup_calls.append(1)
        with reactive_view:
            if sig.value:
                return p(id="status-w")["Active"]
            return p(id="status-w")["Idle"]

    @define_component("rview-modes-comp")
    def ModesComp(context: ComponentContext[None]):
        setup_calls.append(1)
        with reactive_view:
            return div(id="root")[
                span(id="lbl")[f"Label: {label.value}"],
                status_blockless(flag),
                status_with_block(flag),
            ]

    with TestRenderer.render(ModesComp) as result:
        root = result.find_by_attribute("id", "root")
        lbl = result.find_by_attribute("id", "lbl")
        assert root is not None and lbl is not None
        assert setup_calls == [1]
        assert helper_setup_calls == [1]
        assert lbl.textContent == "Label: alpha"
        assert _el_text(result, "status-b") == "Off"
        assert _el_text(result, "status-w") == "Idle"

        flag.value = True
        label.value = "beta"

        assert result.find_by_attribute("id", "root") is root
        assert setup_calls == [1]
        assert helper_setup_calls == [1]
        assert lbl.textContent == "Label: beta"
        assert _el_text(result, "status-b") == "On"
        assert _el_text(result, "status-w") == "Active"


@pytest.mark.spec("TEST-RVIEW-002")
def test_handle_mode_shapes_siblings_local_vars_and_double_embedding() -> None:
    state = Signal("loading")
    shape = Signal("none")
    msg_sig = Signal("live-text")
    show_a = Signal(False)
    flag_b = Signal(False)

    @define_component("rview-handle-comp")
    def HandleComp(context: ComponentContext[None]):
        with reactive_view() as banner:
            if state.value == "loading":
                text = "Loading"
                banner_cls = "busy"
            else:
                text = "Ready"
                banner_cls = "ready"
            banner.set(p(id="banner", cls=banner_cls)[text])

        with reactive_view() as shaped:
            if shape.value == "none":
                shaped.set(None)
            elif shape.value == "str":
                shaped.set("plain-str")
            elif shape.value == "int":
                shaped.set(42)
            elif shape.value == "signal":
                shaped.set(msg_sig)
            elif shape.value == "list":
                shaped.set([p(id="la")["A"], p(id="lb")["B"]])
            elif shape.value == "tuple":
                shaped.set((p(id="tx")["X"], p(id="ty")["Y"]))
            else:
                shaped.set(p(id="el")["Elem"])

        return section(id="sec")[
            h1(id="title")["Title"],
            banner,
            shaped,
        ]

    with TestRenderer.render(HandleComp) as result:
        sec = result.find_by_attribute("id", "sec")
        title = result.find_by_attribute("id", "title")
        assert sec is not None and title is not None
        assert title.textContent == "Title"
        assert _el_text(result, "banner") == "Loading"

        state.value = "ready"
        assert result.find_by_attribute("id", "sec") is sec
        assert result.find_by_attribute("id", "title") is title
        assert _el_text(result, "banner") == "Ready"

        shape.value = "str"
        assert "plain-str" in (sec.textContent or "")
        shape.value = "int"
        assert "42" in (sec.textContent or "")
        shape.value = "signal"
        assert "live-text" in (sec.textContent or "")
        msg_sig.value = "updated-text"
        assert "updated-text" in (sec.textContent or "")
        shape.value = "list"
        assert result.find_by_attribute("id", "la") is not None
        assert result.find_by_attribute("id", "lb") is not None
        shape.value = "tuple"
        assert result.find_by_attribute("id", "tx") is not None
        assert result.find_by_attribute("id", "ty") is not None
        shape.value = "el"
        assert _el_text(result, "el") == "Elem"
        shape.value = "none"
        assert result.find_by_attribute("id", "el") is None
        assert result.find_by_attribute("id", "title") is title

    @define_component("rview-sibling-handles")
    def SiblingHandles(context: ComponentContext[None]):
        with reactive_view() as slot_a:
            if show_a.value:
                slot_a.set(p(id="slot-a")["A"])
            else:
                slot_a.set(None)

        with reactive_view() as slot_b:
            if flag_b.value:
                slot_b.set(p(id="slot-b")["B2"])
            else:
                slot_b.set(p(id="slot-b")["B1"])

        return section(id="wrap")[h1["H"], slot_a, slot_b]

    with TestRenderer.render(SiblingHandles) as result:
        wrap = result.find_by_attribute("id", "wrap")
        assert wrap is not None
        assert [c.nodeName.lower() for c in wrap.childNodes] == ["h1", "p"]
        assert wrap.childNodes[1].textContent == "B1"

        show_a.value = True
        assert [c.nodeName.lower() for c in wrap.childNodes] == ["h1", "p", "p"]
        assert [c.textContent for c in wrap.childNodes] == ["H", "A", "B1"]

        flag_b.value = True
        assert [c.textContent for c in wrap.childNodes] == ["H", "A", "B2"]

        show_a.value = False
        assert [c.textContent for c in wrap.childNodes] == ["H", "B2"]

        flag_b.value = False
        assert [c.textContent for c in wrap.childNodes] == ["H", "B1"]

    @define_component("rview-double-direct")
    def DoubleDirect(context: ComponentContext[None]):
        with reactive_view() as box:
            box.set(p["once"])
        return div[box, box]

    @define_component("rview-double-nested")
    def DoubleNested(context: ComponentContext[None]):
        with reactive_view() as box:
            box.set(p["once"])
        return section[div[box], p[box]]

    with pytest.raises(WebComPyComponentException), TestRenderer.render(DoubleDirect):
        pass

    with pytest.raises(WebComPyComponentException), TestRenderer.render(DoubleNested):
        pass


@pytest.mark.spec("TEST-RVIEW-003")
def test_conditionals_short_circuit_early_return_ternary_and_static_zero_dep() -> None:
    mode = Signal("idle")
    show = Signal(False)
    user: Signal[dict[str, Any] | None] = Signal(None)
    flag = Signal(True)
    outer = Signal(True)
    inner = Signal(False)
    unrelated = Signal(0)

    @define_component("rview-multi-cond")
    def MultiCond(context: ComponentContext[None]):
        with reactive_view:
            if mode.value == "loading":
                return p(id="mode")["Loading"]
            elif mode.value == "error":
                return p(id="mode")["Error"]
            else:
                return p(id="mode")["Idle"]

    with TestRenderer.render(MultiCond) as result:
        assert _el_text(result, "mode") == "Idle"
        mode.value = "loading"
        assert _el_text(result, "mode") == "Loading"
        mode.value = "error"
        assert _el_text(result, "mode") == "Error"
        mode.value = "idle"
        assert _el_text(result, "mode") == "Idle"

    @define_component("rview-early-none")
    def EarlyNone(context: ComponentContext[None]):
        with reactive_view:
            if show.value:
                return p(id="shown")["Yes"]
            return None

    with TestRenderer.render(EarlyNone) as result:
        assert result.find_by_attribute("id", "shown") is None
        show.value = True
        assert _el_text(result, "shown") == "Yes"
        show.value = False
        assert result.find_by_attribute("id", "shown") is None

    @define_component("rview-short-circuit")
    def ShortCircuit(context: ComponentContext[None]):
        with reactive_view:
            if user.value is None:
                return p(id="role")["Guest"]
            elif user.value["admin"]:
                return p(id="role")["Admin"]
            else:
                return p(id="role")["Member"]

    with TestRenderer.render(ShortCircuit) as result:
        assert _el_text(result, "role") == "Guest"
        user.value = {"admin": False}
        assert _el_text(result, "role") == "Member"
        user.value = {"admin": True}
        assert _el_text(result, "role") == "Admin"
        user.value = None
        assert _el_text(result, "role") == "Guest"

    @define_component("rview-nested-if-ternary")
    def NestedIfTernary(context: ComponentContext[None]):
        with reactive_view:
            if outer.value:
                if inner.value:
                    return div(id="nt")[
                        p(id="n")["OI"],
                        p(id="t")["T1" if flag.value else "T2"],
                        p(id="tn")["opt"] if flag.value else None,
                    ]
                return div(id="nt")[p(id="n")["O-only"]]
            return div(id="nt")[p(id="n")["Off"]]

    with TestRenderer.render(NestedIfTernary) as result:
        assert _el_text(result, "n") == "O-only"
        inner.value = True
        assert _el_text(result, "n") == "OI"
        assert _el_text(result, "t") == "T1"
        assert result.find_by_attribute("id", "tn") is not None
        flag.value = False
        assert _el_text(result, "t") == "T2"
        assert result.find_by_attribute("id", "tn") is None
        outer.value = False
        assert _el_text(result, "n") == "Off"

    @define_component("rview-static-cond")
    def StaticCond(context: ComponentContext[None]):
        with reactive_view:
            if True:
                return div(id="st")["A" if False else "B"]
            return div(id="st")["Never"]

    with TestRenderer.render(StaticCond) as result:
        assert _el_text(result, "st") == "B"
        assert _consumer_count(unrelated) == 0
