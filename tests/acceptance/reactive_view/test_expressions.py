"""Acceptance tests for reactive_view expression probes, pass-throughs, and eval counts."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import DomNodeRef
from webcompy.forms import Field
from webcompy.html import button, div, footer, input_, p, slot, span
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, SignalBase
from webcompy_testing import TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


@pytest.mark.spec("TEST-RVIEW-007")
def test_reactive_fstring_boolean_attr_and_rich_cls_style_update_in_place() -> None:
    draft = Signal("")
    active = Signal(False)
    color = Signal("red")
    n = Signal(1)

    def fmt_data(val: int) -> str:
        return f"v-{val}"

    @define_component("rview-expr-inplace")
    def ExprComp(context: ComponentContext[None]):
        with reactive_view:
            return div(
                id="outer",
                cls={"base": True, "active": active.value},
                style={"color": color.value, "margin_top": "4px"},
                attrs={"data-ver": fmt_data(n.value)},
            )[
                span(id="len")[f"Length: {len(draft.value)}"],
                button(id="save", disabled=not draft.value)["Save"],
                p(id="static")["static".upper()],
            ]

    with TestRenderer.render(ExprComp) as result:
        outer = result.find_by_attribute("id", "outer")
        span_el = result.find_by_attribute("id", "len")
        btn_el = result.find_by_attribute("id", "save")
        static_el = result.find_by_attribute("id", "static")
        assert outer is not None and span_el is not None and btn_el is not None and static_el is not None

        assert span_el.textContent == "Length: 0"
        assert btn_el.getAttribute("disabled") == ""
        assert outer.getAttribute("class") == "base"
        assert "color: red;" in (outer.getAttribute("style") or "")
        assert outer.getAttribute("data-ver") == "v-1"
        assert static_el.textContent == "STATIC"

        draft.value = "hello"
        active.value = True
        color.value = "blue"
        n.value = 2

        assert result.find_by_attribute("id", "outer") is outer
        assert result.find_by_attribute("id", "len") is span_el
        assert result.find_by_attribute("id", "save") is btn_el
        assert span_el.textContent == "Length: 5"
        assert btn_el.getAttribute("disabled") is None
        assert outer.getAttribute("class") == "base active"
        assert "color: blue;" in (outer.getAttribute("style") or "")
        assert outer.getAttribute("data-ver") == "v-2"


@pytest.mark.spec("TEST-RVIEW-008")
def test_exempt_bindings_component_props_slot_generators_and_static_subtrees() -> None:
    received_props: dict[str, Any] = {}
    slot_calls: list[str] = []
    events_seen: list[str] = []
    node_ref = DomNodeRef()
    draft = Signal("abc")
    field = Field(Signal("xyz"))
    count = Signal(3)
    name = Signal("Ada")

    def on_type(_ev: Any) -> None:
        events_seen.append("typed")

    @define_component("rview-badge-child")
    def Badge(context: ComponentContext[Any]):
        received_props.update(context.props)
        return span[str(context.props["label"])]

    @define_component("rview-slot-host")
    def SlotHost(context: ComponentContext[None]):
        return div[context.slots("default")]

    @define_component("rview-exempt-comp")
    def ExemptComp(context: ComponentContext[None]):
        with reactive_view:
            return div[
                input_(id="inp-sig", ref=node_ref, bind=draft, on_input=on_type),
                input_(id="inp-field", bind=field),
                Badge(count=count, label=f"{name.value}"),
                SlotHost[slot(lambda: (slot_calls.append("gen"), p["slotted"])[1])],
                footer[p["Copyright"]],
            ]

    with TestRenderer.render(ExemptComp) as result:
        assert received_props["count"] is count
        assert type(received_props["label"]) is str
        assert received_props["label"] == "Ada"
        assert not isinstance(received_props["label"], SignalBase)
        assert node_ref.element is not None
        assert slot_calls == ["gen"]
        assert "Copyright" in result.to_html()
        inp = result.find_by_attribute("id", "inp-sig")
        assert inp is not None
        assert inp.getAttribute("value") == "abc"
        inp.value = "def"
        from webcompy_testing import VirtualDOMEvent

        inp.dispatchEvent(VirtualDOMEvent("input"))
        assert draft.value == "def"
        assert events_seen == ["typed"]
        name.value = "Grace"
        assert "Ada" in result.to_html()
        assert _consumer_count(name) == 0


@pytest.mark.spec("TEST-RVIEW-012")
def test_construction_runs_once_and_probed_helpers_evaluate_once_per_change() -> None:
    total = Signal(10)
    flag = Signal(False)
    text_calls: list[int] = []
    attr_calls: list[int] = []
    static_calls: list[int] = []
    elem_helper_calls: list[int] = []
    ctor_calls: list[str] = []

    def fmt_text(val: int) -> str:
        text_calls.append(val)
        return f"T={val}"

    def fmt_attr(val: int) -> str:
        attr_calls.append(val)
        return f"a-{val}"

    def fmt_static() -> str:
        static_calls.append(1)
        return "fixed"

    def card_for() -> Any:
        elem_helper_calls.append(1)
        return p(id="card-from-helper")[f"flag={flag.value}"]

    @define_component("rview-once-child")
    def OnceChild(context: ComponentContext[Any]):
        ctor_calls.append("child")
        return span[str(context.props["label"])]

    @define_component("rview-eval-count-comp")
    def EvalCountComp(context: ComponentContext[None]):
        with reactive_view:
            return div(title=fmt_attr(total.value))[
                span(id="txt")[fmt_text(total.value)],
                span(id="st")[fmt_static()],
                card_for(),
                OnceChild(label="once"),
            ]

    with TestRenderer.render(EvalCountComp) as result:
        assert text_calls == [10]
        assert attr_calls == [10]
        assert static_calls == [1]
        assert elem_helper_calls == [1]
        assert ctor_calls == ["child"]
        assert result.find_by_attribute("id", "card-from-helper") is not None

        total.value = 20
        total.value = 30
        flag.value = True

        assert text_calls == [10, 20, 30]
        assert attr_calls == [10, 20, 30]
        assert static_calls == [1]
        assert elem_helper_calls == [1]
        assert ctor_calls == ["child"]
        assert _consumer_count(flag) == 0
