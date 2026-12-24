"""Unit tests for HTML DSL factories and child flattening helpers."""

from __future__ import annotations

import pytest

from webcompy.components._component import Component, HeadPropsStore
from webcompy.di import DIScope
from webcompy.di._keys import _HEAD_PROPS_KEY
from webcompy.elements.html._dsl import _flatten_children
from webcompy.html import ElementFactory, div, span
from webcompy.signal import Signal


def test_element_factory_metadata() -> None:
    assert isinstance(div, ElementFactory)
    assert div.tag_name == "div"
    assert div.is_void is False

    img = ElementFactory("img")
    assert img.tag_name == "img"
    assert img.is_void is True


def test_flatten_children_nested_iterables() -> None:
    def gen():
        yield "a"
        yield [None, False, 0, 1.5, ""]

    assert _flatten_children((gen(), ("b", ["c"]))) == ["a", "0", "1.5", "", "b", "c"]


def test_flatten_children_rejects_true_and_arbitrary_objects() -> None:
    with pytest.raises(TypeError):
        _flatten_children(True)
    with pytest.raises(TypeError):
        _flatten_children((span["ok"], object()))


def test_root_component_adopts_deferred_computed_attrs() -> None:
    active = Signal(False)
    color = Signal("red")

    def root_def(_ctx):
        return div(cls={"base": True, "is-active": active}, style={"color": color})["ok"]

    with DIScope({_HEAD_PROPS_KEY: HeadPropsStore()}):
        comp = Component(root_def, None, {}, generator=None, _defer_setup=False)
        attrs = comp._get_processed_attrs()
        assert attrs["class"] == "base"
        assert attrs["style"] == "color: red;"
        active.value = True
        color.value = "blue"
        updated = comp._get_processed_attrs()
        assert updated["class"] == "base is-active"
        assert updated["style"] == "color: blue;"
