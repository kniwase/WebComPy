"""Acceptance tests for HTML DSL directive keywords."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import DomNodeRef
from webcompy.exception import WebComPyException
from webcompy.forms import Field
from webcompy.html import button, div, input_, option, select, textarea
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent, run_sync


@pytest.mark.spec("TEST-HTMLDSL-007")
def test_event_bind_ref_and_key_keywords_wire_behavior_without_leaking_key() -> None:
    val = Signal("a")
    node_ref = DomNodeRef()
    focused: list[str] = []
    clicked: list[str] = []

    async def on_async_click(_ev: Any) -> None:
        clicked.append("async")

    def on_focus(_ev: Any) -> None:
        focused.append("focus")

    @define_component()
    def DirectiveComp(context: ComponentContext[None]):
        return div[
            input_(key="k1", id="inp", ref=node_ref, bind=val, on_focus=on_focus),
            button(key=42, id="btn", on_click=on_async_click)["Go"],
        ]

    with TestRenderer.render(DirectiveComp) as result:
        inp = result.find_by_attribute("id", "inp")
        btn = result.find_by_attribute("id", "btn")
        assert inp is not None and btn is not None
        assert node_ref.element is inp
        assert inp.getAttribute("key") is None
        assert btn.getAttribute("key") is None
        assert inp.getAttribute("value") == "a"

        val.value = "b"
        assert inp.getAttribute("value") == "b"

        inp.value = "c"
        inp.dispatchEvent(VirtualDOMEvent("input"))
        assert val.value == "c"

        inp.dispatchEvent(VirtualDOMEvent("focus"))
        assert focused == ["focus"]

        btn.dispatchEvent(VirtualDOMEvent("click"))
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        run_sync(scheduler.await_pending())
        assert clicked == ["async"]


@pytest.mark.spec("TEST-HTMLDSL-007")
def test_bind_with_field_and_preserve_children_keyword() -> None:
    field: Field[str] = Field(Signal("hello"))

    @define_component()
    def FieldComp(context: ComponentContext[None]):
        return div[
            input_(id="fld", bind=field),
            div(id="ext", preserve_children=True)["raw"],
        ]

    with TestRenderer.render(FieldComp) as result:
        inp = result.find_by_attribute("id", "fld")
        assert inp is not None
        assert inp.getAttribute("value") == "hello"
        inp.value = "world"
        inp.dispatchEvent(VirtualDOMEvent("input"))
        assert field.value.value == "world"
        assert field.dirty.value is True

        ext = result.find_by_attribute("id", "ext")
        assert ext is not None
        assert ext.getAttribute("preserve-children") is None


@pytest.mark.spec("TEST-HTMLDSL-007")
def test_invalid_bind_targets_and_directive_types_raise() -> None:
    with pytest.raises(WebComPyException):
        _ = input_(type="checkbox", bind=Signal("text"))
    with pytest.raises(WebComPyException):
        _ = textarea(bind=Signal(""))["explicit child"]
    with pytest.raises(WebComPyException):
        _ = input_(bind=Computed(lambda: "ro"))
    with pytest.raises(WebComPyException):
        _ = div(bind=Signal("x"))
    with pytest.raises(WebComPyException):
        _ = select(bind=Signal("a"), multiple=True)[option(value="a")["A"]]

    bad_handler: Any = 123
    bad_ref: Any = "not-a-ref"
    bad_preserve_str: Any = "yes"
    bad_preserve_int: Any = 1
    bad_key_list: Any = []
    with pytest.raises(TypeError):
        _ = button(on_click=bad_handler)
    with pytest.raises(TypeError):
        _ = input_(ref=bad_ref)
    with pytest.raises(TypeError):
        _ = div(preserve_children=bad_preserve_str)
    with pytest.raises(TypeError):
        _ = div(preserve_children=bad_preserve_int)
    with pytest.raises(TypeError):
        _ = div(key=True)
    with pytest.raises(TypeError):
        _ = div(key=bad_key_list)
