"""Unit tests for FlowUI control flows and parameter-form scoping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.data import QueryResult
from webcompy.elements import div
from webcompy.exception import WebComPyException
from webcompy.flow import FlowUI, define_flow_component
from webcompy.forms import Field, use_field
from webcompy.signal import Computed, Signal, readonly
from webcompy.ui.headless import ParameterFormController
from webcompy_testing import TestRenderer, VirtualDOMEvent


@dataclass
class _UserRow:
    name: str
    age: int = 0


class _DictRow:
    def to_dict(self) -> dict[str, Any]:
        return {"a": 3}


def _too_small(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return "too small" if value < 1 else None


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _click_button(body: Any, label: str) -> None:
    for node in _find_all(body, lambda n: n.nodeName == "BUTTON"):
        if (node.textContent or "").strip().lower() == label.lower():
            node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            return
    raise AssertionError(f"expected a button labelled {label!r}")


def _is_hidden(node: Any) -> bool:
    current = node
    while current is not None:
        getter = getattr(current, "getAttribute", None)
        if getter is not None and getter("hidden") is not None:
            return True
        current = getattr(current, "parentNode", None)
    return False


def _inputs(body: Any) -> list[Any]:
    return _find_all(body, lambda n: n.nodeName == "INPUT")


def _make_query_result(data: Any) -> Any:
    async def refetch() -> Any:
        return data

    return cast("Any", QueryResult)(
        data=Signal(data),
        error=Signal(None),
        state=Signal(AsyncState.SUCCESS),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        from_cache=Signal(False),
        refetch_fn=refetch,
    )


def _spy_on_dispose(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    calls: list[int] = []
    original = ParameterFormController.dispose

    def counting(self: ParameterFormController) -> None:
        calls.append(id(self))
        original(self)

    monkeypatch.setattr(ParameterFormController, "dispose", counting)
    return calls


class TestFlowShow:
    def test_show_toggles_hidden_and_keeps_dom_with_signal(self) -> None:
        cond: Signal[bool] = Signal(False)
        builder_calls = [0]

        @define_flow_component("unit-flow-show-host")
        def ShowHost(ui: FlowUI) -> None:
            builder_calls[0] += 1
            with ui.show(cond):
                ui.mount(div(id="show-marker")["show-content"])

        with TestRenderer.render(ShowHost) as result:
            marker = result.find_by_attribute("id", "show-marker")
            assert marker is not None
            assert result.find_by_text("show-content") is not None
            assert _is_hidden(marker) is True
            cond.value = True
            marker = result.find_by_attribute("id", "show-marker")
            assert marker is not None
            assert _is_hidden(marker) is False
            cond.value = False
            marker = result.find_by_attribute("id", "show-marker")
            assert marker is not None
            assert _is_hidden(marker) is True
        assert builder_calls == [1]

    def test_show_static_true_and_false_inputs(self) -> None:
        @define_flow_component("unit-flow-show-static-true")
        def ShowStaticTrue(ui: FlowUI) -> None:
            with ui.show(True):
                ui.mount(div(id="show-static-true")["show-static-true-content"])

        with TestRenderer.render(ShowStaticTrue) as result:
            marker = result.find_by_attribute("id", "show-static-true")
            assert marker is not None
            assert _is_hidden(marker) is False

        @define_flow_component("unit-flow-show-static-false")
        def ShowStaticFalse(ui: FlowUI) -> None:
            with ui.show(False):
                ui.mount(div(id="show-static-false")["show-static-false-content"])

        with TestRenderer.render(ShowStaticFalse) as result:
            marker = result.find_by_attribute("id", "show-static-false")
            assert marker is not None
            assert result.find_by_text("show-static-false-content") is not None
            assert _is_hidden(marker) is True


class TestFlowWhen:
    def test_when_with_otherwise_switches_branches(self) -> None:
        cond: Signal[bool] = Signal(True)

        def then_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["when-then-content"])

        def otherwise_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["when-otherwise-content"])

        @define_flow_component("unit-flow-when-host")
        def WhenHost(ui: FlowUI) -> None:
            ui.when(cond, then_branch, otherwise_branch)

        with TestRenderer.render(WhenHost) as result:
            assert result.find_by_text("when-then-content") is not None
            assert result.find_by_text("when-otherwise-content") is None
            cond.value = False
            assert result.find_by_text("when-then-content") is None
            assert result.find_by_text("when-otherwise-content") is not None
            cond.value = True
            assert result.find_by_text("when-then-content") is not None

    def test_when_without_otherwise_renders_empty_when_false(self) -> None:
        cond: Signal[bool] = Signal(False)

        def then_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["when-only-then-content"])

        @define_flow_component("unit-flow-when-only-host")
        def WhenOnlyHost(ui: FlowUI) -> None:
            ui.when(cond, then_branch)

        with TestRenderer.render(WhenOnlyHost) as result:
            assert result.find_by_text("when-only-then-content") is None
            cond.value = True
            assert result.find_by_text("when-only-then-content") is not None
            cond.value = False
            assert result.find_by_text("when-only-then-content") is None

    def test_when_static_false_renders_otherwise(self) -> None:
        def then_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["when-static-then-content"])

        def otherwise_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["when-static-otherwise-content"])

        @define_flow_component("unit-flow-when-static-host")
        def WhenStaticHost(ui: FlowUI) -> None:
            ui.when(False, then_branch, otherwise_branch)

        with TestRenderer.render(WhenStaticHost) as result:
            assert result.find_by_text("when-static-then-content") is None
            assert result.find_by_text("when-static-otherwise-content") is not None


class TestFlowSwitch:
    def test_switch_matches_and_unmatched_without_default_renders_empty(self) -> None:
        value: Signal[str] = Signal("a")

        def case_a(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-a-content"])

        def case_b(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-b-content"])

        @define_flow_component("unit-flow-switch-host")
        def SwitchHost(ui: FlowUI) -> None:
            ui.switch(value, {"a": case_a, "b": case_b})

        with TestRenderer.render(SwitchHost) as result:
            assert result.find_by_text("switch-a-content") is not None
            value.value = "b"
            assert result.find_by_text("switch-a-content") is None
            assert result.find_by_text("switch-b-content") is not None
            value.value = "missing"
            assert result.find_by_text("switch-a-content") is None
            assert result.find_by_text("switch-b-content") is None

    def test_switch_default_callback_for_unmatched(self) -> None:
        value: Signal[str] = Signal("missing")

        def case_a(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-default-a-content"])

        def default_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-default-fallback-content"])

        @define_flow_component("unit-flow-switch-default-host")
        def SwitchDefaultHost(ui: FlowUI) -> None:
            ui.switch(value, {"a": case_a}, default_branch)

        with TestRenderer.render(SwitchDefaultHost) as result:
            assert result.find_by_text("switch-default-fallback-content") is not None
            value.value = "a"
            assert result.find_by_text("switch-default-a-content") is not None
            assert result.find_by_text("switch-default-fallback-content") is None

    def test_switch_uses_mapping_equality_and_hash_lookup(self) -> None:
        value: Signal[Any] = Signal(True)

        def case_one(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-one-content"])

        def case_zero(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-zero-content"])

        @define_flow_component("unit-flow-switch-mapping-host")
        def SwitchMappingHost(ui: FlowUI) -> None:
            ui.switch(value, {1: case_one, 0: case_zero})

        with TestRenderer.render(SwitchMappingHost) as result:
            assert result.find_by_text("switch-one-content") is not None
            value.value = False
            assert result.find_by_text("switch-zero-content") is not None
            assert result.find_by_text("switch-one-content") is None

    def test_switch_static_value_matches_case(self) -> None:
        def case_a(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["switch-static-a-content"])

        @define_flow_component("unit-flow-switch-static-host")
        def SwitchStaticHost(ui: FlowUI) -> None:
            ui.switch("a", {"a": case_a})

        with TestRenderer.render(SwitchStaticHost) as result:
            assert result.find_by_text("switch-static-a-content") is not None


class TestFlowEach:
    def test_each_keyed_inplace_update_and_builder_count_once(self) -> None:
        items: Signal[list[str]] = Signal(["a", "b"])
        builder_calls = [0]

        def render_item(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div(id=f"each-{item}")[f"item-{item}"])

        @define_flow_component("unit-flow-each-keyed-host")
        def EachKeyedHost(ui: FlowUI) -> None:
            builder_calls[0] += 1
            ui.each(items, render_item, key=lambda item: item)

        with TestRenderer.render(EachKeyedHost) as result:
            node_a = result.find_by_attribute("id", "each-a")
            node_b = result.find_by_attribute("id", "each-b")
            assert node_a is not None
            assert node_b is not None
            items.value = ["b", "a", "c"]
            assert result.find_by_text("item-a") is not None
            assert result.find_by_text("item-b") is not None
            assert result.find_by_text("item-c") is not None
            assert result.find_by_attribute("id", "each-a") is node_a
            assert result.find_by_attribute("id", "each-b") is node_b
        assert builder_calls == [1]

    def test_each_unkeyed_rebuilds_items(self) -> None:
        items: Signal[list[str]] = Signal(["a", "b"])

        def render_item(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div(id=f"each-unkeyed-{item}")[f"unkeyed-{item}"])

        @define_flow_component("unit-flow-each-unkeyed-host")
        def EachUnkeyedHost(ui: FlowUI) -> None:
            ui.each(items, render_item)

        with TestRenderer.render(EachUnkeyedHost) as result:
            assert result.find_by_text("unkeyed-a") is not None
            assert result.find_by_text("unkeyed-b") is not None
            items.value = ["c"]
            assert result.find_by_text("unkeyed-a") is None
            assert result.find_by_text("unkeyed-b") is None
            assert result.find_by_text("unkeyed-c") is not None

    def test_each_zero_child_keyed_callback_output(self) -> None:
        items: Signal[list[str]] = Signal(["a", "", "b"])

        def render_item(branch_ui: FlowUI, item: str) -> None:
            if item:
                branch_ui.mount(div[f"zero-{item}"])

        @define_flow_component("unit-flow-each-zero-host")
        def EachZeroHost(ui: FlowUI) -> None:
            ui.each(items, render_item, key=lambda item: item)

        with TestRenderer.render(EachZeroHost) as result:
            assert result.find_by_text("zero-a") is not None
            assert result.find_by_text("zero-b") is not None
            items.value = ["", "c"]
            assert result.find_by_text("zero-a") is None
            assert result.find_by_text("zero-c") is not None

    def test_each_duplicate_key_on_update_raises(self) -> None:
        items: Signal[list[str]] = Signal(["a", "b"])

        def render_item(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div[f"dup-{item}"])

        @define_flow_component("unit-flow-each-dup-host")
        def EachDupHost(ui: FlowUI) -> None:
            ui.each(items, render_item, key=lambda item: item)

        with TestRenderer.render(EachDupHost) as result:
            assert result.find_by_text("dup-a") is not None
            with pytest.raises(WebComPyException):
                items.value = ["a", "a"]

    def test_each_static_sequence_and_tuple_signal(self) -> None:
        def render_item(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div[f"static-item-{item}"])

        @define_flow_component("unit-flow-each-static-host")
        def EachStaticHost(ui: FlowUI) -> None:
            ui.each(["x", "y"], render_item)

        with TestRenderer.render(EachStaticHost) as result:
            assert result.find_by_text("static-item-x") is not None
            assert result.find_by_text("static-item-y") is not None

        tuple_items: Signal[tuple[str, ...]] = Signal(("p",))

        def render_tuple(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div[f"tuple-item-{item}"])

        @define_flow_component("unit-flow-each-tuple-host")
        def EachTupleHost(ui: FlowUI) -> None:
            ui.each(tuple_items, render_tuple)

        with TestRenderer.render(EachTupleHost) as result:
            assert result.find_by_text("tuple-item-p") is not None
            tuple_items.value = ("p", "q")
            assert result.find_by_text("tuple-item-q") is not None

    def test_each_sequence_signal_overload(self) -> None:
        from collections.abc import Sequence

        items: Signal[Sequence[str]] = Signal(["m"])
        builder_calls = [0]

        def render_item(branch_ui: FlowUI, item: str) -> None:
            branch_ui.mount(div[f"seq-item-{item}"])

        @define_flow_component("unit-flow-each-sequence-host")
        def EachSequenceHost(ui: FlowUI) -> None:
            builder_calls[0] += 1
            ui.each(items, render_item, key=lambda item: item)

        with TestRenderer.render(EachSequenceHost) as result:
            assert result.find_by_text("seq-item-m") is not None
            items.value = ["m", "n"]
            assert result.find_by_text("seq-item-n") is not None
        assert builder_calls == [1]


class TestFlowParameterFormBasics:
    def test_parameter_form_committed_only_signals_and_explicit_name_forwarding(self) -> None:
        committed: Signal[int] = Signal(5)
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-basic-host")
        def FormBasicHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["rate"] = ui.slider(name="rate", value=committed, min=0, max=10)

        with TestRenderer.render(FormBasicHost) as result:
            form = captured["form"]
            assert captured["rate"] is committed
            assert form.dirty.value is False
            slider_inputs = [n for n in _inputs(result.body_node) if n.getAttribute("type") == "range"]
            assert slider_inputs
            assert slider_inputs[0].getAttribute("name") == "rate"
            draft: Any = form.drafts["rate"]
            draft.value = 9
            assert committed.value == 5
            assert form.dirty.value is True
            _click_button(result.body_node, "Apply")
            assert committed.value == 9
            assert calls == [{"rate": 9}]
            assert form.dirty.value is False

    def test_parameter_form_auto_field_keys_advance_past_explicit_field_0(self) -> None:
        first: Signal[str] = Signal("x")
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-auto-host")
        def FormAutoHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                ui.text_input(name="field_0", value=first)
                ui.text_input(value=Signal("y"))
                ui.text_input(value=Signal("z"))

        with TestRenderer.render(FormAutoHost) as result:
            form = captured["form"]
            assert set(form.drafts.keys()) == {"field_0", "field_1", "field_2"}
            text_inputs = [n for n in _inputs(result.body_node) if n.getAttribute("type") == "text"]
            assert text_inputs[0].getAttribute("name") == "field_0"
            assert text_inputs[1].getAttribute("name") is None
            assert text_inputs[2].getAttribute("name") is None
            form.drafts["field_1"].value = "Y"
            form.drafts["field_2"].value = "Z"
            _click_button(result.body_node, "Apply")
            assert calls == [{"field_0": "x", "field_1": "Y", "field_2": "Z"}]

    def test_parameter_form_blank_and_duplicate_name_raise(self) -> None:
        @define_flow_component("unit-flow-form-blank-host")
        def FormBlankHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.text_input(name="", value=Signal("x"))

        with pytest.raises(WebComPyException), TestRenderer.render(FormBlankHost):
            pass

        @define_flow_component("unit-flow-form-whitespace-host")
        def FormWhitespaceHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.text_input(name="   ", value=Signal("x"))

        with pytest.raises(WebComPyException), TestRenderer.render(FormWhitespaceHost):
            pass

        @define_flow_component("unit-flow-form-duplicate-host")
        def FormDuplicateHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.text_input(name="rate", value=Signal("x"))
                ui.text_input(name="rate", value=Signal("y"))

        with pytest.raises(WebComPyException), TestRenderer.render(FormDuplicateHost):
            pass

    def test_parameter_form_dirty_updates_synchronously_inside_block(self) -> None:
        committed: Signal[int] = Signal(5)
        readings: list[bool] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-dirty-host")
        def FormDirtyHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form"] = form
                ui.slider(name="rate", value=committed, min=0, max=10)
                draft: Any = form.drafts["rate"]
                draft.value = 9
                readings.append(bool(form.dirty.value))
                draft.value = 5
                readings.append(bool(form.dirty.value))

        with TestRenderer.render(FormDirtyHost):
            pass
        assert readings == [True, False]
        assert captured["form"].dirty.value is False

    def test_parameter_form_reset_reverts_and_valid_apply_commits_once(self) -> None:
        committed: Signal[int] = Signal(5)
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-reset-host")
        def FormResetHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                ui.number_input(name="count", value=committed, min=0, max=10)

        with TestRenderer.render(FormResetHost) as result:
            form = captured["form"]
            draft: Any = form.drafts["count"]
            draft.value = 9
            assert form.dirty.value is True
            _click_button(result.body_node, "Reset")
            assert calls == []
            assert draft.value == 5
            assert committed.value == 5
            assert form.dirty.value is False
            draft.value = 9
            _click_button(result.body_node, "Apply")
            assert committed.value == 9
            assert calls == [{"count": 9}]
            _click_button(result.body_node, "Apply")
            assert calls == [{"count": 9}]

    def test_parameter_form_custom_labels_and_disabled(self) -> None:
        committed: Signal[int] = Signal(5)
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-labels-host")
        def FormLabelsHost(ui: FlowUI) -> None:
            with ui.parameter_form(
                on_apply=lambda values: calls.append(dict(values)),
                apply_label="Commit it",
                reset_label="Discard it",
                disabled=True,
            ) as form:
                captured["form"] = form
                ui.slider(name="rate", value=committed, min=0, max=10)

        with TestRenderer.render(FormLabelsHost) as result:
            form = captured["form"]
            draft: Any = form.drafts["rate"]
            draft.value = 9
            _click_button(result.body_node, "Commit it")
            assert committed.value == 5
            assert calls == []
            _click_button(result.body_node, "Discard it")
            assert draft.value == 9


class TestFlowParameterFormValidators:
    def test_field_plus_validators_including_empty_raises(self) -> None:
        @define_flow_component("unit-flow-form-field-validators-empty")
        def FieldValidatorsEmptyHost(ui: FlowUI) -> None:
            my_field = use_field(Signal(5))
            with ui.parameter_form():
                ui.slider(field=my_field, validators=(), min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(FieldValidatorsEmptyHost):
            pass

        @define_flow_component("unit-flow-form-field-validators-nonempty")
        def FieldValidatorsNonEmptyHost(ui: FlowUI) -> None:
            my_field = use_field(Signal(5))
            with ui.parameter_form():
                ui.slider(field=my_field, validators=[_too_small], min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(FieldValidatorsNonEmptyHost):
            pass

    def test_field_plus_value_including_none_raises(self) -> None:
        @define_flow_component("unit-flow-form-field-value-none")
        def FieldValueNoneHost(ui: FlowUI) -> None:
            my_field = use_field(Signal(5))
            with ui.parameter_form():
                ui.slider(field=my_field, value=None, min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(FieldValueNoneHost):
            pass

        @define_flow_component("unit-flow-form-field-value-signal")
        def FieldValueSignalHost(ui: FlowUI) -> None:
            my_field = use_field(Signal(5))
            with ui.parameter_form():
                ui.slider(field=my_field, value=Signal(5), min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(FieldValueSignalHost):
            pass

    def test_non_writable_signal_plus_validators_raises(self) -> None:
        @define_flow_component("unit-flow-form-computed-validators")
        def ComputedValidatorsHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.slider(value=Computed(lambda: 5), validators=[_too_small], min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(ComputedValidatorsHost):
            pass

        @define_flow_component("unit-flow-form-readonly-validators")
        def ReadonlyValidatorsHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.slider(value=cast("Any", readonly(Signal(5))), validators=[_too_small], min=0, max=10)

        with pytest.raises(WebComPyException), TestRenderer.render(ReadonlyValidatorsHost):
            pass

    def test_external_writable_signal_with_validators_blocks_invalid_apply(self) -> None:
        committed: Signal[int] = Signal(5)
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-external-validators")
        def ExternalValidatorsHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["returned"] = ui.slider(
                    name="count",
                    value=committed,
                    validators=[_too_small],
                    min=0,
                    max=10,
                )

        with TestRenderer.render(ExternalValidatorsHost) as result:
            form = captured["form"]
            assert captured["returned"] is committed
            draft: Any = form.drafts["count"]
            assert isinstance(draft, Field)
            draft.value.value = 0
            assert form.dirty.value is True
            _click_button(result.body_node, "Apply")
            assert calls == []
            assert committed.value == 5
            assert draft.touched.value is True
            draft.value.value = 9
            _click_button(result.body_node, "Apply")
            assert committed.value == 9
            assert calls == [{"count": 9}]
            assert form.dirty.value is False

    def test_combobox_raw_signal_with_validators_inside_parameter_form(self) -> None:
        committed: Signal[str] = Signal("a")
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        def check_choice(value: Any) -> str | None:
            return "bad choice" if value == "b" else None

        @define_flow_component("unit-flow-form-combobox-host")
        def ComboboxFormHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["returned"] = ui.combobox(
                    name="choice",
                    value=committed,
                    options=[{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
                    validators=[check_choice],
                )

        with TestRenderer.render(ComboboxFormHost) as result:
            form = captured["form"]
            assert captured["returned"] is committed
            draft: Any = form.drafts["choice"]
            assert isinstance(draft, Field)
            draft.value.value = "b"
            _click_button(result.body_node, "Apply")
            assert calls == []
            assert committed.value == "a"
            draft.value.value = "a2"
            _click_button(result.body_node, "Apply")
            assert committed.value == "a2"
            assert calls == [{"choice": "a2"}]


class TestFlowDataEditorInsideParameterForm:
    def test_data_editor_without_validators_field_draft_name_and_apply(self) -> None:
        my_field = use_field(Signal([{"a": 1}]), name="rows_field")
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-field-host")
        def EditorFieldHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["returned"] = ui.data_editor(field=my_field, name="editor_rows")

        with TestRenderer.render(EditorFieldHost) as result:
            form = captured["form"]
            assert captured["returned"] is my_field.value
            draft: Any = form.drafts["editor_rows"]
            assert isinstance(draft, Field)
            assert draft.name == "rows_field"
            assert form.dirty.value is False
            draft.value.value = [{"a": 2}]
            _click_button(result.body_node, "Apply")
            assert my_field.value.value == [{"a": 2}]
            assert calls == [{"editor_rows": [{"a": 2}]}]

    def test_data_editor_non_signal_seeds_are_fresh_copies(self) -> None:
        seed_maps: list[dict[str, Any]] = [{"a": 1}]
        seed_dataclass: list[_UserRow] = [_UserRow(name="ada", age=36)]
        seed_dict_rows: list[_DictRow] = [_DictRow()]
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-seeds-host")
        def EditorSeedsHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form"] = form
                captured["maps"] = ui.data_editor(value=seed_maps, name="maps")
                captured["dcs"] = ui.data_editor(value=seed_dataclass, name="dcs")
                captured["tds"] = ui.data_editor(value=seed_dict_rows, name="tds")
                captured["empty"] = ui.data_editor(value=None, name="empty")
                captured["omitted"] = ui.data_editor(name="omitted")

        with TestRenderer.render(EditorSeedsHost):
            form = captured["form"]
            assert set(form.drafts.keys()) == {"maps", "dcs", "tds", "empty", "omitted"}
            assert captured["maps"].value == [{"a": 1}]
            assert captured["maps"].value is not seed_maps
            assert captured["maps"].value[0] is not seed_maps[0]
            assert captured["dcs"].value == [{"name": "ada", "age": 36}]
            assert captured["tds"].value == [{"a": 3}]
            assert captured["empty"].value == []
            assert captured["omitted"].value == []
            assert form.dirty.value is False
            for key in ("maps", "dcs", "tds", "empty", "omitted"):
                assert isinstance(form.drafts[key], Field)
            seed_maps[0]["a"] = 99
            assert captured["maps"].value == [{"a": 1}]

    def test_data_editor_invalid_non_signal_raises_type_error(self) -> None:
        @define_flow_component("unit-flow-editor-invalid-host")
        def EditorInvalidHost(ui: FlowUI) -> None:
            with ui.parameter_form():
                ui.data_editor(value=123)

        with pytest.raises(TypeError), TestRenderer.render(EditorInvalidHost):
            pass

    def test_data_editor_external_signal_list_dict_binds_and_updates_on_apply(self) -> None:
        committed: Signal[list[dict[str, Any]]] = Signal([{"a": 1}])
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-signal-host")
        def EditorSignalHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["returned"] = ui.data_editor(value=committed, name="rows")

        with TestRenderer.render(EditorSignalHost) as result:
            form = captured["form"]
            assert captured["returned"] is committed
            draft: Any = form.drafts["rows"]
            assert isinstance(draft, Field)
            assert draft.name == "rows"
            assert draft.value.value == [{"a": 1}]
            assert draft.value.value is not committed.value
            assert form.dirty.value is False
            draft.value.value = [{"a": 5}]
            assert form.dirty.value is True
            _click_button(result.body_node, "Apply")
            assert committed.value == [{"a": 5}]
            assert calls == [{"rows": [{"a": 5}]}]

    def test_data_editor_bad_external_values_raise_webcompy_exception(self) -> None:
        def make_bad_host(tag: str, bound_value: Any, bound_field: Any) -> Any:
            @define_flow_component(tag)
            def BadEditorHost(ui: FlowUI) -> None:
                with ui.parameter_form():
                    if bound_field is not None:
                        ui.data_editor(field=bound_field)
                    else:
                        ui.data_editor(value=bound_value)

            return BadEditorHost

        bad_cases: list[tuple[str, Any, Any]] = [
            ("unit-flow-editor-bad-tuple-signal", Signal(({"a": 1},)), None),
            ("unit-flow-editor-bad-none-signal", Signal(None), None),
            ("unit-flow-editor-bad-dataclass-signal", Signal([_UserRow(name="ada")]), None),
            ("unit-flow-editor-bad-none-field", None, use_field(Signal(None))),
            ("unit-flow-editor-bad-tuple-field", None, Field(Signal(({"a": 1},)))),
            ("unit-flow-editor-bad-query", _make_query_result([{"a": 1}]), None),
        ]
        for tag, bound_value, bound_field in bad_cases:
            bad_host = make_bad_host(tag, bound_value, bound_field)
            with pytest.raises(WebComPyException), TestRenderer.render(bad_host):
                pass

    def test_data_editor_field_plus_value_and_validators_raise(self) -> None:
        @define_flow_component("unit-flow-editor-field-value-host")
        def EditorFieldValueHost(ui: FlowUI) -> None:
            my_field = use_field(Signal([{"a": 1}]))
            with ui.parameter_form():
                ui.data_editor(field=my_field, value=None)

        with pytest.raises(WebComPyException), TestRenderer.render(EditorFieldValueHost):
            pass

        @define_flow_component("unit-flow-editor-field-validators-host")
        def EditorFieldValidatorsHost(ui: FlowUI) -> None:
            my_field = use_field(Signal([{"a": 1}]))
            with ui.parameter_form():
                ui.data_editor(field=my_field, validators=())

        with pytest.raises(WebComPyException), TestRenderer.render(EditorFieldValidatorsHost):
            pass

    def test_data_editor_invalid_apply_blocked_and_reset_clears(self) -> None:
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        def check_rows(value: Any) -> str | None:
            if isinstance(value, list) and value and isinstance(value[0], dict) and value[0].get("a") == 0:
                return "bad row"
            return None

        @define_flow_component("unit-flow-editor-invalid-apply-host")
        def EditorInvalidApplyHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["returned"] = ui.data_editor(
                    value=[{"a": 1}],
                    name="rows",
                    validators=[check_rows],
                )

        with TestRenderer.render(EditorInvalidApplyHost) as result:
            form = captured["form"]
            draft: Any = form.drafts["rows"]
            assert isinstance(draft, Field)
            draft.value.value = [{"a": 0}]
            _click_button(result.body_node, "Apply")
            assert calls == []
            assert captured["returned"].value == [{"a": 1}]
            assert draft.touched.value is True
            _click_button(result.body_node, "Reset")
            assert draft.value.value == [{"a": 1}]
            assert draft.touched.value is False
            assert form.dirty.value is False
            draft.value.value = [{"a": 2}]
            _click_button(result.body_node, "Apply")
            assert captured["returned"].value == [{"a": 2}]
            assert calls == [{"rows": [{"a": 2}]}]


class TestFlowParameterFormLifecycle:
    def test_aborted_exit_disposes_form(self, monkeypatch: pytest.MonkeyPatch) -> None:
        dispose_calls = _spy_on_dispose(monkeypatch)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-abort-host")
        def FormAbortHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form"] = form
                captured["form_id"] = id(form)
                ui.slider(name="rate", value=Signal(5), min=0, max=10)
                raise RuntimeError("abort-inside")

        with pytest.raises(RuntimeError, match="abort-inside"), TestRenderer.render(FormAbortHost):
            pass
        assert dispose_calls.count(captured["form_id"]) >= 1

    def test_post_exit_outer_builder_failure_disposes_form(self, monkeypatch: pytest.MonkeyPatch) -> None:
        dispose_calls = _spy_on_dispose(monkeypatch)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-form-post-exit-host")
        def FormPostExitHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form"] = form
                captured["form_id"] = id(form)
                ui.slider(name="rate", value=Signal(5), min=0, max=10)
            raise RuntimeError("after-form")

        with pytest.raises(RuntimeError, match="after-form"), TestRenderer.render(FormPostExitHost):
            pass
        assert dispose_calls.count(captured["form_id"]) >= 1

    @pytest.mark.parametrize("kind", ["when", "switch", "each"])
    def test_post_exit_child_branch_failure_disposes_form(self, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
        dispose_calls = _spy_on_dispose(monkeypatch)
        captured: dict[str, Any] = {}

        def failing_branch(branch_ui: FlowUI) -> None:
            raise RuntimeError("branch-boom")

        def failing_item(branch_ui: FlowUI, item: str) -> None:
            raise RuntimeError("branch-boom")

        @define_flow_component(f"unit-flow-form-branch-{kind}-host")
        def FormBranchHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form_id"] = id(form)
                ui.slider(name="rate", value=Signal(5), min=0, max=10)
            if kind == "when":
                ui.when(Signal(True), failing_branch)
            elif kind == "switch":
                ui.switch(Signal("a"), {"a": failing_branch})
            else:
                ui.each(Signal(["x"]), failing_item)

        inside_count: int | None = None
        try:
            with TestRenderer.render(FormBranchHost):
                inside_count = len(dispose_calls)
        except (RuntimeError, WebComPyException):
            inside_count = len(dispose_calls)
        assert inside_count is not None
        assert inside_count >= 1
        assert captured["form_id"] in dispose_calls

    def test_nested_parameter_form_raises(self) -> None:
        @define_flow_component("unit-flow-form-nested-host")
        def FormNestedHost(ui: FlowUI) -> None:
            with ui.parameter_form(), ui.parameter_form():
                ui.mount(div["nested-content"])

        with pytest.raises(WebComPyException), TestRenderer.render(FormNestedHost):
            pass
