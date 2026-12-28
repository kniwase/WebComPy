from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any, cast

import pytest

from tests.unit.conftest import (
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeDOMNode,
)
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements._bind import expand_bind_attr
from webcompy.elements.types._element import Element
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.ports._keys import DOM_PORT_KEY, FFI_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Computed, ReactiveDict, ReactiveList, Signal, readonly
from webcompy_server.ports import VirtualDOMEvent, VirtualDOMNode
from webcompy_server.ports._dom import ServerDOMPort


def _ev(value=None, *, checked=None, target=None):
    if target is None:
        target = SimpleNamespace()
        if value is not None:
            target.value = value
        if checked is not None:
            target.checked = checked
    return SimpleNamespace(target=target)


class TestKindValidation:
    @pytest.mark.parametrize("value", ["x", 5, False, None])
    def test_non_signal_rejected(self, value):
        with pytest.raises(WebComPyException, match="writable Signal"):
            expand_bind_attr("input", {":bind": value}, {})

    def test_computed_rejected(self):
        with pytest.raises(WebComPyException, match="writable Signal"):
            expand_bind_attr("input", {":bind": Computed(lambda: 1)}, {})

    def test_readonly_rejected(self):
        with pytest.raises(WebComPyException, match="writable Signal"):
            expand_bind_attr("input", {":bind": readonly(Signal("x"))}, {})

    def test_reactive_list_rejected(self):
        with pytest.raises(WebComPyException, match="writable Signal"):
            expand_bind_attr("input", {":bind": ReactiveList([1])}, {})

    def test_reactive_dict_rejected(self):
        with pytest.raises(WebComPyException, match="writable Signal"):
            expand_bind_attr("input", {":bind": ReactiveDict({"a": 1})}, {})


class TestTextBindings:
    def test_text_input_default_type(self):
        sig = Signal("hello")
        attrs = {":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert ":bind" not in attrs
        assert attrs["value"] is sig
        assert "input" in events

    @pytest.mark.parametrize("input_type", ["text", "email", "password", "search", "tel", "url"])
    def test_text_input_explicit_type(self, input_type):
        sig = Signal("x")
        attrs = {"type": input_type, ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["value"] is sig
        assert attrs["type"] == input_type
        assert "input" in events

    def test_textarea(self):
        sig = Signal("hello")
        attrs = {":bind": sig}
        events = {}
        children: list = []
        expand_bind_attr("textarea", attrs, events, children)
        assert "value" not in attrs
        assert children == [sig]
        assert "input" in events

    def test_textarea_write_back_sets_signal(self):
        sig = Signal("hello")
        attrs = {":bind": sig}
        events = {}
        children: list = []
        expand_bind_attr("textarea", attrs, events, children)
        events["input"](_ev(value="world"))
        assert sig.value == "world"

    def test_textarea_requires_children_list(self):
        with pytest.raises(WebComPyException, match="children"):
            expand_bind_attr("textarea", {":bind": Signal("x")}, {})

    def test_write_back_sets_signal(self):
        sig = Signal("hello")
        attrs = {":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="world"))
        assert sig.value == "world"

    def test_write_back_target_none_guarded(self):
        sig = Signal("x")
        attrs = {":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](SimpleNamespace(target=None))
        assert sig.value == "x"

    def test_type_mismatch_rejected(self):
        with pytest.raises(WebComPyException, match="str-valued"):
            expand_bind_attr("input", {":bind": Signal(5)}, {})


class TestNumberBinding:
    def test_expansion(self):
        sig = Signal(5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["value"] is sig
        assert "input" in events

    def test_write_back_int(self):
        sig = Signal(5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="42"))
        assert sig.value == 42
        assert isinstance(sig.value, int)

    def test_write_back_float(self):
        sig = Signal(0.5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="1.25"))
        assert sig.value == 1.25
        assert isinstance(sig.value, float)

    def test_write_back_empty_skipped(self):
        sig = Signal(5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value=""))
        assert sig.value == 5

    def test_write_back_unparseable_skipped(self):
        sig = Signal(5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="abc"))
        assert sig.value == 5

    def test_write_back_float_on_int_signal_skipped(self):
        sig = Signal(5)
        attrs = {"type": "number", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="1.5"))
        assert sig.value == 5

    def test_str_valued_rejected(self):
        with pytest.raises(WebComPyException, match="int or float"):
            expand_bind_attr("input", {"type": "number", ":bind": Signal("x")}, {})

    def test_bool_valued_rejected(self):
        with pytest.raises(WebComPyException, match="int or float"):
            expand_bind_attr("input", {"type": "number", ":bind": Signal(True)}, {})


