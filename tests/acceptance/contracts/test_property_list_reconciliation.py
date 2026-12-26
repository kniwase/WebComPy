"""Hypothesis property tests for keyed list reconciliation against a naive oracle (tier-3)."""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.elements import repeat
from webcompy.signal import ReactiveList
from webcompy_testing import TestRenderer

PROP_SETTINGS = settings(max_examples=40, deadline=None)

_DATA_K_RE = re.compile(r'data-k="([^"]+)"')
_key = st.text(alphabet="abcdefgh", min_size=1, max_size=2).filter(lambda s: '"' not in s)
_op = st.tuples(
    st.sampled_from(["append", "insert", "remove", "pop"]),
    _key,
    st.integers(min_value=0, max_value=3),
)


def _make_page(items: ReactiveList[str]):
    @define_component()
    def ProbeListPage(ctx):
        return html.UL({}, repeat(items, lambda x, k: html.LI({"data-k": k}, x), key=lambda x: x))

    return ProbeListPage


def _html_keys(rendered: str) -> list[str]:
    return _DATA_K_RE.findall(rendered)


@given(
    initial=st.lists(_key, min_size=1, max_size=4, unique=True),
    ops=st.lists(_op, max_size=8),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-LIST-001")
def test_keyed_reconciliation_matches_naive_oracle(initial: list[str], ops: list[tuple[str, str, int]]) -> None:
    items: ReactiveList[str] = ReactiveList(list(initial))
    model = list(initial)
    page = _make_page(items)
    with TestRenderer.render(page) as result:
        assert _html_keys(result.to_html()) == model
        known_nodes = {k: result.find_by_attribute("data-k", k) for k in model}
        for op, key, index in ops:
            if op == "append":
                if key in model:
                    continue
                items.append(key)
                model.append(key)
            elif op == "insert":
                if key in model:
                    continue
                at = min(index, len(model))
                items.insert(at, key)
                model.insert(at, key)
            elif op == "remove":
                if key not in model:
                    continue
                items.remove(key)
                model.remove(key)
            else:
                if not model:
                    continue
                at = min(index, len(model) - 1)
                items.pop(at)
                model.pop(at)
            assert _html_keys(result.to_html()) == model
            for existing in model:
                if existing in known_nodes:
                    assert result.find_by_attribute("data-k", existing) is known_nodes[existing]
            known_nodes = {k: result.find_by_attribute("data-k", k) for k in model}


@given(values=st.lists(st.integers(min_value=-20, max_value=20), max_size=8))
@PROP_SETTINGS
@pytest.mark.spec("TEST-REACT-007")
def test_reactive_list_contents_match_python_list(values: list[int]) -> None:
    items: ReactiveList[int] = ReactiveList([])
    model: list[int] = []
    for value in values:
        items.append(value)
        model.append(value)
        assert list(items.value) == model
    items.reverse()
    model.reverse()
    assert list(items.value) == model
    items.sort()
    model.sort()
    assert list(items.value) == model
    while model:
        assert items.pop() == model.pop()
        assert list(items.value) == model
