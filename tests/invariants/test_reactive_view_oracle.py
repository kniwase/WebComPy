"""Hypothesis oracle tests for reactive_view comprehensions and keyed reconciliation."""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, li, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy_testing import TestRenderer


@pytest.mark.spec("TEST-RVIEW-005")
@settings(max_examples=25, deadline=None)
@given(
    ops=st.lists(
        st.one_of(
            st.tuples(st.just("append"), st.integers(min_value=1, max_value=99), st.booleans()),
            st.tuples(st.just("pop"), st.integers(min_value=0, max_value=5)),
            st.tuples(st.just("reverse")),
            st.tuples(st.just("toggle_hide")),
            st.tuples(st.just("toggle_item"), st.integers(min_value=0, max_value=5)),
        ),
        min_size=1,
        max_size=15,
    )
)
def test_filtered_list_comprehension_matches_oracle_and_preserves_keyed_nodes(ops: list[tuple[Any, ...]]) -> None:
    hide_done = Signal(False)
    next_id = 100
    items: ReactiveList[dict[str, Any]] = ReactiveList(
        [
            {"id": 1, "label": "i1", "done": Signal(False)},
            {"id": 2, "label": "i2", "done": Signal(True)},
        ]
    )
    used_ids = {1, 2}

    @define_component("rview-oracle-filtered")
    def OracleFiltered(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="oracle-list")[
                [
                    li(id=f"ol-{t['id']}", key=t["id"])[t["label"]]
                    for t in items
                    if (not hide_done.value) or (not t["done"].value)
                ]
            ]

    with TestRenderer.render(OracleFiltered) as result:
        ul_el = result.find_by_attribute("id", "oracle-list")
        assert ul_el is not None
        prev_nodes: dict[int, Any] = {}
        for t in items.value:
            node = result.find_by_attribute("id", f"ol-{t['id']}")
            if node is not None:
                prev_nodes[t["id"]] = node

        for op in ops:
            prev_keys = set(prev_nodes.keys())
            kind = op[0]
            if kind == "append":
                item_id = next_id
                next_id += 1
                used_ids.add(item_id)
                items.append({"id": item_id, "label": f"i{op[1]}-{item_id}", "done": Signal(op[2])})
            elif kind == "pop" and len(items.value) > 0:
                items.pop(op[1] % len(items.value))
            elif kind == "reverse":
                items.reverse()
            elif kind == "toggle_hide":
                hide_done.value = not hide_done.value
            elif kind == "toggle_item" and len(items.value) > 0:
                target = items.value[op[1] % len(items.value)]
                target["done"].value = not target["done"].value

            expected = [t for t in items.value if (not hide_done.value) or (not t["done"].value)]
            assert [c.textContent for c in ul_el.childNodes] == [t["label"] for t in expected]

            new_nodes: dict[int, Any] = {}
            for t in expected:
                node = result.find_by_attribute("id", f"ol-{t['id']}")
                assert node is not None
                if t["id"] in prev_keys:
                    assert node is prev_nodes[t["id"]]
                new_nodes[t["id"]] = node
            prev_nodes = new_nodes


@pytest.mark.spec("TEST-RVIEW-006")
@settings(max_examples=25, deadline=None)
@given(
    ops=st.lists(
        st.one_of(
            st.tuples(st.just("set"), st.sampled_from(["a", "b", "c", "d"]), st.integers(min_value=0, max_value=99)),
            st.tuples(st.just("del"), st.sampled_from(["a", "b", "c", "d"])),
            st.tuples(st.just("clear")),
        ),
        min_size=1,
        max_size=15,
    )
)
def test_reactive_dict_comprehension_matches_oracle_and_preserves_untouched_keys(ops: list[tuple[Any, ...]]) -> None:
    records: ReactiveDict[str, Signal[int]] = ReactiveDict({"a": Signal(1), "b": Signal(2)})

    @define_component("rview-oracle-dict")
    def OracleDict(context: ComponentContext[None]):
        with reactive_view:
            return div(id="oracle-dict")[[span(id=f"od-{k}")[f"{k}:{v.value}"] for k, v in records.items()]]

    with TestRenderer.render(OracleDict) as result:
        wrap = result.find_by_attribute("id", "oracle-dict")
        assert wrap is not None
        prev_nodes = {k: result.find_by_attribute("id", f"od-{k}") for k in records.value}

        for op in ops:
            kind = op[0]
            touched: str | None = None
            cleared = False
            if kind == "set":
                key, val = op[1], op[2]
                if key in records.value:
                    records[key].value = val
                else:
                    records[key] = Signal(val)
                    touched = key
            elif kind == "del":
                key = op[1]
                if key in records.value:
                    del records[key]
                    touched = key
            elif kind == "clear":
                records.clear()
                cleared = True

            expected = [f"{k}:{v.value}" for k, v in records.value.items()]
            assert [c.textContent for c in wrap.childNodes] == expected

            new_nodes: dict[str, Any] = {}
            for k in records.value:
                node = result.find_by_attribute("id", f"od-{k}")
                assert node is not None
                if not cleared and k != touched and k in prev_nodes and prev_nodes[k] is not None:
                    assert node is prev_nodes[k]
                new_nodes[k] = node
            prev_nodes = new_nodes


@pytest.mark.spec("TEST-RVIEW-013")
@settings(max_examples=25, deadline=None)
@given(
    ops=st.lists(
        st.one_of(
            st.tuples(st.just("append"), st.integers(min_value=0, max_value=50)),
            st.tuples(st.just("pop"), st.integers(min_value=0, max_value=5)),
            st.tuples(st.just("replace"), st.lists(st.integers(min_value=0, max_value=20), max_size=5)),
        ),
        min_size=1,
        max_size=12,
    )
)
def test_reactive_value_sequence_comprehension_matches_oracle(ops: list[tuple[Any, ...]]) -> None:
    items = ReactiveList([1, 2])

    @define_component("rview-oracle-seq-value")
    def OracleSeqValue(context: ComponentContext[None]):
        with reactive_view:
            return ul(id="oracle-val")[[li[str(x)] for x in items.value]]

    with TestRenderer.render(OracleSeqValue) as result:
        ul_el = result.find_by_attribute("id", "oracle-val")
        assert ul_el is not None
        for op in ops:
            kind = op[0]
            if kind == "append":
                items.append(op[1])
            elif kind == "pop" and len(items.value) > 0:
                items.pop(op[1] % len(items.value))
            elif kind == "replace":
                items.value = list(op[1])

            assert [c.textContent for c in ul_el.childNodes] == [str(x) for x in items.value]
