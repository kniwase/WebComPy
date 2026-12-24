"""Invariant tests for zero-dependency probe disposal and single-owner computed cleanup."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import switch
from webcompy.html import button, div, li, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import ReactiveList, Signal
from webcompy_testing import TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


@pytest.mark.spec("INV-RVIEW-003")
def test_zero_dependency_expressions_leave_zero_consumer_edges() -> None:
    unrelated = Signal(0)

    @define_component("rview-zero-dep-comp")
    def ZeroDepComp(context: ComponentContext[None]):
        with reactive_view:
            if True:
                return div(title="hi".upper(), data_k=str(1 + 2))[
                    span["static".upper()],
                    span["a" if False else "b"],
                    ul[[li[str(i)] for i in range(3)]],
                ]
            return div["never"]

    with TestRenderer.render(ZeroDepComp) as result:
        html = result.to_html()
        assert "STATIC" in html
        assert "0" in html and "2" in html
        assert _consumer_count(unrelated) == 0


@pytest.mark.spec("INV-RVIEW-004")
def test_dsl_attribute_and_inner_cls_style_probes_release_all_edges_on_toggle_and_unmount() -> None:
    show = Signal(True)
    flag = Signal(False)
    mode = Signal("a")
    hide_done = Signal(False)
    color = Signal("red")
    n = Signal(1)
    draft = Signal("init")
    todos = ReactiveList(
        [
            {"id": 1, "label": "One", "done": False},
            {"id": 2, "label": "Two", "done": True},
        ]
    )

    assert _consumer_count(flag) == 0
    assert _consumer_count(mode) == 0
    assert _consumer_count(hide_done) == 0
    assert _consumer_count(color) == 0
    assert _consumer_count(n) == 0
    assert _consumer_count(draft) == 0
    assert _consumer_count(todos) == 0

    @define_component("rview-owned-inner")
    def OwnedInner(context: ComponentContext[None]):
        with reactive_view:
            if mode.value == "a":
                return div(
                    cls={"base": True, "active": flag.value},
                    style={"color": color.value},
                    attrs={"data-n": f"{n.value}"},
                )[
                    span[f"draft={draft.value}"],
                    button(disabled=not flag.value)["Go"],
                    ul[[li(key=t["id"])[t["label"]] for t in todos if (not hide_done.value) or (not t["done"])]],
                ]
            return span["b-mode"]

    @define_component("rview-owned-host")
    def OwnedHost(context: ComponentContext[None]):
        return div[
            switch(
                {"case": show, "generator": lambda: OwnedInner()},
                default=lambda: span["off"],
            )
        ]

    with TestRenderer.render(OwnedHost):
        mounted_flag = _consumer_count(flag)
        mounted_mode = _consumer_count(mode)
        mounted_hide = _consumer_count(hide_done)
        mounted_color = _consumer_count(color)
        mounted_n = _consumer_count(n)
        mounted_draft = _consumer_count(draft)
        mounted_todos = _consumer_count(todos)
        assert mounted_flag >= 1
        assert mounted_mode == 1
        assert mounted_hide == 1
        assert mounted_color == 1
        assert mounted_n == 1
        assert mounted_draft == 1
        assert mounted_todos == 1

        for i in range(100):
            mode.value = "b"
            assert _consumer_count(flag) == 0
            assert _consumer_count(hide_done) == 0
            assert _consumer_count(color) == 0
            assert _consumer_count(n) == 0
            assert _consumer_count(draft) == 0
            assert _consumer_count(todos) == 0
            mode.value = "a"

            show.value = False
            assert _consumer_count(flag) == 0
            assert _consumer_count(mode) == 0
            assert _consumer_count(hide_done) == 0
            assert _consumer_count(color) == 0
            assert _consumer_count(n) == 0
            assert _consumer_count(draft) == 0
            assert _consumer_count(todos) == 0

            show.value = True
            assert _consumer_count(flag) == mounted_flag
            assert _consumer_count(mode) == mounted_mode
            assert _consumer_count(hide_done) == mounted_hide
            assert _consumer_count(color) == mounted_color
            assert _consumer_count(n) == mounted_n
            assert _consumer_count(draft) == mounted_draft
            assert _consumer_count(todos) == mounted_todos
            n.value = i + 2

        show.value = False
        assert _consumer_count(flag) == 0
        assert _consumer_count(mode) == 0
        assert _consumer_count(hide_done) == 0
        assert _consumer_count(color) == 0
        assert _consumer_count(n) == 0
        assert _consumer_count(draft) == 0
        assert _consumer_count(todos) == 0
