"""Graph notification, cleanup, and computed-cache semantics (tier-2)."""

from __future__ import annotations

import pytest

from webcompy.signal import Computed, Signal, effect


@pytest.mark.spec("TEST-REACT-001")
def test_effect_reruns_on_change_cleans_up_and_skips_same_value_sets() -> None:
    source = Signal(1)
    events: list[object] = []

    def run() -> object:
        events.append(source.value)
        return lambda: events.append("cleanup")

    handle = effect(run)
    assert events == [1]

    source.value = 2
    assert events == [1, "cleanup", 2]

    source.value = 2
    assert events == [1, "cleanup", 2]

    handle.dispose()
    assert events == [1, "cleanup", 2, "cleanup"]

    source.value = 3
    assert events == [1, "cleanup", 2, "cleanup"]


@pytest.mark.spec("TEST-REACT-001")
def test_effect_uses_on_cleanup_when_fn_returns_non_callable() -> None:
    source = Signal("a")
    events: list[object] = []

    def run() -> None:
        events.append(source.value)

    handle = effect(run, on_cleanup=lambda: events.append("fallback-cleanup"))
    source.value = "b"
    assert events == ["a", "fallback-cleanup", "b"]
    handle.dispose()
    assert events == ["a", "fallback-cleanup", "b", "fallback-cleanup"]


@pytest.mark.spec("TEST-REACT-001")
def test_effect_follows_dynamic_branch_after_switch() -> None:
    flag = Signal(True)
    left = Signal("L0")
    right = Signal("R0")
    seen: list[str] = []

    def run() -> None:
        seen.append(left.value if flag.value else right.value)

    handle = effect(run)
    assert seen == ["L0"]

    left.value = "L1"
    assert seen == ["L0", "L1"]

    flag.value = False
    assert seen == ["L0", "L1", "R0"]

    left.value = "L2"
    assert "L2" not in seen
    assert seen[-1] == "R0"

    right.value = "R1"
    assert seen[-1] == "R1"
    handle.dispose()


@pytest.mark.spec("TEST-REACT-002")
def test_computed_chains_cache_and_recompute_once_per_change() -> None:
    source = Signal(2)
    unrelated = Signal(0)
    doubled_runs = 0
    plus_one_runs = 0

    def double() -> int:
        nonlocal doubled_runs
        doubled_runs += 1
        return source.value * 2

    def plus_one() -> int:
        nonlocal plus_one_runs
        plus_one_runs += 1
        return doubled.value + 1

    doubled = Computed(double)
    plus_one_c = Computed(plus_one)
    assert plus_one_c.value == 5
    assert (doubled_runs, plus_one_runs) == (1, 1)

    assert plus_one_c.value == 5
    assert (doubled_runs, plus_one_runs) == (1, 1)

    unrelated.value = 99
    assert plus_one_c.value == 5
    assert (doubled_runs, plus_one_runs) == (1, 1)

    source.value = 2
    assert plus_one_c.value == 5
    assert (doubled_runs, plus_one_runs) == (1, 1)

    source.value = 3
    assert plus_one_c.value == 7
    assert (doubled_runs, plus_one_runs) == (2, 2)


@pytest.mark.spec("TEST-REACT-014")
def test_diamond_effect_sees_consistent_values_once_per_set() -> None:
    source = Signal(1)
    doubled = Computed(lambda: source.value * 2)
    seen: list[tuple[int, int]] = []

    def run() -> None:
        seen.append((source.value, doubled.value))

    handle = effect(run)
    source.value = 5
    assert seen == [(1, 2), (5, 10)]
    handle.dispose()


@pytest.mark.spec("TEST-REACT-011")
def test_disposing_one_effect_leaves_sibling_effect_live() -> None:
    source = Signal(0)
    first: list[int] = []
    second: list[int] = []

    handle_one = effect(lambda: first.append(source.value))
    handle_two = effect(lambda: second.append(source.value))
    assert first == [0]
    assert second == [0]

    handle_one.dispose()
    handle_one.dispose()
    source.value = 1
    assert first == [0]
    assert second == [0, 1]

    handle_two.dispose()
    source.value = 2
    assert first == [0]
    assert second == [0, 1]


@pytest.mark.spec("TEST-REACT-002")
def test_computed_recomputes_after_dependency_switch() -> None:
    flag = Signal(True)
    left = Signal(1)
    right = Signal(10)
    runs = 0

    def pick() -> int:
        nonlocal runs
        runs += 1
        return left.value if flag.value else right.value

    picked = Computed(pick)
    assert picked.value == 1
    assert runs == 1

    right.value = 11
    assert picked.value == 1
    assert runs == 1

    flag.value = False
    assert picked.value == 11
    assert runs == 2

    left.value = 2
    assert picked.value == 11

    runs_before_right_set = runs
    right.value = 12
    assert picked.value == 12
    assert runs > runs_before_right_set
