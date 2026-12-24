"""Runtime dependency-probing helpers for transformed reactive_view blocks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from webcompy.components._component import Component
from webcompy.components._generator import ComponentGenerator
from webcompy.elements.html._dsl import ElementFactory, SlotEntry, slot
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._element import Element
from webcompy.signal._base import SignalBase
from webcompy.signal._computed import _OwnedComputed
from webcompy.signal._graph import (
    _SENTINEL,
    consumer_after_computation,
    consumer_before_computation,
    consumer_destroy,
)


class _SeededOwnedComputed(_OwnedComputed[Any]):
    """Framework-owned computed seeded from a single initial probe evaluation."""

    _calc: Callable[[], Any]
    _value: Any

    def __init__(self, func: Callable[[], Any]) -> None:
        self._calc = func
        self._value = _SENTINEL
        SignalBase.__init__(self, _SENTINEL)
        self._claimed = False
        self.last_clean_epoch = 0

    def _clone(self) -> _SeededOwnedComputed:
        node = _SeededOwnedComputed(self._calc)
        prev_consumer = consumer_before_computation(node)
        try:
            node._value = self._calc()
        finally:
            consumer_after_computation(node, prev_consumer)
        node.last_clean_epoch = 0
        node._mark_producer_versions()
        return node

    def producer_recompute_value(self) -> None:
        prev_consumer = consumer_before_computation(self)
        old_value = self._value
        try:
            new_value = self._calc()
        finally:
            consumer_after_computation(self, prev_consumer)
        self._mark_producer_versions()
        if (
            old_value is not _SENTINEL and not (new_value is old_value or new_value == old_value)
        ) or old_value is _SENTINEL:
            self.version += 1
        self._value = new_value


def _probe_eval(thunk: Callable[[], Any]) -> tuple[Any, _SeededOwnedComputed | None]:
    node = _SeededOwnedComputed(thunk)
    prev_consumer = consumer_before_computation(node)
    try:
        value = thunk()
    finally:
        consumer_after_computation(node, prev_consumer)
    if node.producers is None:
        consumer_destroy(node)
        return value, None
    node._value = value
    node._mark_producer_versions()
    return value, node


def _is_static_child_result(value: Any) -> bool:
    if isinstance(value, (ElementAbstract, SlotEntry)):
        return True
    if isinstance(value, (list, tuple)):
        return any(_is_static_child_result(item) for item in value)
    return False


def _wc_expr(thunk: Callable[[], Any]) -> Any:
    value, node = _probe_eval(thunk)
    if node is None:
        return value
    if _is_static_child_result(value):
        consumer_destroy(node)
        return value
    return node


def _wc_call(
    callee_fn: Callable[[], Any],
    pos_fn: Callable[[], tuple[Any, ...]],
    elem_kw_fn: Callable[[], dict[str, Any]],
    raw_kw_fn: Callable[[], dict[str, Any]],
) -> Any:
    node = _SeededOwnedComputed(lambda: callee_fn()(*pos_fn(), **raw_kw_fn()))
    prev_consumer = consumer_before_computation(node)
    kind = 0
    callee: Any = None
    result: Any = None
    try:
        callee = callee_fn()
        if isinstance(callee, ElementFactory):
            kind = 1
        elif (
            isinstance(callee, ComponentGenerator)
            or callee is slot
            or (isinstance(callee, type) and issubclass(callee, ElementAbstract))
        ):
            kind = 2
        else:
            result = callee(*pos_fn(), **raw_kw_fn())
    finally:
        consumer_after_computation(node, prev_consumer)

    if kind == 1:
        consumer_destroy(node)
        return callee(*pos_fn(), **elem_kw_fn())
    if kind == 2:
        consumer_destroy(node)
        return callee(*pos_fn(), **raw_kw_fn())
    if node.producers is None or _is_static_child_result(result):
        consumer_destroy(node)
        return result
    node._value = result
    node._mark_producer_versions()
    return node


def _wc_call_assign(
    callee_fn: Callable[[], Any],
    pos_fn: Callable[[], tuple[Any, ...]],
    elem_kw_fn: Callable[[], dict[str, Any]],
    raw_kw_fn: Callable[[], dict[str, Any]],
) -> Any:
    callee = callee_fn()
    if isinstance(callee, ElementFactory):
        return callee(*pos_fn(), **elem_kw_fn())
    return callee(*pos_fn(), **raw_kw_fn())


def _is_dsl_subscript_target(target: Any) -> bool:
    return isinstance(target, (ElementFactory, Element, ComponentGenerator, Component, SlotEntry))


def _wc_sub(
    target_thunk: Callable[[], Any],
    raw_slice_thunk: Callable[[], Any],
    children_thunk: Callable[[], Any],
) -> Any:
    node = _SeededOwnedComputed(lambda: target_thunk()[raw_slice_thunk()])
    prev_consumer = consumer_before_computation(node)
    try:
        target = target_thunk()
        if _is_dsl_subscript_target(target):
            is_dsl = True
            result: Any = None
        else:
            is_dsl = False
            key = raw_slice_thunk()
            result = target[key]
    finally:
        consumer_after_computation(node, prev_consumer)

    if is_dsl:
        consumer_destroy(node)
        return target[children_thunk()]
    if node.producers is None:
        consumer_destroy(node)
        return result
    if _is_static_child_result(result):
        consumer_destroy(node)
        return result
    node._value = result
    node._mark_producer_versions()
    return node


def _wc_sub_assign(
    target_thunk: Callable[[], Any],
    raw_slice_thunk: Callable[[], Any],
    children_thunk: Callable[[], Any],
) -> Any:
    target = target_thunk()
    if _is_dsl_subscript_target(target):
        return target[children_thunk()]
    return target[raw_slice_thunk()]
