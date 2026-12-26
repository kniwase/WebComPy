"""Acceptance tests for filtered, multi-clause, reactive-read, and static comprehensions."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, li, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy_testing import TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


@pytest.mark.spec("TEST-RVIEW-005")
def test_filtered_list_multi_clause_and_filtered_or_rekeyed_dict_comprehensions() -> None:
    hide_done = Signal(False)
    todos: ReactiveList[dict[str, Any]] = ReactiveList(
        [
            {"id": 1, "title": "Write", "done": Signal(False)},
            {"id": 2, "title": "Ship", "done": Signal(True)},
            {"id": 3, "title": "Verify", "done": Signal(False)},
        ]
    )

    @define_component("rview-filtered-todos")
    def FilteredTodos(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="todos")[
                [
                    li(id=f"todo-{t['id']}", key=t["id"])[t["title"]]
                    for t in todos
                    if (not hide_done.value) or (not t["done"].value)
                ]
            ]

    with TestRenderer.render(FilteredTodos) as result:
        ul_el = result.find_by_attribute("id", "todos")
        assert ul_el is not None
        t1 = result.find_by_attribute("id", "todo-1")
        t2 = result.find_by_attribute("id", "todo-2")
        t3 = result.find_by_attribute("id", "todo-3")
        assert t1 is not None and t2 is not None and t3 is not None
        assert [c.textContent for c in ul_el.childNodes] == ["Write", "Ship", "Verify"]

        hide_done.value = True
        assert [c.textContent for c in ul_el.childNodes] == ["Write", "Verify"]
        assert result.find_by_attribute("id", "todo-1") is t1
        assert result.find_by_attribute("id", "todo-2") is None
        assert result.find_by_attribute("id", "todo-3") is t3

        todos[0]["done"].value = True
        todos[2]["done"].value = True
        assert ul_el.childNodes.length == 0

        todos[0]["done"].value = False
        assert [c.textContent for c in ul_el.childNodes] == ["Write"]

        hide_done.value = False
        assert [c.textContent for c in ul_el.childNodes] == ["Write", "Ship", "Verify"]

        todos.append({"id": 4, "title": "Done4", "done": Signal(True)})
        hide_done.value = True
        assert [c.textContent for c in ul_el.childNodes] == ["Write"]

    groups: ReactiveList[dict[str, Any]] = ReactiveList(
        [
            {"name": "g1", "items": [{"id": 1, "label": "A", "show": Signal(True)}]},
            {
                "name": "g2",
                "items": [
                    {"id": 2, "label": "B", "show": Signal(False)},
                    {"id": 3, "label": "C", "show": Signal(True)},
                ],
            },
        ]
    )

    @define_component("rview-multi-clause")
    def MultiClause(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="mc")[
                [
                    li(id=f"m-{g['name']}-{x['id']}", key=f"{g['name']}-{x['id']}")[x["label"]]
                    for g in groups
                    for x in g["items"]
                    if x["show"].value
                ]
            ]

    with TestRenderer.render(MultiClause) as result:
        mc = result.find_by_attribute("id", "mc")
        assert mc is not None
        assert [c.textContent for c in mc.childNodes] == ["A", "C"]
        ma = result.find_by_attribute("id", "m-g1-1")
        assert ma is not None
        groups[1]["items"][0]["show"].value = True
        assert [c.textContent for c in mc.childNodes] == ["A", "B", "C"]
        assert result.find_by_attribute("id", "m-g1-1") is ma

    records = ReactiveDict({"k1": Signal(0), "k2": Signal(5)})

    @define_component("rview-dict-filtered-rekeyed")
    def DictFilteredRekeyed(context: ComponentContext[None]):
        with reactive_view:
            return div(id="df")[
                [span(id=f"d-{k}", key=f"custom-{k}")[f"{k}:{v.value}"] for k, v in records.items() if v.value > 0]
            ]

    with TestRenderer.render(DictFilteredRekeyed) as result:
        df = result.find_by_attribute("id", "df")
        assert df is not None
        assert [c.textContent for c in df.childNodes] == ["k2:5"]
        s2 = result.find_by_attribute("id", "d-k2")
        assert s2 is not None
        records["k1"].value = 3
        assert [c.textContent for c in df.childNodes] == ["k1:3", "k2:5"]
        assert result.find_by_attribute("id", "d-k2") is s2


@pytest.mark.spec("TEST-RVIEW-013")
def test_reactive_read_sequences_and_static_zero_dep_comprehensions() -> None:
    items = ReactiveList(["a", "b"])
    helper_items = ReactiveList(
        [
            {"id": 1, "label": "H1"},
            {"id": 2, "label": "H2"},
        ]
    )
    records = ReactiveDict({"x": 1, "y": 2})
    count = Signal(0)
    unrelated = Signal(0)

    def visible_items() -> list[dict[str, Any]]:
        return list(helper_items.value)

    @define_component("rview-reactive-read-seqs")
    def ReactiveReadSeqs(context: ComponentContext[None]):
        with reactive_view:
            return div(id="seqs")[
                ul(id="u-val")[[li[x] for x in items.value]],
                ul(id="u-helper")[[li(id=f"h-{x['id']}", key=x["id"])[x["label"]] for x in visible_items()]],
                ul(id="u-dict")[[li(id=f"rv-{k}", key=k)[f"{k}:{v}"] for k, v in records.value.items()]],
                ul(id="u-static-range")[[li[f"n={i}"] for i in range(3)]],
                ul(id="u-static-list")[[li[x] for x in ["a", "b"]]],
                div(id="u-static-inner")[[span(id=f"st-{i}")[f"{i}:{count.value}"] for i in range(2)]],
            ]

    with TestRenderer.render(ReactiveReadSeqs) as result:
        u_val = result.find_by_attribute("id", "u-val")
        u_helper = result.find_by_attribute("id", "u-helper")
        u_dict = result.find_by_attribute("id", "u-dict")
        u_range = result.find_by_attribute("id", "u-static-range")
        u_list = result.find_by_attribute("id", "u-static-list")
        assert u_val and u_helper and u_dict and u_range and u_list

        assert [c.textContent for c in u_val.childNodes] == ["a", "b"]
        assert [c.textContent for c in u_helper.childNodes] == ["H1", "H2"]
        assert [c.textContent for c in u_dict.childNodes] == ["x:1", "y:2"]
        assert [c.textContent for c in u_range.childNodes] == ["n=0", "n=1", "n=2"]
        assert [c.textContent for c in u_list.childNodes] == ["a", "b"]
        assert _consumer_count(unrelated) == 0

        h1 = result.find_by_attribute("id", "h-1")
        rv_x = result.find_by_attribute("id", "rv-x")
        assert h1 is not None and rv_x is not None

        items.append("c")
        helper_items.append({"id": 3, "label": "H3"})
        records["z"] = 3
        del records["y"]
        count.value = 7

        assert [c.textContent for c in u_val.childNodes] == ["a", "b", "c"]
        assert [c.textContent for c in u_helper.childNodes] == ["H1", "H2", "H3"]
        assert result.find_by_attribute("id", "h-1") is h1
        assert [c.textContent for c in u_dict.childNodes] == ["x:1", "z:3"]
        assert result.find_by_attribute("id", "rv-x") is rv_x
        st0 = result.find_by_attribute("id", "st-0")
        st1 = result.find_by_attribute("id", "st-1")
        assert st0 is not None and st0.textContent == "0:7"
        assert st1 is not None and st1.textContent == "1:7"

        items.pop(0)
        items.value = ["only"]
        assert [c.textContent for c in u_val.childNodes] == ["only"]
