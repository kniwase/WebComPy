"""Acceptance tests for slot() helper, SlotEntry rejection, and eager slot re-derivation."""

from __future__ import annotations

import re
from typing import Any

import pytest

from webcompy import html
from webcompy.components import ComponentContext, WebComPyComponentException, define_component
from webcompy.di import InjectKey, inject, provide
from webcompy.elements import repeat, switch
from webcompy.elements.types import FragmentElement
from webcompy.html import div, h2, p, slot, span
from webcompy.signal import ReactiveList, Signal
from webcompy_testing import TestRenderer


def _strip_wc(markup: str) -> str:
    return re.sub(r'\s*webcompy-(?:component|cid-[a-f0-9]+)(?:="[^"]*")?', "", markup)


@pytest.mark.spec("TEST-HTMLDSL-009")
def test_lazy_slot_defers_execution_when_unrendered() -> None:
    calls: list[str] = []

    def expensive_child() -> Any:
        calls.append("called")
        return span["expensive"]

    @define_component()
    def ModalBox(context: ComponentContext[Any]):
        is_open = context.props.get("open", False)
        return div[
            div(cls="hdr")[context.slots("header")],
            switch(
                {"case": is_open, "generator": lambda: context.slots("default")},
                default=lambda: span["closed"],
            ),
        ]

    modal_gen: Any = ModalBox
    open_sig = Signal(False)

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return modal_gen(open=open_sig)[
            slot("header")[h2["Title"]],
            slot(expensive_child),
        ]

    with TestRenderer.render(HostComp) as result:
        assert calls == []
        assert "closed" in result.to_html()
        open_sig.value = True
        assert calls == ["called"]
        assert "expensive" in result.to_html()


@pytest.mark.spec("TEST-HTMLDSL-009")
def test_invalid_slot_usage_and_non_component_child_paths_rejected() -> None:
    lazy = slot("footer", lambda: span["end"])
    with pytest.raises(WebComPyComponentException):
        _ = lazy[span["nope"]]

    bad_gen: Any = 123
    with pytest.raises(WebComPyComponentException):
        _ = slot("footer", bad_gen)
    with pytest.raises(WebComPyComponentException):
        _ = slot(bad_gen)
    with pytest.raises(WebComPyComponentException):
        _ = slot("")

    with pytest.raises(WebComPyComponentException):
        _ = div[slot("header")[h2["Title"]]]

    slot_entry: Any = slot("header")[h2["Title"]]
    with pytest.raises(WebComPyComponentException):
        _ = html.DIV({}, slot_entry)

    @define_component()
    def BadRoot(context: ComponentContext[None]):
        return slot_entry

    with pytest.raises(WebComPyComponentException), TestRenderer.render(BadRoot):
        pass

    @define_component()
    def BadSwitch(context: ComponentContext[None]):
        return div[switch({"case": Signal(True), "generator": lambda: slot_entry})]

    with pytest.raises(WebComPyComponentException), TestRenderer.render(BadSwitch):
        pass

    @define_component()
    def BadRepeat(context: ComponentContext[None]):
        return div[repeat(ReactiveList([1]), lambda _v: slot_entry)]

    with pytest.raises(WebComPyComponentException), TestRenderer.render(BadRepeat):
        pass


@pytest.mark.spec("TEST-HTMLDSL-012")
def test_eager_slot_return_shapes_and_reopen_rederivation() -> None:
    seen_single: list[Any] = []
    seen_multi: list[Any] = []
    seen_nested: list[Any] = []

    @define_component()
    def InnerChip(context: ComponentContext[Any]):
        return span(cls="chip")[context.slots("default")]

    @define_component()
    def ReopenModal(context: ComponentContext[Any]):
        is_open = context.props["open"]

        def _render_slots() -> Any:
            single = context.slots("single")
            multi = context.slots("multi")
            nested = context.slots("nested")
            seen_single.append(single)
            seen_multi.append(multi)
            seen_nested.append(nested)
            return div[single, multi, nested]

        return div[
            switch(
                {"case": is_open, "generator": _render_slots},
                default=lambda: span["closed"],
            )
        ]

    modal_gen: Any = ReopenModal
    chip_gen: Any = InnerChip
    open_sig = Signal(True)

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return modal_gen(open=open_sig)[
            slot("single")[h2["Only"]],
            slot("multi")[h2["Title"], p["Sub"]],
            slot("nested")[chip_gen(label="ok")["Tag"]],
        ]

    with TestRenderer.render(HostComp) as result:
        first_html = _strip_wc(result.to_html())
        assert "<h2>Only</h2>" in first_html
        assert "<h2>Title</h2><p>Sub</p>" in first_html
        assert '<span class="chip">Tag</span>' in first_html
        assert not isinstance(seen_single[0], FragmentElement)
        assert isinstance(seen_multi[0], FragmentElement)

        open_sig.value = False
        assert "closed" in result.to_html()

        open_sig.value = True
        second_html = _strip_wc(result.to_html())
        assert second_html == first_html
        assert seen_single[0] is not seen_single[1]
        assert seen_multi[0] is not seen_multi[1]
        assert seen_nested[0] is not seen_nested[1]


@pytest.mark.spec("TEST-HTMLDSL-012")
def test_eager_slot_with_non_rederivable_legacy_element_raises_on_second_request() -> None:
    open_sig = Signal(True)
    captured_errors: list[Exception] = []

    @define_component()
    def ToggleBox(context: ComponentContext[Any]):
        def _header_slot() -> Any:
            try:
                return context.slots("header")
            except WebComPyComponentException as exc:
                captured_errors.append(exc)
                return span["error"]

        return div[
            switch(
                {"case": context.props["open"], "generator": _header_slot},
                default=lambda: span["closed"],
            )
        ]

    box_gen: Any = ToggleBox

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return box_gen(open=open_sig)[slot("header")[html.DIV({}, "legacy")]]

    with TestRenderer.render(HostComp) as result:
        assert "legacy" in result.to_html()
        open_sig.value = False
        open_sig.value = True
        assert len(captured_errors) == 1
        assert isinstance(captured_errors[0], WebComPyComponentException)
        assert "slot(" in str(captured_errors[0])


@pytest.mark.spec("TEST-HTMLDSL-012")
def test_eager_slot_unsubscripted_component_preserves_captured_di_scope_on_rederivation() -> None:
    label_key: InjectKey[str] = InjectKey("eager_slot_label")
    open_sig = Signal(True)
    seen_labels: list[str] = []

    @define_component()
    def DiChip(context: ComponentContext[Any]):
        val = inject(label_key)
        seen_labels.append(val)
        return span(cls="di-chip")[val]

    @define_component()
    def DiHostReceiver(context: ComponentContext[Any]):
        provide(label_key, "receiver-wrong")
        return div[
            switch(
                {"case": context.props["open"], "generator": lambda: context.slots("header")},
                default=lambda: span["closed"],
            )
        ]

    chip_gen: Any = DiChip
    receiver_gen: Any = DiHostReceiver

    @define_component()
    def OuterProvider(context: ComponentContext[None]):
        provide(label_key, "caller-scope")
        return receiver_gen(open=open_sig)[slot("header")[chip_gen(title="A")],]

    with TestRenderer.render(OuterProvider) as result:
        assert "caller-scope" in result.to_html()
        assert seen_labels == ["caller-scope"]

        open_sig.value = False
        assert "closed" in result.to_html()

        open_sig.value = True
        assert "caller-scope" in result.to_html()
        assert "receiver-wrong" not in result.to_html()
        assert seen_labels == ["caller-scope", "caller-scope"]
