"""Unit tests for FlowUI control flows and parameter-form scoping."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import subprocess
import sys
from collections.abc import Coroutine
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di import provide
from webcompy.elements import div
from webcompy.exception import WebComPyException
from webcompy.flow import FlowUI, define_flow_component
from webcompy.forms import Field, use_field
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, Signal, readonly
from webcompy.ui.headless import ParameterFormController
from webcompy_testing import FakeAsyncSchedulerPort, TestRenderer, VirtualDOMEvent, create_test_app, run_sync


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

        with _flow_captured_render(EachDupHost) as (result, errors):
            assert result.find_by_text("dup-a") is not None
            errors.clear()
            try:
                items.value = ["a", "a"]
            finally:
                dup_errors = [err for err in errors if isinstance(err, WebComPyException)]
            assert len(dup_errors) == 1
            assert "Duplicate key" in str(dup_errors[0])
            assert "'a'" in str(dup_errors[0])
            assert result.find_by_text("dup-a") is not None
            assert result.find_by_text("dup-b") is not None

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

    def test_mounted_form_not_disposed_by_later_reactive_branch_failure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        dispose_calls = _spy_on_dispose(monkeypatch)
        committed: Signal[int] = Signal(5)
        flag: Signal[bool] = Signal(False)
        calls: list[dict[str, Any]] = []
        captured: dict[str, Any] = {}

        def branch(branch_ui: FlowUI) -> None:
            if flag.value:
                raise RuntimeError("after-mount-branch-boom")
            branch_ui.text("after-mount-branch-ok")

        @define_flow_component("unit-flow-form-after-mount-branch-host")
        def AfterMountBranchHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
                captured["form"] = form
                captured["form_id"] = id(form)
                ui.slider(name="rate", value=committed, min=0, max=10)
            ui.when(flag, branch)

        with _flow_captured_render(AfterMountBranchHost) as (result, errors):
            form = captured["form"]
            assert form.dirty.value is False
            dispose_calls.clear()
            flag.value = True
            assert any(isinstance(err, RuntimeError) and "after-mount-branch-boom" in str(err) for err in errors)
            assert captured["form_id"] not in dispose_calls
            draft: Any = form.drafts["rate"]
            draft.value = 9
            assert committed.value == 5
            assert form.dirty.value is True
            _click_button(result.body_node, "Apply")
            assert committed.value == 9
            assert calls == [{"rate": 9}]
            assert form.dirty.value is False

    def test_nested_parameter_form_raises(self) -> None:
        @define_flow_component("unit-flow-form-nested-host")
        def FormNestedHost(ui: FlowUI) -> None:
            with ui.parameter_form(), ui.parameter_form():
                ui.mount(div["nested-content"])

        with pytest.raises(WebComPyException), TestRenderer.render(FormNestedHost):
            pass


def _count_consumers(signal: Any) -> int:
    count = 0
    edge = getattr(signal, "consumers", None)
    while edge is not None:
        if getattr(edge, "active", True):
            count += 1
        edge = getattr(edge, "next_consumer", None)
    return count


def _make_fake_query_result(data: Any = None, error: Any = None, loading: bool = False) -> Any:
    async def refetch() -> Any:
        return data

    return SimpleNamespace(
        data=Signal(data),
        error=Signal(error),
        state=Signal(AsyncState.SUCCESS),
        is_loading=Signal(loading),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        refetch=refetch,
    )


def _editor_rows(body: Any) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for tbody in _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TBODY"):
        for tr in _find_all(tbody, lambda n: getattr(n, "nodeName", "").upper() == "TR"):
            cells: list[Any] = []
            for td in _find_all(tr, lambda n: getattr(n, "nodeName", "").upper() == "TD"):
                controls = _find_all(
                    td, lambda n: getattr(n, "nodeName", "").upper() in {"INPUT", "SELECT", "TEXTAREA"}
                )
                if controls:
                    cells.append(getattr(controls[0], "value", None))
                else:
                    cells.append((td.textContent or "").strip())
            rows.append(cells)
    return rows


def _edit_editor_cell(body: Any, row_index: int, col_index: int, text: str) -> None:
    tbodies = _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TBODY")
    trs = _find_all(tbodies[0], lambda n: getattr(n, "nodeName", "").upper() == "TR")
    tds = _find_all(trs[row_index], lambda n: getattr(n, "nodeName", "").upper() == "TD")
    controls = _find_all(
        tds[col_index], lambda n: getattr(n, "nodeName", "").upper() in {"INPUT", "SELECT", "TEXTAREA"}
    )
    control = controls[0]
    control.value = text
    with contextlib.suppress(Exception):
        control.setAttribute("value", text)
    control.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
    control.dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))


def _has_class_token(body: Any, token: str) -> bool:
    for node in _find_all(body, lambda n: getattr(n, "getAttribute", None) is not None):
        classes = node.getAttribute("class") or ""
        if token in classes.split():
            return True
    return False


_capture_counter = [0]


@contextlib.contextmanager
def _flow_captured_render(page: Any) -> Any:
    errors: list[Exception] = []
    _capture_counter[0] += 1

    @define_component(custom_element_name=f"unit-flow-capture-root-{_capture_counter[0]}")
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(page, parent_scope=ctx.di_scope) as result:
            yield result, errors
    finally:
        ctx.dispose()


class _SpyScheduler(FakeAsyncSchedulerPort):
    def __init__(self) -> None:
        super().__init__()
        self.scheduled_render: list[bool] = []

    def schedule(self, coro: Coroutine[Any, Any, Any], *, render: bool = False) -> asyncio.Task[Any]:
        self.scheduled_render.append(render)
        task = super().schedule(coro, render=render)
        original_cancel = task.cancel

        def _cancel_and_close(*_args: Any, **_kwargs: Any) -> Any:
            result = original_cancel()
            with contextlib.suppress(Exception):
                coro.close()
            return result

        cast("Any", task).cancel = _cancel_and_close
        return task

    def close_unawaited(self) -> None:
        for task in list(self._tasks):
            coro = getattr(task, "_coro", None)
            if coro is not None:
                with contextlib.suppress(Exception):
                    coro.close()
        for pending in list(self._coroutines):
            with contextlib.suppress(Exception):
                pending.close()
        self._coroutines.clear()
        self._render_coroutines.clear()


def _enable_flow_live_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    monkeypatch.setattr("webcompy.flow.is_live_client", lambda: True, raising=False)
    monkeypatch.setattr("webcompy.flow._is_live_client", lambda: True, raising=False)
    with contextlib.suppress(Exception):
        monkeypatch.setattr("webcompy.utils.is_live_client", lambda: True, raising=False)


def _dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


class TestFlowRawSignalInputs:
    def test_standard_inputs_auto_and_caller_signals_sync_dom(self) -> None:
        caller_text: Signal[str] = Signal("initial")
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-raw-text-host")
        def RawTextHost(ui: FlowUI) -> None:
            captured["caller"] = ui.text_input(value=caller_text)
            captured["auto"] = ui.text_input()
            captured["slider_auto"] = ui.slider(min=0, max=10)
            captured["number_auto"] = ui.number_input(min=0, max=10)
            captured["toggle_auto"] = ui.toggle()
            captured["checkbox_auto"] = ui.checkbox()

        with TestRenderer.render(RawTextHost) as result:
            assert captured["caller"] is caller_text
            assert isinstance(captured["auto"], Signal)
            assert captured["auto"].value == ""
            assert captured["slider_auto"].value == 0
            assert captured["number_auto"].value == 0
            assert captured["toggle_auto"].value is False
            assert captured["checkbox_auto"].value is False
            text_inputs = [n for n in _inputs(result.body_node) if n.getAttribute("type") == "text"]
            text_inputs[0].value = "hello"
            _dispatch(text_inputs[0], "input")
            _dispatch(text_inputs[0], "change")
            assert caller_text.value == "hello"
            range_inputs = [n for n in _inputs(result.body_node) if n.getAttribute("type") == "range"]
            range_inputs[0].value = "7"
            _dispatch(range_inputs[0], "input")
            assert captured["slider_auto"].value == 7

    def test_combobox_range_slider_code_input_value_and_on_change_bridging(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        combo_sig: Signal[str] = Signal("")
        combo_changes: list[Any] = []
        range_sig: Any = Signal((20, 80))
        range_changes: list[Any] = []
        code_sig: Signal[str] = Signal("")
        code_changes: list[Any] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-raw-bridges-host")
        def BridgesHost(ui: FlowUI) -> None:
            captured["combo"] = ui.combobox(
                value=combo_sig,
                options=[{"value": "apple", "label": "Apple"}, {"value": "banana", "label": "Banana"}],
                on_change=combo_changes.append,
            )
            captured["range"] = ui.range_slider(
                value=range_sig,
                min=0,
                max=100,
                step=1,
                on_change=range_changes.append,
                aria_label_low="Flow Low",
                aria_label_high="Flow High",
            )
            captured["code"] = ui.code_input(value=code_sig, on_change=code_changes.append)

        with TestRenderer.render(BridgesHost) as result:
            assert captured["combo"] is combo_sig
            assert captured["range"] is range_sig
            assert captured["code"] is code_sig
            body = result.body_node
            combos = _find_all(
                body, lambda n: getattr(n, "getAttribute", None) is not None and n.getAttribute("role") == "combobox"
            )
            search_inputs = _find_all(combos[0], lambda n: getattr(n, "nodeName", "").upper() == "INPUT")
            _dispatch(search_inputs[0], "click")
            options = _find_all(
                body, lambda n: getattr(n, "getAttribute", None) is not None and n.getAttribute("role") == "option"
            )
            banana = next(n for n in options if (n.textContent or "").strip() == "Banana")
            _dispatch(banana, "click")
            assert combo_sig.value == "banana"
            assert combo_changes == ["banana"]
            range_inputs = [
                n
                for n in _inputs(body)
                if n.getAttribute("type") == "range" and n.getAttribute("aria-label") == "Flow Low"
            ]
            range_inputs[0].value = "30"
            _dispatch(range_inputs[0], "input")
            assert range_sig.value == (30, 80)
            assert range_changes == [(30, 80)]
            areas = _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TEXTAREA")
            areas[0].value = "print(1)"
            _dispatch(areas[0], "input")
            _dispatch(areas[0], "change")
            assert code_sig.value == "print(1)"
            assert code_changes[-1] == "print(1)"


class TestFlowValidatorsOutsideParameterForm:
    def test_non_none_validators_outside_form_raise_including_empty(self) -> None:
        def make_host(tag: str, method: str, kwargs: dict[str, Any]) -> Any:
            @define_flow_component(tag)
            def Host(ui: FlowUI) -> None:
                any_ui: Any = ui
                getattr(any_ui, method)(**kwargs)

            return Host

        cases: list[tuple[str, str, dict[str, Any]]] = [
            ("unit-flow-val-slider-empty", "slider", {"validators": (), "min": 0, "max": 10}),
            ("unit-flow-val-slider-list", "slider", {"validators": [_too_small], "min": 0, "max": 10}),
            ("unit-flow-val-text-empty", "text_input", {"validators": ()}),
            ("unit-flow-val-combobox-empty", "combobox", {"validators": (), "options": []}),
            ("unit-flow-val-range-empty", "range_slider", {"validators": ()}),
            ("unit-flow-val-code-empty", "code_input", {"validators": ()}),
            (
                "unit-flow-val-editor-empty",
                "data_editor",
                {"value": [{"a": 1}], "validators": ()},
            ),
            ("unit-flow-val-select-empty", "select", {"validators": (), "options": ["a"]}),
            ("unit-flow-val-date-empty", "date_input", {"validators": ()}),
        ]
        for tag, method, kwargs in cases:
            with pytest.raises(WebComPyException), TestRenderer.render(make_host(tag, method, kwargs)):
                pass


_CLASS_NAME_CASES: list[tuple[str, tuple[Any, ...]]] = [
    ("mount", ("x",)),
    ("slot", ()),
    ("show", (True,)),
    ("when", (True, lambda _ui: None)),
    ("switch", (1, {})),
    ("each", ([], lambda _ui, _item: None)),
    ("parameter_form", ()),
    ("columns", (2,)),
    ("slider", ()),
    ("text_input", ()),
    ("input", ()),
    ("number_input", ()),
    ("toggle", ()),
    ("checkbox", ()),
    ("combobox", ()),
    ("range_slider", ()),
    ("code_input", ()),
    ("data_editor", ()),
    ("heading", ("hi",)),
    ("text", ("hi",)),
    ("code", ("hi",)),
    ("markdown", ("hi",)),
    ("math", ("x",)),
    ("figure", (b"x",)),
    ("json_viewer", ({},)),
    ("status_box", ("job",)),
    ("badge", ("new",)),
    ("alert", ("careful",)),
    ("progress", (1,)),
    ("spinner", ()),
    ("skeleton", ()),
    ("divider", ()),
    ("kbd", ("Ctrl",)),
    ("avatar", ()),
    ("button", ("Go",)),
    ("icon_button", ()),
    ("stat", ("label", 1)),
    ("metric", ("label", 1)),
    ("key_value", ({},)),
    ("empty_state", ("nothing",)),
    ("chip", ("tag",)),
    ("pagination", (1,)),
    ("link_button", ("Docs", "https://example.com")),
    ("theme_switch", ()),
    ("card", ()),
    ("stack", ()),
    ("container", ()),
    ("sidebar", ()),
    ("app_shell", ()),
    ("expander", ("more",)),
    ("grid", ()),
    ("chat_thread", ()),
    ("modal", ()),
    ("drawer", ()),
    ("tabs", ()),
    ("accordion", ()),
    ("split_pane", ()),
    ("select", ()),
    ("radio_group", ()),
    ("select_slider", ()),
    ("segmented_control", ()),
    ("date_input", ()),
    ("date_range_input", ()),
    ("time_input", ()),
    ("date_time_input", ()),
    ("color_input", ()),
    ("pills", ()),
    ("feedback", ()),
    ("textarea", ()),
    ("file_input", ()),
    ("file_dropzone", ()),
    ("file_uploader", ()),
    ("chat_input", ()),
    ("tooltip", ()),
    ("popover", ()),
    ("dropdown", ()),
    ("menu_button", ()),
    ("copy_button", ()),
    ("download_button", ()),
    ("tree_view", ()),
    ("breadcrumb", ()),
    ("stepper", ()),
    ("chat_message", ("hi",)),
    ("line_chart", ()),
    ("bar_chart", ()),
    ("area_chart", ()),
    ("scatter_chart", ()),
    ("audio_player", ()),
    ("video_player", ()),
    ("data_table", ([{"a": 1}],)),
    ("write", ("hi",)),
    ("write_stream", (["x"],)),
]


class TestFlowClsAndLegacyClass:
    def test_cls_forwarding_on_widget_layout_form_mount_and_write_stream(self) -> None:
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-cls-host")
        def ClsHost(ui: FlowUI) -> None:
            ui.slider(value=Signal(1), min=0, max=10, cls="flow-cls-slider")
            ui.select(value=Signal("a"), options=["a", "b"], cls="flow-cls-select")
            ui.text("cls-text-content", cls="flow-cls-text")
            with ui.columns(2, cls="flow-cls-columns"):
                ui.text("in-columns")
            with ui.card(cls="flow-cls-card"):
                ui.text("in-card")
            ui.mount(div["mounted-content"], cls="flow-cls-mount")
            captured["stream"] = ui.write_stream(iter(["streamed"]), cls="flow-cls-stream")

        @define_flow_component("unit-flow-cls-form-host")
        def ClsFormHost(ui: FlowUI) -> None:
            with ui.parameter_form(cls="flow-cls-form"):
                ui.slider(value=Signal(1), min=0, max=10)

        with TestRenderer.render(ClsHost) as result:
            body = result.body_node
            for token in (
                "flow-cls-slider",
                "flow-cls-select",
                "flow-cls-text",
                "flow-cls-columns",
                "flow-cls-card",
                "flow-cls-mount",
                "flow-cls-stream",
            ):
                assert _has_class_token(body, token), token
            assert captured["stream"].value == "streamed"
        with TestRenderer.render(ClsFormHost) as result:
            assert _has_class_token(result.body_node, "flow-cls-form")

    @pytest.mark.parametrize("method,args", _CLASS_NAME_CASES)
    def test_class_name_rejected_on_all_flow_methods(self, method: str, args: tuple[Any, ...]) -> None:
        tag = f"unit-flow-classname-{method.replace('_', '-')}"

        @define_flow_component(tag)
        def Host(ui: FlowUI) -> None:
            any_ui: Any = ui
            getattr(any_ui, method)(*args, class_name="legacy-x")

        with pytest.raises(TypeError), TestRenderer.render(Host):
            pass


class TestFlowDataEditorOutsideParameterForm:
    def test_field_signal_and_non_signal_returns(self) -> None:
        my_field = use_field(Signal([{"a": 1}]))
        committed: Signal[list[dict[str, Any]]] = Signal([{"a": 2}])
        seed_maps: list[dict[str, Any]] = [{"a": 3}]
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-outside-host")
        def OutsideHost(ui: FlowUI) -> None:
            captured["field_ret"] = ui.data_editor(field=my_field)
            captured["sig_ret"] = ui.data_editor(value=committed)
            captured["none_ret"] = ui.data_editor(value=None)
            captured["omitted_ret"] = ui.data_editor()
            captured["rows_ret"] = ui.data_editor(value=seed_maps)
            captured["dc_ret"] = ui.data_editor(value=[_UserRow(name="ada", age=36)])
            captured["td_ret"] = ui.data_editor(value=[_DictRow()])

        with TestRenderer.render(OutsideHost):
            assert captured["field_ret"] is my_field.value
            assert captured["sig_ret"] is committed
            assert isinstance(captured["none_ret"], Signal)
            assert captured["none_ret"].value == []
            assert isinstance(captured["omitted_ret"], Signal)
            assert captured["omitted_ret"].value == []
            assert captured["rows_ret"].value == [{"a": 3}]
            assert captured["rows_ret"].value[0] is not seed_maps[0]
            assert captured["dc_ret"].value == [{"name": "ada", "age": 36}]
            assert captured["td_ret"].value == [{"a": 3}]
            seed_maps[0]["a"] = 99
            assert captured["rows_ret"].value == [{"a": 3}]

    def test_query_result_ready_seed_and_clean_refetch(self) -> None:
        fake_qr = _make_fake_query_result(data=[{"name": "Alice"}])
        real_qr = _make_query_result([{"name": "Real"}])
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-ready-host")
        def ReadyHost(ui: FlowUI) -> None:
            captured["fake"] = ui.data_editor(value=fake_qr)
            captured["real"] = ui.data_editor(value=real_qr)

        with TestRenderer.render(ReadyHost) as result:
            assert captured["fake"].value == [{"name": "Alice"}]
            assert captured["real"].value == [{"name": "Real"}]
            assert _editor_rows(result.body_node)[0] == ["Alice"]
            fake_qr.data.value = [{"name": "Bob"}]
            assert captured["fake"].value == [{"name": "Bob"}]
            assert _editor_rows(result.body_node)[0] == ["Bob"]
            assert fake_qr.data.value == [{"name": "Bob"}]

    def test_query_result_valid_edit_isolation_and_callbacks(self) -> None:
        qr = _make_fake_query_result(data=[{"name": "Alice"}])
        changes: list[Any] = []
        diffs: list[Any] = []
        captured: dict[str, Any] = {}

        def on_change(rows: list[dict[str, Any]]) -> None:
            changes.append([dict(row) for row in rows])
            if rows:
                rows[0]["name"] = "MUTATED"

        @define_flow_component("unit-flow-editor-qr-edit-host")
        def EditHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(value=qr, on_change=on_change, on_diff=diffs.append)

        with TestRenderer.render(EditHost) as result:
            _edit_editor_cell(result.body_node, 0, 0, "Alicia")
            assert changes == [[{"name": "Alicia"}]]
            assert diffs
            assert diffs[-1]["edited"]
            assert captured["ret"].value == [{"name": "Alicia"}]
            assert qr.data.value == [{"name": "Alice"}]

    def test_query_result_dirty_refetch_preserves_valid_and_invalid_drafts(self) -> None:
        qr = _make_fake_query_result(data=[{"name": "Alice", "score": 1}])
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-dirty-host")
        def DirtyHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(
                value=qr,
                columns=[{"key": "name"}, {"key": "score", "editor_type": "number"}],
            )

        with TestRenderer.render(DirtyHost) as result:
            body = result.body_node
            _edit_editor_cell(body, 0, 0, "Alicia")
            assert captured["ret"].value == [{"name": "Alicia", "score": 1}]
            qr.data.value = [{"name": "Bob", "score": 2}]
            assert captured["ret"].value == [{"name": "Alicia", "score": 1}]
            assert _editor_rows(body)[0] == ["Alicia", "1"]
            _edit_editor_cell(body, 0, 1, "abc")
            assert _editor_rows(body)[0] == ["Alicia", "abc"]
            qr.data.value = [{"name": "Carol", "score": 3}]
            assert captured["ret"].value == [{"name": "Alicia", "score": 1}]
            assert _editor_rows(body)[0] == ["Alicia", "abc"]

    def test_query_result_clean_transitions_sync_empty_and_transient_dirty_preserves(self) -> None:
        clean_qr = _make_fake_query_result(data=[{"name": "Alice"}])
        clean_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-clean-host")
        def CleanHost(ui: FlowUI) -> None:
            clean_cap["ret"] = ui.data_editor(value=clean_qr)

        with TestRenderer.render(CleanHost):
            ret = clean_cap["ret"]
            assert ret.value == [{"name": "Alice"}]
            clean_qr.is_loading.value = True
            assert ret.value == []
            clean_qr.is_loading.value = False
            assert ret.value == [{"name": "Alice"}]
            clean_qr.error.value = RuntimeError("transient-clean")
            assert ret.value == []
            clean_qr.error.value = None
            assert ret.value == [{"name": "Alice"}]
            clean_qr.data.value = None
            assert ret.value == []
            clean_qr.data.value = [{"name": "Bob"}]
            assert ret.value == [{"name": "Bob"}]

        dirty_qr = _make_fake_query_result(data=[{"name": "Alice"}])
        dirty_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-transient-host")
        def TransientHost(ui: FlowUI) -> None:
            dirty_cap["ret"] = ui.data_editor(value=dirty_qr)

        with TestRenderer.render(TransientHost) as result:
            body = result.body_node
            _edit_editor_cell(body, 0, 0, "Alicia")
            dirty_cap["ret"].value = [{"name": "Alicia"}]
            dirty_qr.error.value = RuntimeError("transient-dirty")
            assert dirty_cap["ret"].value == [{"name": "Alicia"}]
            dirty_qr.is_loading.value = True
            assert dirty_cap["ret"].value == [{"name": "Alicia"}]
            dirty_qr.error.value = None
            assert dirty_cap["ret"].value == [{"name": "Alicia"}]
            dirty_qr.is_loading.value = False
            assert dirty_cap["ret"].value == [{"name": "Alicia"}]
            assert _editor_rows(body)[0] == ["Alicia"]

    def test_query_result_reset_token_ready_reverts_and_nonready_syncs_empty(self) -> None:
        qr = _make_fake_query_result(data=[{"name": "Alice"}])
        reset: Signal[Any] = Signal(0)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-reset-host")
        def ResetHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(value=qr, reset_token=reset)

        with TestRenderer.render(ResetHost) as result:
            body = result.body_node
            ret = captured["ret"]
            _edit_editor_cell(body, 0, 0, "Alicia")
            qr.data.value = [{"name": "Bob"}]
            assert ret.value == [{"name": "Alicia"}]
            reset.value = 1
            assert ret.value == [{"name": "Bob"}]
            assert _editor_rows(body)[0] == ["Bob"]
            _edit_editor_cell(body, 0, 0, "Bobby")
            qr.is_loading.value = True
            assert ret.value == [{"name": "Bobby"}]
            reset.value = 2
            assert ret.value == []
            qr.is_loading.value = False
            assert ret.value == [{"name": "Bob"}]
            _edit_editor_cell(body, 0, 0, "Bobby")
            qr.error.value = RuntimeError("reset-error")
            assert ret.value == [{"name": "Bobby"}]
            reset.value = 3
            assert ret.value == []
            qr.error.value = None
            assert ret.value == [{"name": "Bob"}]
            _edit_editor_cell(body, 0, 0, "Bobby")
            qr.data.value = None
            assert ret.value == [{"name": "Bobby"}]
            reset.value = 4
            assert ret.value == []
            qr.data.value = [{"name": "Alice"}]
            assert ret.value == [{"name": "Alice"}]

    def test_query_result_live_invalid_and_failed_row_key_sync_empty_and_report_once(self) -> None:
        qr = _make_fake_query_result(data=[{"id": 1, "name": "Alice"}])
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-invalid-live-host")
        def InvalidLiveHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(value=qr, row_key="id")

        with _flow_captured_render(InvalidLiveHost) as (result, errors):
            body = result.body_node
            ret = captured["ret"]
            assert ret.value == [{"id": 1, "name": "Alice"}]
            _edit_editor_cell(body, 0, 1, "Alicia")
            errors.clear()
            qr.data.value = "bad"
            assert ret.value == []
            assert len([e for e in errors if isinstance(e, TypeError)]) == 1
            qr.data.value = [{"id": 1, "name": "Bob"}]
            assert ret.value == [{"id": 1, "name": "Bob"}]
            errors.clear()
            qr.data.value = [{"id": 1, "name": "X"}, {"id": 1, "name": "Y"}]
            assert ret.value == []
            assert len([e for e in errors if isinstance(e, ValueError)]) == 1

        reset_qr = _make_fake_query_result(data=[{"id": 1, "name": "Alice"}])
        reset: Signal[Any] = Signal(0)
        reset_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-rowkey-reset-host")
        def RowKeyResetHost(ui: FlowUI) -> None:
            reset_cap["ret"] = ui.data_editor(value=reset_qr, row_key="id", reset_token=reset)

        with _flow_captured_render(RowKeyResetHost) as (result, errors):
            body = result.body_node
            _edit_editor_cell(body, 0, 1, "Alicia")
            errors.clear()
            reset_qr.data.value = [{"id": 1, "name": "X"}, {"id": 1, "name": "Y"}]
            assert [e for e in errors if isinstance(e, ValueError)] == []
            assert reset_cap["ret"].value == [{"id": 1, "name": "Alicia"}]
            reset.value = 1
            assert reset_cap["ret"].value == []
            assert len([e for e in errors if isinstance(e, ValueError)]) == 1

    def test_query_result_initial_deferred_seeds_empty_without_reporting(self) -> None:
        error_qr = _make_fake_query_result(data="bad", error=RuntimeError("initial"), loading=True)
        error_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-deferred-error-host")
        def DeferredErrorHost(ui: FlowUI) -> None:
            error_cap["ret"] = ui.data_editor(value=error_qr)

        with _flow_captured_render(DeferredErrorHost) as (_result, errors):
            assert error_cap["ret"].value == []
            assert [e for e in errors if isinstance(e, TypeError)] == []
            error_qr.is_loading.value = False
            assert [e for e in errors if isinstance(e, TypeError)] == []
            error_qr.error.value = None
            assert error_cap["ret"].value == []
            assert len([e for e in errors if isinstance(e, TypeError)]) == 1

        loading_qr = _make_fake_query_result(data="bad", loading=True)
        loading_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-deferred-loading-host")
        def DeferredLoadingHost(ui: FlowUI) -> None:
            loading_cap["ret"] = ui.data_editor(value=loading_qr)

        with _flow_captured_render(DeferredLoadingHost) as (_result, errors):
            assert loading_cap["ret"].value == []
            assert [e for e in errors if isinstance(e, TypeError)] == []
            loading_qr.is_loading.value = False
            assert loading_cap["ret"].value == []
            assert len([e for e in errors if isinstance(e, TypeError)]) == 1

    def test_query_result_materialization_failures_leak_no_observers(self) -> None:
        def assert_no_observers(qr: Any, reset: Any = None) -> None:
            assert _count_consumers(qr.data) == 0
            assert _count_consumers(qr.error) == 0
            assert _count_consumers(qr.is_loading) == 0
            if reset is not None:
                assert _count_consumers(reset) == 0

        bad_num_qr = _make_fake_query_result(data=[{"name": "Alice"}])
        bad_reset: Signal[Any] = Signal(0)
        bad_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-bad-numrows-host")
        def BadNumRowsHost(ui: FlowUI) -> None:
            bad_cap["ret"] = ui.data_editor(value=bad_num_qr, num_rows="bad", reset_token=bad_reset)

        with pytest.raises(ValueError), TestRenderer.render(BadNumRowsHost):
            pass
        assert_no_observers(bad_num_qr, bad_reset)

        bad_key_qr = _make_fake_query_result(data=[{"name": "Alice"}])
        bad_key_reset: Signal[Any] = Signal(0)

        @define_flow_component("unit-flow-editor-qr-bad-rowkey-host")
        def BadRowKeyHost(ui: FlowUI) -> None:
            ui.data_editor(value=bad_key_qr, row_key=cast("Any", 123), reset_token=bad_key_reset)

        with pytest.raises(TypeError), TestRenderer.render(BadRowKeyHost):
            pass
        assert_no_observers(bad_key_qr, bad_key_reset)

        missing_key_qr = _make_fake_query_result(data=[{"name": "Alice"}])

        @define_flow_component("unit-flow-editor-qr-missing-key-host")
        def MissingKeyHost(ui: FlowUI) -> None:
            ui.data_editor(value=missing_key_qr, row_key="missing-column")

        with pytest.raises(ValueError), TestRenderer.render(MissingKeyHost):
            pass
        assert_no_observers(missing_key_qr)

        invalid_qr = _make_fake_query_result(data="bad")
        invalid_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-invalid-data-host")
        def InvalidDataHost(ui: FlowUI) -> None:
            invalid_cap["ret"] = ui.data_editor(value=invalid_qr)

        with pytest.raises(TypeError), TestRenderer.render(InvalidDataHost):
            pass
        assert invalid_cap["ret"].value == []
        assert_no_observers(invalid_qr)

    def test_query_result_unmount_detaches_observers(self) -> None:
        qr = _make_fake_query_result(data=[{"name": "Alice"}])
        cond: Signal[bool] = Signal(True)
        reset: Signal[Any] = Signal(0)
        changes: list[Any] = []
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-qr-unmount-host")
        def UnmountHost(ui: FlowUI) -> None:
            def branch(branch_ui: FlowUI) -> None:
                captured["ret"] = branch_ui.data_editor(value=qr, reset_token=reset, on_change=changes.append)

            ui.when(cond, branch)

        with _flow_captured_render(UnmountHost) as (_result, errors):
            ret = captured["ret"]
            assert ret.value == [{"name": "Alice"}]
            assert _count_consumers(reset) >= 1
            cond.value = False
            assert _count_consumers(qr.data) == 0
            assert _count_consumers(qr.error) == 0
            assert _count_consumers(qr.is_loading) == 0
            assert _count_consumers(reset) == 0
            change_count = len(changes)
            errors.clear()
            qr.data.value = "bad"
            qr.error.value = RuntimeError("after unmount")
            reset.value = 99
            assert ret.value == [{"name": "Alice"}]
            assert len(changes) == change_count
            assert [e for e in errors if isinstance(e, TypeError)] == []


def _table_checkboxes(body: Any) -> list[Any]:
    boxes: list[Any] = []
    for tbody in _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TBODY"):
        for node in _find_all(tbody, lambda n: getattr(n, "nodeName", "").upper() == "INPUT"):
            if (node.getAttribute("type") or "").lower() == "checkbox":
                boxes.append(node)
    return boxes


def _select_table_row(body: Any, index: int, selected: bool = True) -> None:
    checkbox = _table_checkboxes(body)[index]
    checkbox.checked = selected
    _dispatch(checkbox, "click")
    _dispatch(checkbox, "change")


class TestFlowWrappersAndAliases:
    def test_toggle_renders_switch_and_switch_runs_control_flow(self) -> None:
        toggle_sig: Signal[bool] = Signal(True)
        cond: Signal[bool] = Signal(True)
        captured: dict[str, Any] = {}

        def then_branch(branch_ui: FlowUI) -> None:
            branch_ui.mount(div["flow-toggle-switch-branch"])

        @define_flow_component("unit-flow-toggle-host")
        def ToggleHost(ui: FlowUI) -> None:
            captured["ret"] = ui.toggle(value=toggle_sig)
            ui.switch(cond, {True: then_branch})

        with TestRenderer.render(ToggleHost) as result:
            assert captured["ret"] is toggle_sig
            assert result.query_selector("webcompy-switch") is not None
            assert result.find_by_text("flow-toggle-switch-branch") is not None
            cond.value = False
            assert result.find_by_text("flow-toggle-switch-branch") is None

    def test_link_button_label_default_slot_and_href(self) -> None:
        @define_flow_component("unit-flow-link-host")
        def LinkHost(ui: FlowUI) -> None:
            ui.link_button("Docs", "https://example.com")

        with TestRenderer.render(LinkHost) as result:
            assert result.query_selector("webcompy-link-button") is not None
            anchor = result.query_selector("a")
            assert anchor is not None
            assert anchor.getAttribute("href") == "https://example.com"
            assert "Docs" in (anchor.textContent or "")

    def test_streamlit_aliases_metric_columns_expander_file_uploader(self) -> None:
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-aliases-host")
        def AliasesHost(ui: FlowUI) -> None:
            ui.metric("Revenue", "42", delta="+1")
            with ui.columns(2):
                ui.text("alias-column-content")
            with ui.expander("More details"):
                ui.text("alias-expander-content")
            captured["files"] = ui.file_uploader()

        with TestRenderer.render(AliasesHost) as result:
            html_text = result.to_html()
            assert "webcompy-stat" in html_text
            assert "Revenue" in html_text
            assert "42" in html_text
            assert "webcompy-grid" in html_text
            assert "alias-column-content" in html_text
            assert "webcompy-collapse" in html_text
            assert "More details" in html_text
            assert "alias-expander-content" not in html_text
            assert "webcompy-file-dropzone" in html_text
            assert isinstance(captured["files"], Signal)
            _click_button(result.body_node, "More details")
            assert "alias-expander-content" in result.to_html()


class TestFlowDataTableSelection:
    def test_data_table_overloads_and_invalid_selection(self) -> None:
        rows = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}, {"id": 3, "name": "Charlie"}]
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-table-none-host")
        def NoneHost(ui: FlowUI) -> None:
            captured["none"] = ui.data_table(rows)

        with TestRenderer.render(NoneHost) as result:
            assert captured["none"] is None
            assert "Alice" in result.to_html()
            assert _table_checkboxes(result.body_node) == []

        @define_flow_component("unit-flow-table-single-host")
        def SingleHost(ui: FlowUI) -> None:
            captured["single"] = ui.data_table(rows, selection="single", row_key="id")

        with TestRenderer.render(SingleHost) as result:
            single = captured["single"]
            assert isinstance(single, Signal)
            assert single.value is None
            _select_table_row(result.body_node, 1)
            assert single.value == 2
            _select_table_row(result.body_node, 0)
            assert single.value == 1

        @define_flow_component("unit-flow-table-multi-host")
        def MultiHost(ui: FlowUI) -> None:
            captured["multi"] = ui.data_table(rows, selection="multi", row_key="id")

        with TestRenderer.render(MultiHost) as result:
            multi = captured["multi"]
            assert isinstance(multi, Signal)
            assert multi.value == []
            _select_table_row(result.body_node, 0)
            _select_table_row(result.body_node, 2)
            assert set(multi.value) == {1, 3}

        @define_flow_component("unit-flow-table-multi-rows-host")
        def MultiRowsHost(ui: FlowUI) -> None:
            captured["multi_rows"] = ui.data_table(rows, selection="multi")

        with TestRenderer.render(MultiRowsHost) as result:
            multi_rows = captured["multi_rows"]
            assert isinstance(multi_rows, Signal)
            _select_table_row(result.body_node, 1)
            assert multi_rows.value == [{"id": 2, "name": "Bob"}]
            _select_table_row(result.body_node, 0)
            assert {row["id"] for row in multi_rows.value} == {1, 2}
            assert all(isinstance(row, dict) for row in multi_rows.value)

        @define_flow_component("unit-flow-table-bad-host")
        def BadHost(ui: FlowUI) -> None:
            any_ui: Any = ui
            any_ui.data_table(rows, selection="bad")

        with pytest.raises(ValueError), TestRenderer.render(BadHost):
            pass


class TestFlowWrite:
    def test_write_dispatches_by_type(self) -> None:
        qr = _make_fake_query_result(data=[{"a": 1}])

        @define_flow_component("unit-flow-write-host")
        def WriteHost(ui: FlowUI) -> None:
            ui.write(div["write-element-content"])
            ui.write(qr)
            ui.write([{"a": 1}])
            ui.write("# Write Heading")
            ui.write({"key": "value"})
            ui.write(b"not-really-an-image")
            ui.write([1, 2, 3])
            ui.write([])

        with TestRenderer.render(WriteHost) as result:
            html_text = result.to_html()
            assert "write-element-content" in html_text
            assert "webcompy-data-table" in html_text
            assert "webcompy-markdown" in html_text
            assert "Write Heading" in html_text
            assert "webcompy-json-viewer" in html_text
            assert "webcompy-figure" in html_text
            assert "webcompy-text" in html_text
            assert "[1, 2, 3]" in html_text

    def test_write_query_result_without_importing_webcompy_data(self) -> None:
        script = (
            "import sys\n"
            "from types import SimpleNamespace\n"
            "from webcompy.aio import AsyncState\n"
            "from webcompy.flow import FlowUI, define_flow_component\n"
            "from webcompy.signal import Signal\n"
            "from webcompy_testing import TestRenderer\n"
            "async def refetch():\n"
            "    return [{'a': 1}]\n"
            "qr = SimpleNamespace(data=Signal([{'a': 1}]), error=Signal(None), "
            "state=Signal(AsyncState.SUCCESS), is_loading=Signal(False), "
            "is_fetching=Signal(False), is_stale=Signal(False), refetch=refetch)\n"
            "@define_flow_component('lazy-qr-write-host')\n"
            "def Host(ui):\n"
            "    ui.write(qr)\n"
            "with TestRenderer.render(Host) as result:\n"
            "    html = result.to_html()\n"
            "assert 'webcompy-data-table' in html, html\n"
            "assert 'webcompy.data' not in sys.modules, [m for m in sys.modules if m.startswith('webcompy.data')]\n"
            "print('ok')\n"
        )
        repo_root = Path(__file__).resolve().parents[2]
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert "ok" in completed.stdout


class TestFlowWriteStream:
    def test_sync_eager_in_both_contexts_and_non_str_stringified(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def make_host(tag: str, spy: _SpyScheduler, captured: dict[str, Any]) -> Any:
            @define_flow_component(tag)
            def SyncHost(ui: FlowUI) -> None:
                provide(ASYNC_SCHEDULER_PORT_KEY, spy)
                captured["ret"] = ui.write_stream(iter([1, "x", 2.5]))

            return SyncHost

        for live in (False, True):
            spy = _SpyScheduler()
            captured: dict[str, Any] = {}
            tag = "unit-flow-stream-sync-live-host" if live else "unit-flow-stream-sync-host"
            if live:
                _enable_flow_live_client(monkeypatch)

            with TestRenderer.render(make_host(tag, spy, captured)) as result:
                assert captured["ret"].value == "1x2.5"
                assert "1x2.5" in result.to_html()
                assert "webcompy-markdown" in result.to_html()
                assert spy.scheduled_render == []
            spy.close_unawaited()

    def test_async_live_scheduled_render_false_and_nonlive_empty_unscheduled(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        started: list[int] = []

        async def live_stream() -> Any:
            started.append(1)
            yield "a"
            yield 1
            yield "b"

        live_spy = _SpyScheduler()
        live_cap: dict[str, Any] = {}
        _enable_flow_live_client(monkeypatch)

        @define_flow_component("unit-flow-stream-async-live-host")
        def LiveHost(ui: FlowUI) -> None:
            provide(ASYNC_SCHEDULER_PORT_KEY, live_spy)
            live_cap["ret"] = ui.write_stream(live_stream())

        with TestRenderer.render(LiveHost) as result:
            assert live_spy.scheduled_render == [False]
            assert live_cap["ret"].value == ""
            run_sync(live_spy.drain())
            assert started == [1]
            assert live_cap["ret"].value == "a1b"
            assert "a1b" in result.to_html()
        live_spy.close_unawaited()

        monkeypatch.undo()
        nonlive_started: list[int] = []

        async def nonlive_stream() -> Any:
            nonlive_started.append(1)
            yield "never"

        nonlive_spy = _SpyScheduler()
        nonlive_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-stream-async-nonlive-host")
        def NonLiveHost(ui: FlowUI) -> None:
            provide(ASYNC_SCHEDULER_PORT_KEY, nonlive_spy)
            nonlive_cap["ret"] = ui.write_stream(nonlive_stream())

        with TestRenderer.render(NonLiveHost) as result:
            assert nonlive_spy.scheduled_render == []
            assert nonlive_cap["ret"].value == ""
            assert nonlive_started == []
            assert "never" not in result.to_html()
        nonlive_spy.close_unawaited()

    def test_sync_and_async_midstream_errors_retain_chunks_and_report(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def sync_stream() -> Any:
            yield "a"
            raise RuntimeError("sync-stream-boom")

        sync_cap: dict[str, Any] = {}

        @define_flow_component("unit-flow-stream-sync-error-host")
        def SyncErrorHost(ui: FlowUI) -> None:
            sync_cap["ret"] = ui.write_stream(sync_stream())

        with _flow_captured_render(SyncErrorHost) as (result, errors):
            assert sync_cap["ret"].value == "a"
            assert "a" in result.to_html()
            assert len([e for e in errors if isinstance(e, RuntimeError)]) == 1

        async def async_stream() -> Any:
            yield "a"
            raise RuntimeError("async-stream-boom")

        spy = _SpyScheduler()
        async_cap: dict[str, Any] = {}
        _enable_flow_live_client(monkeypatch)

        @define_flow_component("unit-flow-stream-async-error-host")
        def AsyncErrorHost(ui: FlowUI) -> None:
            provide(ASYNC_SCHEDULER_PORT_KEY, spy)
            async_cap["ret"] = ui.write_stream(async_stream())

        with _flow_captured_render(AsyncErrorHost) as (result, errors):
            run_sync(spy.drain())
            assert async_cap["ret"].value == "a"
            assert len([e for e in errors if isinstance(e, RuntimeError)]) == 1
        spy.close_unawaited()

    def test_async_cancelled_error_exits_cleanly_and_unmount_cancels(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def cancelled_stream() -> Any:
            yield "a"
            raise asyncio.CancelledError()

        spy = _SpyScheduler()
        cap: dict[str, Any] = {}
        _enable_flow_live_client(monkeypatch)

        @define_flow_component("unit-flow-stream-cancelled-host")
        def CancelledHost(ui: FlowUI) -> None:
            provide(ASYNC_SCHEDULER_PORT_KEY, spy)
            cap["ret"] = ui.write_stream(cancelled_stream())

        with _flow_captured_render(CancelledHost) as (_result, errors):
            run_sync(spy.drain())
            assert cap["ret"].value == "a"
            assert errors == []
        spy.close_unawaited()

        cond: Signal[bool] = Signal(True)
        unmount_spy = _SpyScheduler()
        unmount_cap: dict[str, Any] = {}

        async def unmount_stream() -> Any:
            yield "late-chunk"

        @define_flow_component("unit-flow-stream-unmount-host")
        def UnmountHost(ui: FlowUI) -> None:
            def branch(branch_ui: FlowUI) -> None:
                provide(ASYNC_SCHEDULER_PORT_KEY, unmount_spy)
                unmount_cap["ret"] = branch_ui.write_stream(unmount_stream())

            ui.when(cond, branch)

        with _flow_captured_render(UnmountHost) as (_result, errors):
            try:
                assert unmount_spy.scheduled_render == [False]
                cond.value = False
                run_sync(unmount_spy.drain())
                assert unmount_cap["ret"].value == ""
                assert errors == []
            finally:
                unmount_spy.close_unawaited()

    def test_async_scheduler_failure_reports_error_and_closes_coroutine(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured_coros: list[Coroutine[Any, Any, Any]] = []
        scheduled_render: list[bool] = []

        class FailingScheduler(FakeAsyncSchedulerPort):
            def schedule(self, coro: Coroutine[Any, Any, Any], *, render: bool = False) -> asyncio.Task[Any]:
                scheduled_render.append(render)
                captured_coros.append(coro)
                raise RuntimeError("scheduler-boom")

        _enable_flow_live_client(monkeypatch)
        cap: dict[str, Any] = {}

        async def stream() -> Any:
            yield "never"

        @define_flow_component("unit-flow-stream-scheduler-failure-host")
        def SchedulerFailureHost(ui: FlowUI) -> None:
            provide(ASYNC_SCHEDULER_PORT_KEY, FailingScheduler())
            cap["ret"] = ui.write_stream(stream())

        with _flow_captured_render(SchedulerFailureHost) as (_result, errors):
            assert cap["ret"].value == ""
            assert scheduled_render == [False]
            assert len(captured_coros) == 1
            assert inspect.getcoroutinestate(captured_coros[0]) == inspect.CORO_CLOSED
            assert len([e for e in errors if isinstance(e, RuntimeError) and "scheduler-boom" in str(e)]) == 1


class TestRound2ReviewRegressions:
    def test_user_on_after_rendering_hook_does_not_overwrite_form_mounted_marker(self) -> None:
        hook_calls: list[str] = []
        flag: Signal[bool] = Signal(False)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-hook-chain-host")
        def HookChainHost(ui: FlowUI, context: ComponentContext[None]) -> None:
            context.on_after_rendering(lambda: hook_calls.append("user-after"))
            with ui.parameter_form() as form:
                captured["form"] = form
                captured["committed"] = ui.number_input(name="qty", value=5)

            def _failing_branch(_branch: FlowUI) -> None:
                raise RuntimeError("branch-boom")

            ui.when(flag, _failing_branch)

        with _flow_captured_render(HookChainHost) as (_result, errors):
            assert hook_calls == ["user-after"]
            form = captured["form"]
            orig_dispose = form.dispose
            dispose_calls: list[str] = []

            def _spy_dispose() -> None:
                dispose_calls.append("disposed")
                orig_dispose()

            form.dispose = _spy_dispose
            flag.value = True
            assert len([e for e in errors if isinstance(e, RuntimeError) and "branch-boom" in str(e)]) == 1
            assert dispose_calls == []
            assert form.dirty.value is False
            form.drafts["qty"].value = 9
            assert form.dirty.value is True
            form.apply()
            assert captured["committed"].value == 9

    def test_combobox_multiple_signal_true_defaults_to_empty_list(self) -> None:
        multiple_sig: Signal[bool] = Signal(True)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-combobox-multiple-sig-host")
        def ComboMultipleSigHost(ui: FlowUI) -> None:
            captured["val"] = ui.combobox(options=["a", "b"], multiple=multiple_sig)

        with TestRenderer.render(ComboMultipleSigHost):
            assert captured["val"].value == []

    def test_parameter_form_shallow_copies_mutable_initial_values(self) -> None:
        committed_list: Signal[list[str]] = Signal(["a"])
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-mutable-copy-host")
        def MutableCopyHost(ui: FlowUI) -> None:
            with ui.parameter_form() as form:
                captured["form"] = form
                captured["val"] = ui.combobox(name="tags", options=["a", "b"], multiple=True, value=committed_list)

        with TestRenderer.render(MutableCopyHost):
            draft = captured["form"].drafts["tags"]
            assert draft.value == ["a"]
            assert draft.value is not committed_list.value
            draft.value.append("b")
            assert committed_list.value == ["a"]


_SCI_FLOW_FIGURE_PNG = b"\x89PNG\r\n\x1a\nflow-figure-payload"
_SCI_FLOW_PIL_PNG = b"\x89PNG\r\n\x1a\nflow-pil-image-payload"


class _SciFlowNdarray:
    """Fake NumPy-like ndarray exposing ndim, shape and tolist."""

    def __init__(self, data: Any, *, ndim: int, shape: tuple[int, ...]) -> None:
        self._data = data
        self.ndim = ndim
        self.shape = shape
        self.dtype = "float64"

    def tolist(self) -> Any:
        """Return the nested Python payload."""
        return self._data

    def __len__(self) -> int:
        """Return the length of the first axis."""
        return int(self.shape[0]) if self.shape else 0

    def __iter__(self) -> Any:
        """Iterate over the first axis."""
        if self.ndim == 0:
            return iter(())
        return iter(self.tolist())

    def __getitem__(self, index: Any) -> Any:
        """Index into the nested payload."""
        return self.tolist()[index]


class _SciFlowPyArrowTable:
    """Fake PyArrow Table with to_pylist and column_names."""

    def __init__(self, rows: list[dict[str, Any]], column_names: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.column_names = list(column_names)
        self.slice_calls: list[tuple[int, int | None]] = []

    def to_pylist(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def slice(self, offset: int = 0, length: int | None = None) -> _SciFlowPyArrowTable:
        """Record the slice and return a sliced copy."""
        self.slice_calls.append((offset, length))
        end = None if length is None else offset + length
        return _SciFlowPyArrowTable(self._rows[offset:end], self.column_names)


class _SciFlowArrowTableBytes:
    """Fake ArrowTableBytes wrapper with to_pyarrow and bytes data."""

    def __init__(self, table: _SciFlowPyArrowTable) -> None:
        self.data = b"fake-arrow-ipc-bytes"
        self._table = table

    def to_pyarrow(self) -> _SciFlowPyArrowTable:
        """Return the wrapped fake PyArrow table."""
        return self._table


class _SciFlowPolarsFrame:
    """Fake polars DataFrame with to_dicts, columns and head."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []

    def to_dicts(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def head(self, n: int = 5) -> _SciFlowPolarsFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciFlowPolarsFrame(self._rows[:n], self.columns)


class _SciFlowPandasIloc:
    """Fake pandas iloc indexer returning sliced frame copies."""

    def __init__(self, parent: _SciFlowPandasFrame) -> None:
        self._parent = parent

    def __getitem__(self, index: Any) -> _SciFlowPandasFrame:
        """Record the slice and return a sliced frame copy."""
        self._parent.iloc_slices.append(index)
        return _SciFlowPandasFrame(self._parent._rows[index], self._parent.columns)


class _SciFlowPandasFrame:
    """Fake pandas DataFrame with to_dict, columns, iterrows and dtypes."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []
        self.iloc_slices: list[Any] = []

    @property
    def dtypes(self) -> dict[str, str]:
        """Return a fake dtype mapping."""
        return {name: "int64" for name in self.columns}

    def iterrows(self) -> Any:
        """Yield index and row pairs."""
        for index, row in enumerate(self._rows):
            yield index, dict(row)

    def to_dict(self, orient: str = "dict") -> Any:
        """Return records or a columnar mapping depending on orient."""
        if orient == "records":
            return [dict(row) for row in self._rows]
        return {name: [row.get(name) for row in self._rows] for name in self.columns}

    def head(self, n: int = 5) -> _SciFlowPandasFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciFlowPandasFrame(self._rows[:n], self.columns)

    @property
    def iloc(self) -> _SciFlowPandasIloc:
        """Return the fake iloc indexer."""
        return _SciFlowPandasIloc(self)


class _SciFlowFigure:
    """Fake Matplotlib Figure recording every savefig call."""

    def __init__(self, payload: bytes = _SCI_FLOW_FIGURE_PNG) -> None:
        self._payload = payload
        self.savefig_calls: list[dict[str, Any]] = []

    def savefig(
        self,
        buf: Any = None,
        format: str | None = None,
        dpi: int | None = None,
        bbox_inches: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Record the call and write PNG bytes to the buffer."""
        self.savefig_calls.append({"format": format, "dpi": dpi, "bbox_inches": bbox_inches, **kwargs})
        if buf is not None and hasattr(buf, "write"):
            buf.write(self._payload)


class _SciFlowAxes:
    """Fake Matplotlib Axes exposing its owning figure."""

    def __init__(self, figure: _SciFlowFigure) -> None:
        self.figure = figure


class _SciFlowPilImage:
    """Fake PIL Image recording every save call."""

    def __init__(self, payload: bytes = _SCI_FLOW_PIL_PNG, size: tuple[int, int] = (2, 2), mode: str = "RGB") -> None:
        self._payload = payload
        self.size = size
        self.mode = mode
        self.save_calls: list[dict[str, Any]] = []

    def save(self, buf: Any = None, format: str | None = None, **kwargs: Any) -> None:
        """Record the call and write PNG bytes to the buffer."""
        self.save_calls.append({"format": format, **kwargs})
        if buf is not None and hasattr(buf, "write"):
            buf.write(self._payload)


def _sci_flow_write_host(tag: str, value: Any) -> Any:
    @define_flow_component(tag)
    def Host(ui: FlowUI) -> None:
        ui.write(value)

    return Host


def _sci_flow_headers(body: Any) -> list[str]:
    return [
        (node.textContent or "").strip()
        for node in _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TH")
    ]


def _sci_flow_marker_count(body: Any) -> int:
    return len(
        _find_all(
            body,
            lambda n: getattr(n, "getAttribute", None) is not None and n.getAttribute("tabindex") == "0",
        )
    )


def _sci_flow_rows() -> list[dict[str, Any]]:
    return [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]


@pytest.mark.spec("REQ-FLOW-011")
class TestFlowWriteScientificDispatch:
    """FlowUI.write dispatches scientific objects by duck type."""

    def test_write_pandas_dataframe_mock_dispatches_data_table(self) -> None:
        frame = _SciFlowPandasFrame(_sci_flow_rows(), ["id", "name"])
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-pandas-host", frame)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_write_polars_dataframe_mock_dispatches_data_table(self) -> None:
        frame = _SciFlowPolarsFrame(_sci_flow_rows(), ["id", "name"])
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-polars-host", frame)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_write_pyarrow_table_mock_dispatches_data_table(self) -> None:
        table = _SciFlowPyArrowTable(_sci_flow_rows(), ["id", "name"])
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-pyarrow-host", table)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_write_arrow_table_bytes_mock_dispatches_data_table(self) -> None:
        wrapped = _SciFlowArrowTableBytes(_SciFlowPyArrowTable(_sci_flow_rows(), ["id", "name"]))
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-arrow-bytes-host", wrapped)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_write_1d_ndarray_mock_dispatches_data_table_with_value_header(self) -> None:
        array = _SciFlowNdarray([10, 20, 30], ndim=1, shape=(3,))
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-ndarray-1d-host", array)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert "value" in _sci_flow_headers(result.body_node)
            assert _editor_rows(result.body_node) == [["10"], ["20"], ["30"]]

    def test_write_2d_ndarray_mock_dispatches_data_table_with_generated_headers(self) -> None:
        array = _SciFlowNdarray([[1, 2], [3, 4]], ndim=2, shape=(2, 2))
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-ndarray-2d-host", array)) as result:
            assert "webcompy-data-table" in result.to_html()
            assert {"col_0", "col_1"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == [["1", "2"], ["3", "4"]]

    def test_write_0d_ndarray_mock_dispatches_text_not_data_table(self) -> None:
        array = _SciFlowNdarray(5, ndim=0, shape=())
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-ndarray-0d-host", array)) as result:
            html_text = result.to_html()
            assert "webcompy-data-table" not in html_text
            assert "webcompy-text" in html_text

    def test_write_3d_ndarray_mock_dispatches_text_not_data_table(self) -> None:
        array = _SciFlowNdarray([[[1]]], ndim=3, shape=(1, 1, 1))
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-ndarray-3d-host", array)) as result:
            html_text = result.to_html()
            assert "webcompy-data-table" not in html_text
            assert "webcompy-text" in html_text

    def test_write_columnar_dict_stays_json_viewer(self) -> None:
        with TestRenderer.render(
            _sci_flow_write_host("unit-flow-write-sci-columnar-dict-host", {"a": [1, 2], "b": [3, 4]})
        ) as result:
            html_text = result.to_html()
            assert "webcompy-json-viewer" in html_text
            assert "webcompy-data-table" not in html_text

    def test_write_matplotlib_figure_mock_dispatches_figure(self) -> None:
        fig = _SciFlowFigure()
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-figure-host", fig)) as result:
            assert "webcompy-figure" in result.to_html()
            assert len(fig.savefig_calls) == 1

    def test_write_matplotlib_axes_mock_dispatches_figure(self) -> None:
        fig = _SciFlowFigure()
        axes = _SciFlowAxes(fig)
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-axes-host", axes)) as result:
            assert "webcompy-figure" in result.to_html()
            assert len(fig.savefig_calls) == 1

    def test_write_pil_image_mock_dispatches_figure(self) -> None:
        image = _SciFlowPilImage()
        assert image.size == (2, 2)
        assert image.mode == "RGB"
        with TestRenderer.render(_sci_flow_write_host("unit-flow-write-sci-pil-host", image)) as result:
            assert "webcompy-figure" in result.to_html()
            assert len(image.save_calls) == 1


@pytest.mark.spec("REQ-FLOW-011")
class TestFlowScientificAdapterForwarding:
    """FlowUI forwards dpi, close_figure and max_rows to scientific adapters."""

    def test_flowui_figure_forwards_dpi_and_close_figure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from types import ModuleType

        close_calls: list[Any] = []

        def _close(fig: Any) -> None:
            close_calls.append(fig)

        fake_pyplot = ModuleType("matplotlib.pyplot")
        cast("Any", fake_pyplot).close = _close
        monkeypatch.setitem(sys.modules, "matplotlib.pyplot", fake_pyplot)
        fig = _SciFlowFigure()

        @define_flow_component("unit-flow-figure-sci-forward-host")
        def FigureForwardHost(ui: FlowUI) -> None:
            ui.figure(fig, dpi=150, close_figure=True)

        with TestRenderer.render(FigureForwardHost) as result:
            assert "webcompy-figure" in result.to_html()
            assert len(fig.savefig_calls) == 1
            assert fig.savefig_calls[0]["dpi"] == 150
            assert fig.savefig_calls[0]["format"] == "png"
            assert close_calls == [fig]

    def test_flowui_data_table_max_rows_caps_rows(self) -> None:
        rows = [{"id": i, "name": f"Row {i}"} for i in range(4)]

        @define_flow_component("unit-flow-table-sci-max-rows-host")
        def TableMaxRowsHost(ui: FlowUI) -> None:
            ui.data_table(rows, max_rows=2)

        with TestRenderer.render(TableMaxRowsHost) as result:
            assert _editor_rows(result.body_node) == [["0", "Row 0"], ["1", "Row 1"]]
            assert "Row 2" not in result.to_html()

    def test_flowui_data_editor_max_rows_caps_rows(self) -> None:
        rows = [{"id": i, "name": f"Row {i}"} for i in range(4)]
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-sci-max-rows-host")
        def EditorMaxRowsHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(rows, max_rows=2)

        with TestRenderer.render(EditorMaxRowsHost) as result:
            assert _editor_rows(result.body_node) == [["0", "Row 0"], ["1", "Row 1"]]
            assert "Row 2" not in result.to_html()
            assert isinstance(captured["ret"], Signal)

    @pytest.mark.parametrize("method", ["line_chart", "bar_chart", "area_chart", "scatter_chart"])
    def test_flowui_charts_max_rows_caps_points(self, method: str) -> None:
        rows = [{"x": i, "v": i * 10} for i in range(4)]
        tag = f"unit-flow-chart-max-{method.replace('_', '-')}-host"

        @define_flow_component(tag)
        def ChartMaxRowsHost(ui: FlowUI) -> None:
            if method == "line_chart":
                ui.line_chart(rows, x="x", y="v", max_rows=2)
            elif method == "bar_chart":
                ui.bar_chart(rows, x="x", y="v", max_rows=2)
            elif method == "area_chart":
                ui.area_chart(rows, x="x", y="v", max_rows=2)
            else:
                ui.scatter_chart(rows, x="x", y="v", max_rows=2)

        with TestRenderer.render(ChartMaxRowsHost) as result:
            assert _sci_flow_marker_count(result.body_node) == 2

    def test_flowui_data_editor_empty_pandas_dynamic_add_row_preserves_columns(self) -> None:
        empty_pandas_df = _SciFlowPandasFrame([], ["id", "name"])
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-empty-pandas-sci-host")
        def EmptyPandasEditorHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(empty_pandas_df, num_rows="dynamic")

        with TestRenderer.render(EmptyPandasEditorHost) as result:
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == []
            _click_button(result.body_node, "Add row")
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert len(_editor_rows(result.body_node)) == 1
            ret = captured["ret"]
            assert isinstance(ret, Signal)
            assert len(ret.value) == 1
            assert {"id", "name"} <= set(ret.value[0].keys())

    def test_flowui_data_editor_empty_pandas_inside_parameter_form_preserves_columns(self) -> None:
        empty_pandas_df = _SciFlowPandasFrame([], ["id", "name"])

        @define_flow_component("unit-flow-editor-empty-pandas-form-host")
        def EmptyPandasFormHost(ui: FlowUI) -> None:
            with ui.parameter_form(on_apply=lambda _values: None):
                ui.data_editor(empty_pandas_df, name="rows", num_rows="dynamic")

        with TestRenderer.render(EmptyPandasFormHost) as result:
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert _editor_rows(result.body_node) == []
            _click_button(result.body_node, "Add row")
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            assert len(_editor_rows(result.body_node)) == 1

    def test_flowui_data_editor_empty_pandas_reset_token_preserves_columns(self) -> None:
        empty_pandas_df = _SciFlowPandasFrame([], ["id", "name"])
        reset = Signal(0)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-editor-empty-pandas-reset-host")
        def EmptyPandasResetHost(ui: FlowUI) -> None:
            captured["ret"] = ui.data_editor(empty_pandas_df, num_rows="dynamic", reset_token=reset)

        with TestRenderer.render(EmptyPandasResetHost) as result:
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            reset.value = 1
            assert _editor_rows(result.body_node) == []
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))
            _click_button(result.body_node, "Add row")
            assert len(_editor_rows(result.body_node)) == 1
            ret = captured["ret"]
            assert isinstance(ret, Signal)
            ret.value = []
            reset.value = 2
            assert _editor_rows(result.body_node) == []
            assert {"id", "name"} <= set(_sci_flow_headers(result.body_node))


