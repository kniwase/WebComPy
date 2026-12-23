"""Hypothesis property tests for the signal graph and effect lifecycle (tier-3)."""

from __future__ import annotations

import itertools

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from webcompy.signal import Computed, EffectHandle, Signal, effect

PROP_SETTINGS = settings(max_examples=60, deadline=None)

_op = st.tuples(st.integers(min_value=0, max_value=1), st.integers(min_value=-10, max_value=10))


def _apply(a: Signal[int], b: Signal[int], ops: list[tuple[int, int]]) -> list[tuple[int, int]]:
    states: list[tuple[int, int]] = [(a.value, b.value)]
    for which, value in ops:
        if which == 0:
            a.value = value
        else:
            b.value = value
        pair = (a.value, b.value)
        if pair != states[-1]:
            states.append(pair)
    return states


@given(
    a0=st.integers(min_value=-10, max_value=10),
    b0=st.integers(min_value=-10, max_value=10),
    ops=st.lists(_op, max_size=12),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-REACT-001")
def test_diamond_effect_observes_consistent_states_exactly_once(a0: int, b0: int, ops: list[tuple[int, int]]) -> None:
    a: Signal[int] = Signal(a0)
    b: Signal[int] = Signal(b0)
    combined = Computed(lambda: a.value + b.value)
    derived = Computed(lambda: combined.value * 10 + a.value)
    observed: list[tuple[int, int, int]] = []
    handle: EffectHandle = effect(lambda: observed.append((combined.value, a.value, derived.value)))
    expected_states = _apply(a, b, ops)
    handle.dispose()
    expected = [(x + y, x, (x + y) * 10 + x) for x, y in expected_states]
    assert observed == expected


@given(
    a0=st.integers(min_value=-10, max_value=10),
    b0=st.integers(min_value=-10, max_value=10),
    ops=st.lists(_op, max_size=12),
    reads=st.lists(st.integers(min_value=0, max_value=3), max_size=12),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-REACT-002")
def test_computed_caching_is_lazy_and_recomputes_at_most_once_per_change(
    a0: int, b0: int, ops: list[tuple[int, int]], reads: list[int]
) -> None:
    a: Signal[int] = Signal(a0)
    b: Signal[int] = Signal(b0)
    calls = 0

    def combine() -> int:
        nonlocal calls
        calls += 1
        return a.value + b.value

    combined = Computed(combine)
    dirty = False
    expected_calls = 1
    assert calls == 1
    read_iter = iter(reads + [0] * (len(ops) + 1))
    for step in range(len(ops) + 1):
        for _ in range(next(read_iter)):
            assert combined.value == a.value + b.value
            if dirty:
                expected_calls += 1
                dirty = False
            assert calls == expected_calls
        if step < len(ops):
            before = (a.value, b.value)
            which, value = ops[step]
            if which == 0:
                a.value = value
            else:
                b.value = value
            if (a.value, b.value) != before:
                dirty = True
            assert calls == expected_calls


@given(
    a0=st.integers(min_value=-10, max_value=10),
    ops=st.lists(st.integers(min_value=-10, max_value=10), max_size=10),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-EFFECT-002")
def test_effect_cleanup_precedes_rerun_and_runs_once_on_dispose(a0: int, ops: list[int]) -> None:
    a: Signal[int] = Signal(a0)
    runs: list[int] = []
    cleanups: list[int] = []

    def run() -> object:
        value = a.value
        runs.append(value)
        return lambda: cleanups.append(value)

    handle = effect(run)
    for value in ops:
        a.value = value
    handle.dispose()
    handle.dispose()
    assert cleanups == runs
    assert runs[0] == a0
    assert all(left != right for left, right in itertools.pairwise(runs))
    settled = list(runs)
    a.value = a0 + 1000
    assert runs == settled


@given(
    flag0=st.booleans(),
    x0=st.integers(min_value=-10, max_value=10),
    y0=st.integers(min_value=-10, max_value=10),
    ops=st.lists(
        st.tuples(st.integers(min_value=0, max_value=2), st.integers(min_value=-10, max_value=10)), max_size=12
    ),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-EFFECT-001")
def test_effect_follows_branch_selected_dependency(flag0: bool, x0: int, y0: int, ops: list[tuple[int, int]]) -> None:
    flag: Signal[bool] = Signal(flag0)
    x: Signal[int] = Signal(x0)
    y: Signal[int] = Signal(y0)
    observed: list[int] = []
    handle = effect(lambda: observed.append(x.value if flag.value else y.value))
    expected: list[int] = [x0 if flag0 else y0]
    model_flag, model_x, model_y = flag0, x0, y0
    subscribed = {"flag", "x" if flag0 else "y"}
    for which, value in ops:
        rerun = False
        if which == 0:
            flag.value = bool(value)
            rerun = bool(value) != model_flag
            model_flag = bool(value)
        elif which == 1:
            x.value = value
            rerun = value != model_x and "x" in subscribed
            model_x = value
        else:
            y.value = value
            rerun = value != model_y and "y" in subscribed
            model_y = value
        if rerun:
            expected.append(model_x if model_flag else model_y)
            subscribed.add("x" if model_flag else "y")
        assert observed == expected
    handle.dispose()