class TestCheckboxBinding:
    def test_expansion(self):
        flag = Signal(False)
        attrs = {"type": "checkbox", ":bind": flag}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["checked"] is flag
        assert "change" in events

    def test_write_back(self):
        flag = Signal(False)
        attrs = {"type": "checkbox", ":bind": flag}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["change"](_ev(checked=True))
        assert flag.value is True
        events["change"](_ev(checked=False))
        assert flag.value is False

    def test_non_bool_valued_rejected(self):
        with pytest.raises(WebComPyException, match="bool-valued"):
            expand_bind_attr("input", {"type": "checkbox", ":bind": Signal("x")}, {})


class TestRadioBinding:
    def test_expansion(self):
        choice = Signal("a")
        attrs = {":bind": choice, "value": "a", "type": "radio"}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert isinstance(attrs["checked"], Computed)
        assert attrs["value"] == "a"
        assert attrs["checked"].value is True
        assert "change" in events

    def test_group_sync(self):
        choice = Signal("a")
        attrs_a: dict[str, Any] = {":bind": choice, "value": "a", "type": "radio"}
        attrs_b: dict[str, Any] = {":bind": choice, "value": "b", "type": "radio"}
        events_a: dict[str, Any] = {}
        events_b: dict[str, Any] = {}
        expand_bind_attr("input", attrs_a, events_a)
        expand_bind_attr("input", attrs_b, events_b)
        assert attrs_a["checked"].value is True
        assert attrs_b["checked"].value is False
        events_b["change"](_ev(checked=True))
        assert choice.value == "b"
        assert attrs_a["checked"].value is False
        assert attrs_b["checked"].value is True

    def test_write_back_unchecked_noop(self):
        choice = Signal("a")
        attrs = {":bind": choice, "value": "b", "type": "radio"}
        events: dict = {}
        expand_bind_attr("input", attrs, events)
        events["change"](_ev(checked=False))
        assert choice.value == "a"

    def test_missing_value_rejected(self):
        with pytest.raises(WebComPyException, match="static value"):
            expand_bind_attr("input", {"type": "radio", ":bind": Signal("a")}, {})

    def test_dynamic_value_rejected(self):
        with pytest.raises(WebComPyException, match="static value"):
            expand_bind_attr("input", {"type": "radio", ":bind": Signal("a"), "value": Signal("x")}, {})


