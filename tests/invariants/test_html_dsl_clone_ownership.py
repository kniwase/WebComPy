"""Invariant tests for derived element ownership and zero intermediate consumer edges."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import DomNodeRef, switch
from webcompy.exception import WebComPyException
from webcompy.html import div, input_, option, select, span
from webcompy.signal import Signal
from webcompy_testing import TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


@pytest.mark.spec("TEST-HTMLDSL-011")
def test_two_clones_of_bound_and_reactive_base_elements_mount_and_teardown_independently() -> None:
    show = Signal(True)
    pick = Signal("a")
    flag = Signal(False)
    choice = Signal("x")
    num = Signal(1)

    opt = input_(type="radio", value="a", bind=pick)
    pill = span(cls={"active": flag})
    group = select(bind=choice)
    qty = input_(type="number", bind=num)

    assert _consumer_count(pick) == 0
    assert _consumer_count(flag) == 0
    assert _consumer_count(choice) == 0
    assert _consumer_count(num) == 0

    @define_component()
    def CloneComp(context: ComponentContext[None]):
        return div[
            switch(
                {
                    "case": show,
                    "generator": lambda: div[
                        opt,
                        input_(type="radio", value="a", bind=pick),
                        pill["One"],
                        pill["Two"],
                        group[option(value="x")["X"], option(value="y")["Y"]],
                        group[option(value="x")["X"], option(value="y")["Y"]],
                        qty,
                        input_(type="number", bind=num),
                    ],
                },
                default=lambda: span["off"],
            )
        ]

    with TestRenderer.render(CloneComp) as result:
        pills = result.query_selector_all("span")
        assert len(pills) == 2
        assert all(p.getAttribute("class") is None for p in pills)

        flag.value = True
        assert all(p.getAttribute("class") == "active" for p in pills)

        show.value = False
        assert _consumer_count(pick) == 0
        assert _consumer_count(flag) == 0
        assert _consumer_count(choice) == 0
        assert _consumer_count(num) == 0


@pytest.mark.spec("TEST-HTMLDSL-011")
def test_discarded_unmounted_intermediates_leave_zero_consumer_edges() -> None:
    show = Signal(True)
    flag = Signal(False)
    color = Signal("red")
    choice = Signal("x")

    assert _consumer_count(flag) == 0
    assert _consumer_count(color) == 0
    assert _consumer_count(choice) == 0

    @define_component()
    def IntermediateComp(context: ComponentContext[None]):
        return div[
            switch(
                {
                    "case": show,
                    "generator": lambda: div[
                        span(cls={"active": flag})["A"],
                        div(style={"color": color})["B"],
                        select(bind=choice)[option(value="x")["x"]],
                    ],
                },
                default=lambda: span["gone"],
            )
        ]

    with TestRenderer.render(IntermediateComp):
        assert _consumer_count(flag) == 1
        assert _consumer_count(color) == 1
        assert _consumer_count(choice) == 1

        show.value = False
        assert _consumer_count(flag) == 0
        assert _consumer_count(color) == 0
        assert _consumer_count(choice) == 0


@pytest.mark.spec("TEST-HTMLDSL-011")
def test_subscripting_ref_carrying_base_element_twice_raises() -> None:
    node_ref = DomNodeRef()
    box = div(ref=node_ref)
    first = box["A"]
    assert first is not None
    with pytest.raises(WebComPyException):
        _ = box["B"]
