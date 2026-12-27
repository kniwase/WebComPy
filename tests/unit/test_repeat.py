from typing import Any, cast

from tests.unit.conftest import FakeDOMNode
from webcompy.elements.types._element import Element
from webcompy.elements.types._repeat import RepeatElement
from webcompy.elements.types._text import TextElement
from webcompy.signal import ReactiveDict, ReactiveList


class FakeRootElement(Element):
    _get_belonging_component = lambda self: ""
    _get_belonging_components = lambda self: ()


def _make_parent():
    parent = FakeRootElement("div", {}, {}, None, None)
    parent._node_cache = FakeDOMNode("div")
    parent._mounted = True
    return parent


class TestRepeatElementValidation:
    def test_non_reactive_sequence_raises(self):
        try:
            RepeatElement(cast("Any", [1, 2, 3]), lambda x: TextElement(str(x)))
            raise AssertionError("Should have raised ValueError")
        except ValueError as e:
            assert "Signal" in str(e)


class TestRepeatElementOnSetParent:
    def test_on_set_parent_generates_children(self):
        rl = ReactiveList(["a", "b", "c"])
        rep = RepeatElement(rl, lambda x: TextElement(x))
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert len(rep._children) == 3

    def test_on_set_parent_empty_list(self):
        rl = ReactiveList([])
        rep = RepeatElement(rl, lambda x: TextElement(x))
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert len(rep._children) == 0


class TestRepeatElementKeySupport:
    def test_keyed_on_set_parent_populates_key_map(self):
        rl = ReactiveList(["a", "b", "c"])
        rep = RepeatElement(rl, lambda x, k: TextElement(x), key=lambda x: x)
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert rep._children_keys == ["a", "b", "c"]
        assert "a" in rep._key_to_child

    def test_keyed_empty_list(self):
        rl = ReactiveList([])
        rep = RepeatElement(rl, lambda x, k: TextElement(x), key=lambda x: x)
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert rep._children_keys == []

    def test_key_defaults_to_none(self):
        rl = ReactiveList(["a"])
        rep = RepeatElement(rl, lambda x: TextElement(x))
        assert rep._key_fn is None


class TestMultiLineTextElement:
    def test_multiline_text_splits_lines(self):
        from webcompy.elements.types._repeat import MultiLineTextElement

        parent = _make_parent()
        mlt = MultiLineTextElement("hello\nworld")
        mlt._parent = parent
        mlt._node_idx = 0
        mlt._on_set_parent()
        assert len(mlt._children) == 3


class TestRepeatElementDictMode:
    def test_dict_on_set_parent_generates_children(self):
        rd = ReactiveDict({"a": 1, "b": 2})
        rep = RepeatElement(rd, lambda k, v: TextElement(f"{k}:{v}"))
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert len(rep._children) == 2

    def test_dict_empty(self):
        rd = ReactiveDict()
        rep = RepeatElement(rd, lambda k, v: TextElement(str(v)))
        parent = _make_parent()
        rep._parent = parent
        rep._node_idx = 0
        rep._on_set_parent()
        assert len(rep._children) == 0

    def test_dict_is_dict_flag(self):
        rd = ReactiveDict({"a": 1})
        rep = RepeatElement(rd, lambda k, v: TextElement(str(v)))
        assert rep._is_dict is True

    def test_dict_key_is_none(self):
        rd = ReactiveDict({"a": 1})
        rep = RepeatElement(rd, lambda v, k: TextElement(str(v)))
        assert rep._key_fn is None


class TestRepeatOverloads:
    def test_repeat_and_init_expose_only_three_runtime_matched_overloads(self):
        import inspect
        import typing

        from webcompy.elements.generators import repeat

        expected_shapes = [
            ("dict[K, V]", "Callable[[V, K], ElementChildren]", False),
            ("list[V]", "Callable[[V], ElementChildren]", False),
            ("list[V]", "Callable[[V, K], ElementChildren]", True),
        ]
        for target, skip_self in ((repeat, False), (RepeatElement.__init__, True)):
            overloads = typing.get_overloads(target)
            assert len(overloads) == 3
            actual_shapes = []
            for fn in overloads:
                params = list(inspect.signature(fn).parameters.values())
                if skip_self:
                    params = params[1:]
                seq_ann = str(params[0].annotation)
                tmpl_ann = str(params[1].annotation)
                seq_kind = next(k for k in ("dict[K, V]", "list[V]") if k in seq_ann)
                actual_shapes.append((seq_kind, tmpl_ann, len(params) == 3))
            assert actual_shapes == expected_shapes
