"""Headless SelectSlider control mapping ordered options onto a range input."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    optional_text_attrs,
    resolve_bind_target,
)

__all__ = ["SelectSlider", "SelectSliderProps"]


class SelectSliderProps(TypedDict, total=False):
    """Props accepted by the headless ``SelectSlider`` component."""

    field: Field[Any]
    value: str | SignalBase[Any]
    on_change: Callable[[Any], None]
    options: Sequence[str]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-select-slider"
_INPUT_CLASS = "webcompy-headless-select-slider-input"


@define_component(custom_element_name="headless-select-slider")
def SelectSlider(context: ComponentContext[SelectSliderProps]) -> Any:
    """Render a range input stepping through ordered discrete options.

    Each index of the non-empty ``options`` sequence maps onto one
    position of a native range input; moving the input writes the
    selected option back to either a forms-module ``Field`` (``field``
    prop) or a raw value (``value`` plus optional ``on_change``), and
    supplying both is an error. The input exposes ``aria-valuetext``
    matching the selected option label.

    Args:
        context: Component context carrying the select-slider props
            plus the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered headless select-slider element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.
        ValueError: When ``options`` is empty.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    options_list: list[str] = list(props.get("options") or [])
    if not options_list:
        raise ValueError("options must be a non-empty sequence")

    ctx = form_field_context()
    bind = resolve_bind_target(props, "SelectSlider")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("SelectSlider 'on_change' requires a bound 'field' or 'value'")

    disabled_raw = props.get("disabled", False)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    signal = bind.signal
    current = signal.value if signal is not None else None
    if current in options_list:
        initial_index = options_list.index(current)
    else:
        initial_index = 0
        if signal is not None:
            signal.value = options_list[0]

    index_signal = use_state(lambda idx=initial_index: idx)
    expected: dict[str, Any] = {"value": options_list[initial_index]}

    if signal is not None:

        def _on_external(new_value: Any) -> None:
            if new_value == expected["value"]:
                return
            expected["value"] = new_value
            if new_value in options_list:
                index_signal.value = options_list.index(new_value)
            else:
                index_signal.value = 0

        consumer = signal.on_after_updating(_on_external)

        def _destroy() -> None:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)

        _register_before_destroy_chained(_destroy)

    def _write_option(option: str) -> None:
        expected["value"] = option
        if signal is not None:
            signal.value = option

    def _on_input(ev: Any) -> None:
        if _is_disabled():
            return
        target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
        raw = getattr(target, "value", None) if target is not None else None
        if raw is None:
            raw = index_signal.value
        try:
            idx = int(float(str(raw)))
        except (TypeError, ValueError):
            return
        idx = max(0, min(idx, len(options_list) - 1))
        index_signal.value = idx
        option = options_list[idx]
        if bind.field is not None:
            bind.field.dirty.value = True
            with contextlib.suppress(Exception):
                bind.field._clear_parse_error()
        _write_option(option)
        if on_change is not None:
            on_change(option)

    def _on_blur(_ev: Any = None) -> None:
        if bind.field is not None:
            bind.field.touched.value = True

    def _aria_now() -> str:
        idx = index_signal.value
        if not isinstance(idx, int) or idx < 0 or idx >= len(options_list):
            idx = 0
        return str(idx)

    def _aria_text() -> str:
        idx = index_signal.value
        if not isinstance(idx, int) or idx < 0 or idx >= len(options_list):
            idx = 0
        return str(options_list[idx])

    state = control_state(bind.field, ctx)
    base: dict[str, Any] = {
        "type": "range",
        "min": 0,
        "max": len(options_list) - 1,
        "step": 1,
        "value": index_signal,
        "aria-valuemin": "0",
        "aria-valuemax": str(len(options_list) - 1),
        "aria-valuenow": use_computed(_aria_now),
        "aria-valuetext": use_computed(_aria_text),
        **optional_text_attrs(props, ("name", "disabled", "required")),
    }
    attrs = compose_attrs(
        base,
        framework_class=_INPUT_CLASS,
        props=props,
        state=state,
        control_id=compose_control_id(props, ctx),
    )
    attrs["class"] = cls_attr(_INPUT_CLASS, props.get("cls_input", None))
    attrs["@input"] = _on_input
    attrs["@blur"] = _on_blur
    input_el = create_element("input", attrs)

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        input_el,
    )