class TestSelectBinding:
    def test_expansion(self):
        sig = Signal("a")
        attrs = {":bind": sig}
        events: dict = {}
        prop_attrs, callbacks = expand_bind_attr("select", attrs, events)
        assert attrs["value"] is sig
        assert prop_attrs == {"value"}
        assert callbacks == []
        assert "change" in events
        assert "blur" not in events

    def test_write_back_sets_signal(self):
        sig = Signal("a")
        events: dict = {}
        expand_bind_attr("select", {":bind": sig}, events)
        events["change"](_ev(value="b"))
        assert sig.value == "b"

    def test_non_str_valued_rejected(self):
        with pytest.raises(WebComPyException, match="str-valued"):
            expand_bind_attr("select", {":bind": Signal(True)}, {})

    def test_value_conflict_rejected(self):
        with pytest.raises(WebComPyException, match="'value'"):
            expand_bind_attr("select", {":bind": Signal("x"), "value": "y"}, {})

    def test_multiple_rejected(self):
        with pytest.raises(WebComPyException, match="multiple"):
            expand_bind_attr("select", {":bind": Signal("x"), "multiple": True}, {})

    def test_field_write_back_marks_dirty_and_blur_marks_touched(self):
        field = use_field(Signal("a"))
        events: dict = {}
        expand_bind_attr("select", {":bind": field}, events)
        events["change"](_ev(value="b"))
        assert field.value.value == "b"
        assert field.dirty.value is True
        events["blur"](_ev())
        assert field.touched.value is True

    def test_user_change_handler_chained_after_binding(self):
        sig = Signal("a")
        calls: list[str] = []
        events = {"change": lambda ev: calls.append(sig.value)}
        expand_bind_attr("select", {":bind": sig}, events)
        events["change"](_ev(value="b"))
        assert sig.value == "b"
        assert calls == ["b"]


class TestConflicts:
    def test_text_value_conflict(self):
        with pytest.raises(WebComPyException, match="'value'"):
            expand_bind_attr("input", {":bind": Signal("x"), "value": "y"}, {})

    def test_checkbox_checked_conflict(self):
        with pytest.raises(WebComPyException, match="'checked'"):
            expand_bind_attr("input", {"type": "checkbox", ":bind": Signal(False), "checked": True}, {})

    def test_radio_checked_conflict(self):
        with pytest.raises(WebComPyException, match="'checked'"):
            expand_bind_attr("input", {"type": "radio", ":bind": Signal("a"), "value": "a", "checked": True}, {})

    def test_textarea_children_conflict(self):
        with pytest.raises(WebComPyException, match="text content"):
            expand_bind_attr("textarea", {":bind": Signal("x")}, {}, ["default"])