@pytest.mark.spec("REQ-FLOW-012")
class TestFlowUIDataTableControlledMode:
    """FlowUI.data_table() forwarding and page-local selection under manual mode."""

    def test_flowui_data_table_forwards_controlled_options_and_filter_query(self) -> None:
        from webcompy.ports import TRANSITION_PORT_KEY

        ext_filter: Signal[str] = Signal("")
        page: Signal[int] = Signal(1)
        sort_by: Signal[str | None] = Signal("name")
        sort_dir: Signal[str] = Signal("ascending")
        total_rows: Signal[int] = Signal(6)
        fetching: Signal[bool] = Signal(True)
        seen_pages: list[int] = []
        seen_sorts: list[tuple[str | None, str]] = []
        seen_filters: list[str] = []
        exported: list[int] = []

        @define_flow_component("unit-flow-dt-controlled-host")
        def ControlledTableHost(ui: FlowUI) -> None:
            ui.data_table(
                [{"name": "Alice"}, {"name": "Bob"}],
                manual=True,
                manual_pagination=True,
                manual_sorting=True,
                manual_filtering=True,
                filterable=True,
                sortable=True,
                exportable=True,
                page_size=2,
                page=page,
                total_rows=total_rows,
                filter_query=ext_filter,
                filter_debounce_ms=100,
                sort_by=sort_by,
                sort_direction=cast("Any", sort_dir),
                loading=False,
                fetching=fetching,
                on_page_change=seen_pages.append,
                on_sort_change=lambda k, d: seen_sorts.append((k, d)),
                on_filter_change=seen_filters.append,
                on_export=lambda: exported.append(1),
            )

        with TestRenderer.render(ControlledTableHost) as result:
            body = result.body_node
            port = result._scope.inject(TRANSITION_PORT_KEY)
            assert "Updating…" in result.to_html()
            next_btn = next(
                btn
                for btn in _find_all(body, lambda n: n.nodeName == "BUTTON")
                if "next" in (btn.textContent or "").lower()
            )
            next_btn.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            assert seen_pages == [2]
            assert page.value == 1

            sort_btn = next(
                btn
                for btn in _find_all(body, lambda n: n.nodeName == "BUTTON")
                if "name" in (btn.textContent or "").lower()
            )
            sort_btn.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            assert seen_sorts == [("name", "descending")]

            filter_input = _inputs(body)[0]
            filter_input.value = "bo"
            filter_input.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
            assert seen_filters == []
            port.advance_time(100)
            assert seen_filters == ["bo"]
            assert seen_pages == [2]

            _click_button(body, "Export")
            assert exported == [1]

    def test_flowui_data_table_manual_page_2_row_key_none_selection(self) -> None:
        page: Signal[int] = Signal(2)
        captured: dict[str, Any] = {}

        @define_flow_component("unit-flow-dt-manual-sel-host")
        def ManualSelectionHost(ui: FlowUI) -> None:
            captured["single"] = ui.data_table(
                [{"name": "P2-Row0"}, {"name": "P2-Row1"}],
                selection="single",
                manual_pagination=True,
                page_size=2,
                total_rows=6,
                page=page,
            )
            captured["multi"] = ui.data_table(
                [{"name": "M2-Row0"}, {"name": "M2-Row1"}],
                selection="multi",
                manual_pagination=True,
                page_size=2,
                total_rows=6,
                page=page,
            )

        with TestRenderer.render(ManualSelectionHost) as result:
            checkboxes = [n for n in _inputs(result.body_node) if (n.getAttribute("type") or "").lower() == "checkbox"]
            assert len(checkboxes) == 4
            checkboxes[1].checked = True
            checkboxes[1].dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))
            checkboxes[3].checked = True
            checkboxes[3].dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))
            assert captured["single"].value == {"name": "P2-Row1"}
            assert captured["multi"].value == [{"name": "M2-Row1"}]
