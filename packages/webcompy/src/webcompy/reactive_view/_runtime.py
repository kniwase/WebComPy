"""Runtime dependency-probing helpers for transformed reactive_view blocks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from webcompy.components._component import Component
from webcompy.components._generator import ComponentGenerator
from webcompy.elements.html._dsl import ElementFactory, SlotEntry, _flatten_children, slot
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._element import Element
from webcompy.elements.types._fragment import FragmentElement
from webcompy.elements.types._repeat import RepeatElement
from webcompy.elements.types._switch import SwitchElement
from webcompy.elements.types._text import NewLine, TextElement
from webcompy.reactive_view._slot import ReactiveViewSlot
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
        failed = False
        try:
            node._value = self._calc()
        except BaseException:
            failed = True
            raise
        finally:
            consumer_after_computation(node, prev_consumer)
            if failed:
                consumer_destroy(node)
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
            old_value is not _SENTINEL
            and not (new_value is old_value or (type(new_value) is type(old_value) and new_value == old_value))
        ) or old_value is _SENTINEL:
            self.version += 1
        self._value = new_value


def _probe_eval(thunk: Callable[[], Any]) -> tuple[Any, _SeededOwnedComputed | None]:
    node = _SeededOwnedComputed(thunk)
    prev_consumer = consumer_before_computation(node)
    failed = False
    try:
        value = thunk()
    except BaseException:
        failed = True
        raise
    finally:
        consumer_after_computation(node, prev_consumer)
        if failed:
            consumer_destroy(node)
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
    failed = False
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
    except BaseException:
        failed = True
        raise
    finally:
        consumer_after_computation(node, prev_consumer)
        if failed:
            consumer_destroy(node)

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
    failed = False
    try:
        target = target_thunk()
        if _is_dsl_subscript_target(target):
            is_dsl = True
            result: Any = None
        else:
            is_dsl = False
            key = raw_slice_thunk()
            result = target[key]
    except BaseException:
        failed = True
        raise
    finally:
        consumer_after_computation(node, prev_consumer)
        if failed:
            consumer_destroy(node)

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


def _to_fragment_children(items: list[Any] | tuple[Any, ...]) -> list[ElementAbstract]:
    children: list[ElementAbstract] = []
    for item in _flatten_children(tuple(items), allow_slot_entry=False):
        if isinstance(item, ElementAbstract):
            children.append(item)
        else:
            children.append(TextElement(item))
    return children


def _wc_norm(value: Any) -> Any:
    if value is None or value is False:
        return None
    if value is True:
        raise TypeError("Boolean True is not a valid child node")
    if isinstance(value, (ElementAbstract, SignalBase, str)):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, ElementFactory):
        if value.is_void:
            return NewLine() if value.tag_name == "br" else Element(cast("HtmlTags", value.tag_name))
        raise TypeError(f"Non-void element factory <{value.tag_name}> must be called or subscripted before use")
    if isinstance(value, (list, tuple)):
        return FragmentElement(_to_fragment_children(value))
    raise TypeError(f"Unsupported view result type: {type(value).__name__}")


def _make_norm_gen(gen_fn: Callable[[], Any]) -> Callable[[], Any]:
    def _gen() -> Any:
        return _wc_norm(gen_fn())

    return _gen


def _wc_slot(value: Any) -> ReactiveViewSlot:
    norm = _wc_norm(value)
    if norm is None:
        return ReactiveViewSlot([])
    if isinstance(norm, ElementAbstract):
        return ReactiveViewSlot([norm])
    return ReactiveViewSlot([TextElement(norm)])


def _wc_switch(
    cases: list[tuple[Callable[[], Any], Callable[[], Any]]],
    default_fn: Callable[[], Any] | None,
) -> Any:
    norm_cases = [(cond_fn, _make_norm_gen(gen_fn)) for cond_fn, gen_fn in cases]
    norm_default: Callable[[], Any] = _make_norm_gen(default_fn) if default_fn is not None else (lambda: None)

    for idx, (cond_fn, norm_gen) in enumerate(norm_cases):
        remaining = norm_cases[idx:]

        def _eval_remaining(
            rem: list[tuple[Callable[[], Any], Callable[[], Any]]] = remaining,
        ) -> list[tuple[bool, Callable[[], Any]]]:
            out: list[tuple[bool, Callable[[], Any]]] = []
            for c_fn, g_fn in rem:
                matched = bool(c_fn())
                out.append((matched, g_fn))
                if matched:
                    break
            return out

        probe = _SeededOwnedComputed(_eval_remaining)
        prev_consumer = consumer_before_computation(probe)
        failed = False
        v0 = False
        is_reactive = False
        initial: list[tuple[bool, Callable[[], Any]]] = []
        try:
            v0 = bool(cond_fn())
            if probe.producers is not None:
                is_reactive = True
                initial.append((v0, norm_gen))
                if not v0:
                    for c_fn, g_fn in remaining[1:]:
                        matched = bool(c_fn())
                        initial.append((matched, g_fn))
                        if matched:
                            break
        except BaseException:
            failed = True
            raise
        finally:
            consumer_after_computation(probe, prev_consumer)
            if failed:
                consumer_destroy(probe)

        if not is_reactive:
            consumer_destroy(probe)
            if v0:
                return norm_gen()
            continue

        probe._value = initial
        probe._mark_producer_versions()
        return SwitchElement(probe, norm_default)

    return norm_default()


def _wc_repeat_list(
    seq_thunk: Callable[[], Any],
    body_fn: Callable[[Any], Any],
    key_fn: Callable[[Any], Any] | None,
) -> Any:
    def _eval_list() -> list[Any]:
        raw_val = seq_thunk()
        return list(raw_val.value) if isinstance(raw_val, SignalBase) else list(raw_val)

    probe = _SeededOwnedComputed(_eval_list)
    prev_consumer = consumer_before_computation(probe)
    failed = False
    raw: Any = None
    is_direct_signal = False
    materialized: list[Any] = []
    try:
        raw = seq_thunk()
        is_direct_signal = probe.producers is None and isinstance(raw, SignalBase)
        if not is_direct_signal:
            materialized = list(raw.value) if isinstance(raw, SignalBase) else list(raw)
    except BaseException:
        failed = True
        raise
    finally:
        consumer_after_computation(probe, prev_consumer)
        if failed:
            consumer_destroy(probe)

    if is_direct_signal:
        consumer_destroy(probe)
        if isinstance(raw.value, list):
            if key_fn is not None:
                return RepeatElement(raw, lambda item, _k: _wc_norm(body_fn(item)), key=key_fn)
            return RepeatElement(raw, lambda item: _wc_norm(body_fn(item)))
        rows, sig_probe = _probe_eval(lambda: list(raw.value))
        if sig_probe is None:
            return [body_fn(item) for item in rows]
        if key_fn is not None:
            return RepeatElement(sig_probe, lambda item, _k: _wc_norm(body_fn(item)), key=key_fn)
        return RepeatElement(sig_probe, lambda item: _wc_norm(body_fn(item)))

    if probe.producers is None:
        consumer_destroy(probe)
        return [body_fn(item) for item in materialized]

    probe._value = materialized
    probe._mark_producer_versions()
    if key_fn is not None:
        return RepeatElement(probe, lambda item, _k: _wc_norm(body_fn(item)), key=key_fn)
    return RepeatElement(probe, lambda item: _wc_norm(body_fn(item)))


def _wc_repeat_dict(
    mapping_thunk: Callable[[], Any],
    body_fn: Callable[[Any, Any], Any],
    key_is_k: bool = False,
) -> Any:
    def _eval_items() -> list[tuple[Any, Any]]:
        raw_val = mapping_thunk()
        target = raw_val.value if isinstance(raw_val, SignalBase) else raw_val
        return list(target.items())

    probe = _SeededOwnedComputed(_eval_items)
    prev_consumer = consumer_before_computation(probe)
    failed = False
    raw: Any = None
    is_direct_signal = False
    materialized: list[tuple[Any, Any]] = []
    try:
        raw = mapping_thunk()
        is_direct_signal = probe.producers is None and isinstance(raw, SignalBase)
        if not is_direct_signal:
            target = raw.value if isinstance(raw, SignalBase) else raw
            materialized = list(target.items())
    except BaseException:
        failed = True
        raise
    finally:
        consumer_after_computation(probe, prev_consumer)
        if failed:
            consumer_destroy(probe)

    if is_direct_signal and isinstance(raw.value, dict):
        consumer_destroy(probe)
        return RepeatElement(raw, lambda v, k: _wc_norm(body_fn(k, v)))

    if is_direct_signal:
        consumer_destroy(probe)
        rows, sig_probe = _probe_eval(lambda: list(raw.value.items()))
        if sig_probe is None:
            return [body_fn(k, v) for k, v in rows]
        if key_is_k:
            return RepeatElement(
                sig_probe,
                lambda pair, _k: _wc_norm(body_fn(pair[0], pair[1])),
                key=lambda pair: pair[0],
            )
        return RepeatElement(sig_probe, lambda pair: _wc_norm(body_fn(pair[0], pair[1])))

    if probe.producers is None:
        consumer_destroy(probe)
        return [body_fn(k, v) for k, v in materialized]

    probe._value = materialized
    probe._mark_producer_versions()
    if key_is_k:
        return RepeatElement(
            probe,
            lambda pair, _k: _wc_norm(body_fn(pair[0], pair[1])),
            key=lambda pair: pair[0],
        )
    return RepeatElement(probe, lambda pair: _wc_norm(body_fn(pair[0], pair[1])))


def _wc_repeat_computed(
    items_thunk: Callable[[], list[tuple[Any, ...]]],
    body_fn: Callable[..., Any],
    key_fn: Callable[..., Any] | None,
) -> Any:
    rows, node = _probe_eval(items_thunk)
    if node is None:
        return [body_fn(*row) for row in rows]
    if key_fn is not None:
        return RepeatElement(
            node,
            lambda row, _k: _wc_norm(body_fn(*row)),
            key=lambda row: key_fn(*row),
        )
    return RepeatElement(node, lambda row: _wc_norm(body_fn(*row)))