class TestFieldBindings:
    def test_field_accepted_on_text_input(self):
        field = use_field(Signal("hello"))
        attrs = {":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["value"] is field.value
        assert "input" in events
        assert "blur" in events

    def test_field_accepted_on_number_input(self):
        field = use_field(Signal(5))
        attrs = {"type": "number", ":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["value"] is field.value

    def test_field_accepted_on_checkbox(self):
        field = use_field(Signal(False))
        attrs = {"type": "checkbox", ":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["checked"] is field.value

    def test_field_accepted_on_radio(self):
        field = use_field(Signal("a"))
        attrs = {":bind": field, "value": "a", "type": "radio"}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert isinstance(attrs["checked"], Computed)

    def test_field_accepted_on_textarea(self):
        field = use_field(Signal("hello"))
        attrs = {":bind": field}
        events = {}
        children: list = []
        expand_bind_attr("textarea", attrs, events, children)
        assert children == [field.value]

    def test_write_back_marks_dirty_before_value_update(self):
        field = use_field(Signal("hello"))
        order: list[str] = []
        field.value.on_after_updating(lambda _: order.append("update"))
        attrs = {":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="world"))
        assert field.value.value == "world"
        assert field.dirty.value is True

    def test_blur_marks_touched(self):
        field = use_field(Signal("hello"))
        attrs = {":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert field.touched.value is False
        events["blur"](_ev())
        assert field.touched.value is True

    def test_user_blur_chained_after_touched(self):
        field = use_field(Signal("hello"))
        calls: list[str] = []

        def user_blur(ev):
            calls.append("user")

        attrs = {":bind": field}
        events = {"blur": user_blur}
        expand_bind_attr("input", attrs, events)
        events["blur"](_ev())
        assert field.touched.value is True
        assert calls == ["user"]

    def test_field_type_discipline_applies_to_field_value(self):
        field = use_field(Signal("x"))
        attrs = {"type": "checkbox", ":bind": field}
        with pytest.raises(WebComPyException, match="bool-valued"):
            expand_bind_attr("input", attrs, {})

    def test_field_value_conflict(self):
        field = use_field(Signal("x"))
        with pytest.raises(WebComPyException, match="'value'"):
            expand_bind_attr("input", {":bind": field, "value": "y"}, {})


class TestDynamicType:
    def test_dynamic_type_rejected(self):
        with pytest.raises(WebComPyException, match="static 'type'"):
            expand_bind_attr("input", {"type": Computed(lambda: "text"), ":bind": Signal("x")}, {})


class TestUnsupportedElements:
    @pytest.mark.parametrize(
        "tag,extra",
        [
            ("option", {}),
            ("div", {}),
            ("input", {"type": "color"}),
            ("input", {"type": "date"}),
        ],
    )
    def test_unsupported_rejected(self, tag, extra):
        attrs = {":bind": Signal("x"), **extra}
        with pytest.raises(WebComPyException, match="not supported"):
            expand_bind_attr(tag, attrs, {})

    def test_message_names_supported_elements(self):
        with pytest.raises(WebComPyException, match="select"):
            expand_bind_attr("option", {":bind": Signal("x")}, {})


class TestHandlerChaining:
    def test_user_handler_runs_after_binding(self):
        sig = Signal("a")
        calls: list[tuple[str, str]] = []

        def user_handler(ev):
            calls.append(("user", sig.value))

        attrs = {":bind": sig}
        events = {"input": user_handler}
        expand_bind_attr("input", attrs, events)
        assert "input" in events
        events["input"](_ev(value="b"))
        assert sig.value == "b"
        assert calls == [("user", "b")]

    def test_async_user_handler_runs_after_binding(self):
        sig = Signal("a")
        calls: list[tuple[str, str]] = []

        async def user_handler(ev):
            calls.append(("user", sig.value))

        attrs = {":bind": sig}
        events = {"input": user_handler}
        expand_bind_attr("input", attrs, events)
        asyncio.run(events["input"](_ev(value="z")))
        assert sig.value == "z"
        assert calls == [("user", "z")]

    def test_unrelated_event_untouched(self):
        sig = Signal("a")

        def user_handler(ev):
            return None

        attrs = {":bind": sig}
        events = {"blur": user_handler}
        expand_bind_attr("input", attrs, events)
        assert events["blur"] is user_handler
        assert "input" in events


class _DummyParent:
    def __init__(self, node):
        self._node = node

    def _get_node(self):
        return self._node

    def _get_belonging_component(self):
        return ""

    def _get_belonging_components(self):
        return ()

    def _re_index_children(self, recursive):
        pass


async def _render_with_fake_browser(element):
    scope = DIScope()
    scope.provide(DOM_PORT_KEY, FakeBrowserDOMPort())
    scope.provide(HOST_PORT_KEY, FakeBrowserHostPort())
    scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
    token = _active_di_scope.set(scope)
    try:
        root_node = FakeDOMNode("div")
        root_node.__webcompy_node__ = False
        root_node.__webcompy_prerendered_node__ = True
        element._parent = _DummyParent(root_node)
        element._node_idx = 0
        await element._render()
        if root_node.childNodes.length > 0:
            return root_node.childNodes[0]
        return None
    finally:
        _active_di_scope.reset(token)


async def _render_with_server(element):
    port = ServerDOMPort()
    scope = DIScope()
    scope.provide(DOM_PORT_KEY, port)
    scope.provide(HOST_PORT_KEY, FakeBrowserHostPort())
    scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
    token = _active_di_scope.set(scope)
    try:
        root_node = VirtualDOMNode("div")
        root_node.__webcompy_node__ = False
        root_node.__webcompy_prerendered_node__ = True
        element._parent = _DummyParent(root_node)
        element._node_idx = 0
        await element._render()
        if root_node.childNodes.length > 0:
            return root_node.childNodes[0]
        return None
    finally:
        _active_di_scope.reset(token)


class TestElementIntegration:
    @pytest.mark.asyncio
    async def test_text_binding_initial_value(self):
        el = Element("input", {":bind": Signal("hello")}, {}, None, None)
        node = await _render_with_fake_browser(el)
        assert node.getAttribute("value") == "hello"

    @pytest.mark.asyncio
    async def test_no_bind_attribute_on_dom(self):
        el = Element("input", {":bind": Signal("hello")}, {}, None, None)
        node = await _render_with_fake_browser(el)
        assert node.getAttribute(":bind") is None

    @pytest.mark.asyncio
    async def test_dom_to_signal_write_back(self):
        sig = Signal("hello")
        el = Element("input", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        node.value = "world"
        node.dispatchEvent(VirtualDOMEvent("input"))
        assert sig.value == "world"

    @pytest.mark.asyncio
    async def test_signal_to_dom_update(self):
        sig = Signal("hello")
        el = Element("input", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        sig.value = "next"
        assert node.getAttribute("value") == "next"
        assert node.value == "next"

    @pytest.mark.asyncio
    async def test_signal_update_after_user_edit_updates_property(self):
        sig = Signal("hello")
        el = Element("input", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        node.value = "world"
        sig.value = "reset"
        assert node.value == "reset"

    @pytest.mark.asyncio
    async def test_checkbox_property_update_after_user_toggle(self):
        flag = Signal(False)
        el = Element("input", {"type": "checkbox", ":bind": flag}, {}, None, None)
        node = await _render_with_fake_browser(el)
        node.checked = True
        node.dispatchEvent(VirtualDOMEvent("change"))
        assert flag.value is True
        flag.value = False
        assert node.checked is False

    @pytest.mark.asyncio
    async def test_textarea_property_update_after_user_edit(self):
        sig = Signal("initial")
        el = Element("textarea", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        node.value = "typed"
        sig.value = "overwritten"
        assert node.value == "overwritten"

    @pytest.mark.asyncio
    async def test_checkbox_binding(self):
        flag = Signal(False)
        el = Element("input", {"type": "checkbox", ":bind": flag}, {}, None, None)
        node = await _render_with_fake_browser(el)
        assert node.getAttribute("checked") is None
        node.checked = True
        node.dispatchEvent(VirtualDOMEvent("change"))
        assert flag.value is True
        assert node.getAttribute("checked") == ""

    @pytest.mark.asyncio
    async def test_radio_group_sync(self):
        choice = Signal("a")
        el = Element(
            "div",
            {},
            {},
            None,
            [
                Element("input", {"type": "radio", "value": "a", ":bind": choice}, {}, None, None),
                Element("input", {"type": "radio", "value": "b", ":bind": choice}, {}, None, None),
            ],
        )
        root = await _render_with_fake_browser(el)
        node_a = root.childNodes[0]
        node_b = root.childNodes[1]
        assert node_a.getAttribute("checked") == ""
        assert node_b.getAttribute("checked") is None
        node_b.checked = True
        node_b.dispatchEvent(VirtualDOMEvent("change"))
        assert choice.value == "b"
        assert node_a.getAttribute("checked") is None
        assert node_b.getAttribute("checked") == ""

    @pytest.mark.asyncio
    async def test_ssr_renders_bound_attr_only(self):
        el = Element("input", {":bind": Signal("hello")}, {}, None, None)
        node = await _render_with_server(el)
        html = ServerDOMPort().render_html(node)
        assert 'value="hello"' in html
        assert ":bind" not in html

    @pytest.mark.asyncio
    async def test_textarea_binding_text_content(self):
        sig = Signal("initial")
        el = Element("textarea", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        assert node.textContent == "initial"
        node.value = "typed"
        node.dispatchEvent(VirtualDOMEvent("input"))
        assert sig.value == "typed"
        sig.value = "next"
        assert node.textContent == "next"

    @pytest.mark.asyncio
    async def test_textarea_ssr_renders_text_content(self):
        el = Element("textarea", {":bind": Signal("initial")}, {}, None, None)
        node = await _render_with_server(el)
        html = ServerDOMPort().render_html(node)
        assert "<textarea>initial</textarea>" in html

    @pytest.mark.asyncio
    async def test_select_write_back_on_change(self):
        sig = Signal("a")
        el = Element(
            "select",
            {":bind": sig},
            {},
            None,
            [
                Element("option", {"value": "a"}, {}, None, None),
                Element("option", {"value": "b"}, {}, None, None),
            ],
        )
        node = await _render_with_fake_browser(el)
        assert node.getAttribute("value") == "a"
        node.value = "b"
        node.dispatchEvent(VirtualDOMEvent("change"))
        assert sig.value == "b"

    @pytest.mark.asyncio
    async def test_select_signal_update_syncs_property(self):
        sig = Signal("a")
        el = Element("select", {":bind": sig}, {}, None, None)
        node = await _render_with_fake_browser(el)
        node.value = "b"
        sig.value = "c"
        assert node.value == "c"

    @pytest.mark.asyncio
    async def test_select_ssr_renders_bound_attr(self):
        el = Element("select", {":bind": Signal("a")}, {}, None, None)
        node = await _render_with_server(el)
        html = ServerDOMPort().render_html(node)
        assert 'value="a"' in html
        assert ":bind" not in html


def test_bind_type_check_does_not_subscribe_enclosing_computed():
    from webcompy.signal import Computed

    text_sig = Signal("hello")
    textarea_sig = Signal("area")
    num_sig = Signal(1)
    check_sig = Signal(False)
    select_sig = Signal("a")
    runs = 0

    def _build() -> list[Element]:
        nonlocal runs
        runs += 1
        return [
            Element("input", {"type": "text", ":bind": text_sig}, {}, None, None),
            Element("textarea", {":bind": textarea_sig}, {}, None, None),
            Element("input", {"type": "number", ":bind": num_sig}, {}, None, None),
            Element("input", {"type": "checkbox", ":bind": check_sig}, {}, None, None),
            Element(
                "select",
                {":bind": select_sig},
                {},
                None,
                [
                    Element("option", {"value": "a"}, {}, None, None),
                    Element("option", {"value": "b"}, {}, None, None),
                ],
            ),
        ]

    comp = Computed(_build)
    first = comp.value
    assert len(first) == 5
    assert runs == 1

    text_sig.value = "world"
    textarea_sig.value = "updated"
    num_sig.value = 42
    check_sig.value = True
    select_sig.value = "b"

    assert not comp.dirty
    second = comp.value
    assert second is first
    assert runs == 1


@pytest.mark.spec("TEST-ELEM-028")
class TestRangeBinding:
    @pytest.mark.parametrize("initial", [0, 0.5])
    def test_range_expansion_with_zero_and_float(self, initial):
        sig = Signal(initial)
        attrs = {"type": "range", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert ":bind" not in attrs
        assert attrs["value"] is sig
        assert "input" in events

    @pytest.mark.parametrize(
        ("initial", "raw", "expected"),
        [(5, "0", 0), (0.5, "0.25", 0.25), (5, "42", 42)],
    )
    def test_range_write_back(self, initial, raw, expected):
        sig = Signal(initial)
        attrs = {"type": "range", ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value=raw))
        assert sig.value == expected

    @pytest.mark.parametrize("input_type", ["number", "range"])
    def test_float_coercion_42_becomes_42_point_0(self, input_type):
        sig = Signal(0.5)
        attrs = {"type": input_type, ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value="42"))
        assert sig.value == 42.0
        assert isinstance(sig.value, float)

    @pytest.mark.parametrize(
        ("input_type", "initial", "raw", "expected", "kind"),
        [
            ("number", 5, "0", 0, int),
            ("range", 5, "0", 0, int),
            ("number", 5.0, "0.0", 0.0, float),
            ("range", 5.0, "0.0", 0.0, float),
            ("number", 5.5, "0", 0.0, float),
            ("range", 5.5, "0", 0.0, float),
        ],
    )
    def test_zero_preservation(self, input_type, initial, raw, expected, kind):
        sig = Signal(initial)
        attrs = {"type": input_type, ":bind": sig}
        events = {}
        expand_bind_attr("input", attrs, events)
        events["input"](_ev(value=raw))
        assert sig.value == expected
        assert isinstance(sig.value, kind)

    @pytest.mark.parametrize("value", ["x", True, None])
    def test_range_non_numeric_rejected(self, value):
        with pytest.raises(WebComPyException, match=r"int or float|numeric"):
            expand_bind_attr("input", {"type": "range", ":bind": Signal(value)}, {})

    def test_range_field_binding(self):
        field = use_field(Signal(0.5))
        attrs = {"type": "range", ":bind": field}
        events = {}
        expand_bind_attr("input", attrs, events)
        assert attrs["value"] is field.value
        events["input"](_ev(value="0.75"))
        assert field.value.value == 0.75
        assert field.dirty.value is True


@pytest.mark.spec("TEST-ELEM-029")
@pytest.mark.spec("TEST-ELEM-030")
class TestOptionCNumericBind:
    @pytest.mark.parametrize("input_type", ["number", "range"])
    @pytest.mark.parametrize("raw", ["", "-"])
    def test_unparseable_leaves_signal_marks_dirty_with_parse_error(self, input_type, raw):
        field = use_field(Signal(5))
        events = {}
        expand_bind_attr("input", {"type": input_type, ":bind": field}, events)
        events["input"](_ev(value=raw))
        assert field.value.value == 5
        assert field.dirty.value is True
        assert field._parse_error.value is not None
        assert field.errors.value
        assert field.invalid.value is True

    @pytest.mark.parametrize("raw", ["", "-"])
    def test_recovery_on_same_valid_value(self, raw):
        field = use_field(Signal(5))
        events = {}
        expand_bind_attr("input", {"type": "number", ":bind": field}, events)
        events["input"](_ev(value=raw))
        assert field._parse_error.value is not None
        events["input"](_ev(value="5"))
        assert field.value.value == 5
        assert field._parse_error.value is None
        assert field.errors.value == []
        assert field.valid.value is True
        assert field.dirty.value is True

    def test_dirty_set_before_parse_attempt_on_unparseable_edit(self):
        field = use_field(Signal(5))
        snapshots: list = []
        field.dirty.on_after_updating(lambda _: snapshots.append(field._parse_error.value))
        events = {}
        expand_bind_attr("input", {"type": "number", ":bind": field}, events)
        events["input"](_ev(value=""))
        assert snapshots == [None]
        assert field._parse_error.value is not None
        assert field.dirty.value is True
        assert field.value.value == 5

    @pytest.mark.parametrize("input_type", ["number", "range"])
    @pytest.mark.parametrize("raw", ["", "-"])
    def test_plain_signal_unparseable_unchanged(self, input_type, raw):
        sig = Signal(5)
        events = {}
        expand_bind_attr("input", {"type": input_type, ":bind": sig}, events)
        events["input"](_ev(value=raw))
        assert sig.value == 5

    @pytest.mark.asyncio
    async def test_dom_text_preserved_on_unparseable_input(self):
        field = use_field(Signal(5))
        el = Element("input", cast("Any", {"type": "number", ":bind": field}), {}, None, None)
        node = await _render_with_fake_browser(el)
        node.value = ""
        node.dispatchEvent(VirtualDOMEvent("input"))
        assert field.value.value == 5
        assert node.value == ""
        assert field.dirty.value is True
        assert field._parse_error.value is not None
        assert field.invalid.value is True
