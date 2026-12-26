"""Acceptance tests for direct ReactiveList and ReactiveDict comprehensions with key promotion."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, li, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent


@pytest.mark.spec("TEST-RVIEW-004")
def test_unfiltered_list_comprehensions_promote_keys_and_isolate_closures() -> None:
    clicked: list[int] = []
    items = ReactiveList(
        [
            {"id": 1, "label": "One"},
            {"id": 2, "label": "Two"},
        ]
    )

    def select(item_id: int) -> None:
        clicked.append(item_id)

    @define_component("rview-list-keyed-el")
    def KeyedElList(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="list")[
                [
                    li(id=f"item-{item['id']}", key=item["id"], on_click=lambda ev: select(item["id"]))[item["label"]]  # noqa: B023
                    for item in items
                ]
            ]

    with TestRenderer.render(KeyedElList) as result:
        ul_el = result.find_by_attribute("id", "list")
        n1 = result.find_by_attribute("id", "item-1")
        n2 = result.find_by_attribute("id", "item-2")
        assert ul_el is not None and n1 is not None and n2 is not None
        assert [c.textContent for c in ul_el.childNodes] == ["One", "Two"]

        items.append({"id": 3, "label": "Three"})
        assert result.find_by_attribute("id", "item-1") is n1
        assert result.find_by_attribute("id", "item-2") is n2
        n3 = result.find_by_attribute("id", "item-3")
        assert n3 is not None
        assert [c.textContent for c in ul_el.childNodes] == ["One", "Two", "Three"]

        items.reverse()
        assert result.find_by_attribute("id", "item-1") is n1
        assert result.find_by_attribute("id", "item-2") is n2
        assert result.find_by_attribute("id", "item-3") is n3
        assert [c.textContent for c in ul_el.childNodes] == ["Three", "Two", "One"]

        n1.dispatchEvent(VirtualDOMEvent("click"))
        n2.dispatchEvent(VirtualDOMEvent("click"))
        n3.dispatchEvent(VirtualDOMEvent("click"))
        assert clicked == [1, 2, 3]

        items.pop(1)
        assert result.find_by_attribute("id", "item-2") is None
        assert result.find_by_attribute("id", "item-3") is n3
        assert result.find_by_attribute("id", "item-1") is n1
        assert [c.textContent for c in ul_el.childNodes] == ["Three", "One"]

    received_props: list[dict[str, Any]] = []
    todos = ReactiveList(
        [
            {"id": "a", "title": "Alpha"},
            {"id": "b", "title": "Beta"},
        ]
    )

    @define_component("rview-todo-row")
    def TodoRow(context: ComponentContext[Any]):
        received_props.append(dict(context.props))
        todo = context.props["todo"]
        return li(id=f"row-{todo['id']}")[todo["title"]]

    @define_component("rview-list-keyed-comp")
    def KeyedCompList(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="todos")[[TodoRow(key=t["id"], todo=t) for t in todos]]

    with TestRenderer.render(KeyedCompList) as result:
        todos_el = result.find_by_attribute("id", "todos")
        ra = result.find_by_attribute("id", "row-a")
        rb = result.find_by_attribute("id", "row-b")
        assert todos_el is not None and ra is not None and rb is not None
        assert len(received_props) >= 2
        for prop_dict in received_props:
            assert list(prop_dict.keys()) == ["todo"]
            assert "key" not in prop_dict
        before_reorder = len(received_props)

        todos.reverse()
        assert len(received_props) == before_reorder
        assert result.find_by_attribute("id", "row-a") is ra
        assert result.find_by_attribute("id", "row-b") is rb
        assert [c.textContent for c in todos_el.childNodes] == ["Beta", "Alpha"]

    plain = ReactiveList(["x", "y"])

    @define_component("rview-list-unkeyed")
    def UnkeyedList(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="plain")[[li[val] for val in plain]]

    with TestRenderer.render(UnkeyedList) as result:
        plain_el = result.find_by_attribute("id", "plain")
        assert plain_el is not None
        assert [c.textContent for c in plain_el.childNodes] == ["x", "y"]
        plain.append("z")
        assert [c.textContent for c in plain_el.childNodes] == ["x", "y", "z"]
        plain.pop(0)
        assert [c.textContent for c in plain_el.childNodes] == ["y", "z"]
        plain.value = ["m"]
        assert [c.textContent for c in plain_el.childNodes] == ["m"]


@pytest.mark.spec("TEST-RVIEW-006")
def test_reactive_dict_items_comprehensions_reuse_untouched_dom_nodes() -> None:
    records = ReactiveDict({"a": Signal(1), "b": Signal(2)})

    @define_component("rview-dict-omitted-key")
    def DictOmitted(context: ComponentContext[None]):
        with reactive_view:
            return div(id="dict-a")[[span(id=f"da-{k}", cls="entry")[f"{k}: {v.value}"] for k, v in records.items()]]

    with TestRenderer.render(DictOmitted) as result:
        wrap = result.find_by_attribute("id", "dict-a")
        sa = result.find_by_attribute("id", "da-a")
        sb = result.find_by_attribute("id", "da-b")
        assert wrap is not None and sa is not None and sb is not None
        assert [c.textContent for c in wrap.childNodes] == ["a: 1", "b: 2"]

        records["a"].value = 10
        assert result.find_by_attribute("id", "da-a") is sa
        assert result.find_by_attribute("id", "da-b") is sb
        assert sa.textContent == "a: 10"

        records["c"] = Signal(3)
        del records["b"]
        assert result.find_by_attribute("id", "da-a") is sa
        assert result.find_by_attribute("id", "da-b") is None
        sc = result.find_by_attribute("id", "da-c")
        assert sc is not None and sc.textContent == "c: 3"

        records.clear()
        assert wrap.childNodes.length == 0

    records2 = ReactiveDict({"x": Signal("X"), "y": Signal("Y")})

    @define_component("rview-dict-explicit-key")
    def DictExplicit(context: ComponentContext[None]):
        with reactive_view:
            return div(id="dict-b")[[span(id=f"db-{k}", key=k)[f"{k}={v.value}"] for k, v in records2.items()]]

    with TestRenderer.render(DictExplicit) as result:
        wrap2 = result.find_by_attribute("id", "dict-b")
        sx = result.find_by_attribute("id", "db-x")
        sy = result.find_by_attribute("id", "db-y")
        assert wrap2 is not None and sx is not None and sy is not None
        records2["z"] = Signal("Z")
        del records2["x"]
        assert result.find_by_attribute("id", "db-y") is sy
        assert result.find_by_attribute("id", "db-x") is None
        assert result.find_by_attribute("id", "db-z") is not None
