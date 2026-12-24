"""Unit tests for HTML DSL factories and child flattening helpers."""

from __future__ import annotations

import pytest

from webcompy.elements.html._dsl import _flatten_children
from webcompy.html import ElementFactory, div, span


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
