"""Headless RangeSlider component binding a dual-thumb numeric range."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._numeric_utils import _to_decimal, _unwrap

__all__ = ["RangeSlider", "RangeSliderProps"]


class RangeSliderProps(TypedDict, total=False):
    """Props accepted by the headless ``RangeSlider`` component."""

    value: tuple[int | float, int | float] | Sequence[int | float] | SignalBase[Any]
    on_change: Callable[[Any], None]
    min: int | float | str | SignalBase[Any] | None
    max: int | float | str | SignalBase[Any] | None
    step: int | float | str | SignalBase[Any] | None
    disabled: bool | SignalBase[bool]
    aria_label: str
    aria_label_low: str
    aria_label_high: str
    format_value: Callable[[Any], str]
    id: str
    name: str
    cls: ClassValue
    cls_track: ClassValue
    cls_range: ClassValue
    cls_thumb: ClassValue
    cls_thumb_low: ClassValue
    cls_thumb_high: ClassValue
    cls_readout: ClassValue


_ROOT_CLASS = "webcompy-headless-range-slider"
_TRACK_CLASS = "webcompy-headless-range-slider-track"
_RANGE_CLASS = "webcompy-headless-range-slider-range"
_THUMB_CLASS = "webcompy-headless-range-slider-thumb"
_THUMB_LOW_CLASS = "webcompy-headless-range-slider-thumb-low"
_THUMB_HIGH_CLASS = "webcompy-headless-range-slider-thumb-high"
_READOUT_CLASS = "webcompy-headless-range-slider-readout"


@define_component(custom_element_name="headless-range-slider")
def RangeSlider(context: ComponentContext[RangeSliderProps]) -> Any:
    """Render two synchronized range thumbs bound to a numeric pair.

    Both thumbs share the full ``min`` to ``max`` track coordinate
    space while their accessible value bounds clamp to the bound
    pair, so thumb movement never crosses: the low thumb clamps to
    ``[min, high]`` and the high thumb to ``[low, max]``. Updates
    write the ``(low, high)`` tuple atomically and invoke
    ``on_change`` once. When both thumbs meet, the active thumb is
    elevated so either thumb remains operable.

    Args:
        context: Component context carrying the range slider props
            plus the ``cls``, ``cls_track``, ``cls_range``,
            ``cls_thumb``, ``cls_thumb_low``, ``cls_thumb_high``, and
            ``cls_readout`` props.

    Returns:
        The rendered headless range slider element.

    Raises:
        ValueError: When ``min`` is not below ``max`` or ``step`` is not
            positive.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_change = props.get("on_change")
    format_value = props.get("format_value")
    disabled_raw = props.get("disabled", False)
    min_raw = props.get("min")
    max_raw = props.get("max")
    step_raw = props.get("step")

    def _read_min_max() -> tuple[Decimal, Decimal] | None:
        current_min = _unwrap(min_raw, 0)
        if current_min is None:
            current_min = 0
        current_max = _unwrap(max_raw, 100)
        if current_max is None:
            current_max = 100
        try:
            current_min_dec = _to_decimal(current_min, "min")
            current_max_dec = _to_decimal(current_max, "max")
        except ValueError:
            return None
        if current_min_dec >= current_max_dec:
            return None
        return (current_min_dec, current_max_dec)

    initial_min = _unwrap(min_raw, 0)
    if initial_min is None:
        initial_min = 0
    initial_max = _unwrap(max_raw, 100)
    if initial_max is None:
        initial_max = 100
    initial_step = _unwrap(step_raw, 1)
    if initial_step is None:
        initial_step = 1
    min_dec = _to_decimal(initial_min, "min")
    max_dec = _to_decimal(initial_max, "max")
    step_dec = _to_decimal(initial_step, "step")
    if min_dec >= max_dec:
        raise ValueError("min must be less than max")
    if step_dec <= 0:
        raise ValueError("step must be greater than zero")

    last_valid_bounds: list[tuple[Decimal, Decimal]] = [(min_dec, max_dec)]

    def _bounds() -> tuple[Decimal, Decimal]:
        parsed = _read_min_max()
        if parsed is not None:
            last_valid_bounds[0] = parsed
            return parsed
        return last_valid_bounds[0]

    def _is_integral_mode() -> bool:
        current_min_dec, current_max_dec = _bounds()
        raw_step = _unwrap(step_raw, 1)
        if raw_step is None:
            raw_step = 1
        try:
            current_step_dec = _to_decimal(raw_step, "step")
        except ValueError:
            return False
        if current_step_dec <= 0:
            return False
        return (
            current_min_dec == current_min_dec.to_integral_value()
            and current_max_dec == current_max_dec.to_integral_value()
            and current_step_dec == current_step_dec.to_integral_value()
        )

    value_raw = props.get("value")
    external_value: Any = value_raw if isinstance(value_raw, SignalBase) else None
    internal_value: Any = None
    if external_value is None:
        internal_value = use_state(lambda: list(value_raw) if isinstance(value_raw, (list, tuple)) else value_raw)

    active_thumb = use_state("range-slider-active-thumb", lambda: "low")

    def _bound_raw() -> Any:
        if external_value is not None:
            return external_value.value
        if internal_value is not None:
            return internal_value.value
        return value_raw

    def _raw_pair() -> tuple[Any, Any]:
        raw = _bound_raw()
        if raw is None:
            current_min_dec, current_max_dec = _bounds()
            return (current_min_dec, current_max_dec)
        if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
            items = list(raw)
            if len(items) >= 2:
                return (items[0], items[1])
            if len(items) == 1:
                return (items[0], items[0])
            current_min_dec, current_max_dec = _bounds()
            return (current_min_dec, current_max_dec)
        return (raw, raw)

    def _pair_decimals() -> tuple[Decimal, Decimal]:
        current_min_dec, current_max_dec = _bounds()
        low_raw, high_raw = _raw_pair()
        low = current_min_dec if low_raw is None else _to_decimal(low_raw, "value")
        high = current_max_dec if high_raw is None else _to_decimal(high_raw, "value")
        low = min(max(low, current_min_dec), current_max_dec)
        high = min(max(high, current_min_dec), current_max_dec)
        if low > high:
            low = high
        return (low, high)

    def _convert(value: Decimal) -> int | float:
        if _is_integral_mode() and value == value.to_integral_value():
            return int(value)
        return float(value)

    def _current_pair() -> tuple[int | float, int | float]:
        low, high = _pair_decimals()
        return (_convert(low), _convert(high))

    def _is_disabled() -> bool:
        return bool(_unwrap(disabled_raw, False))

    def _attr_number(raw: Any, default: Any) -> str:
        value = _unwrap(raw, default)
        return str(default if value is None else value)

    def _is_elevated(which: str) -> bool:
        current_min_dec, current_max_dec = _bounds()
        low, high = _pair_decimals()
        if low != high:
            return False
        if which == "low" and low == current_max_dec:
            return True
        if which == "high" and high == current_min_dec:
            return True
        return bool(active_thumb.value == which)

    def _set_active(which: str) -> None:
        active_thumb.value = which

    def _on_thumb_input(which: str, event_obj: Any) -> None:
        target = getattr(event_obj, "target", None)
        if target is None and isinstance(event_obj, dict):
            target = event_obj.get("target")
        if target is None:
            return
        raw_value = getattr(target, "value", None)
        if raw_value is None or raw_value == "":
            return
        try:
            parsed = _to_decimal(raw_value, "value")
        except ValueError:
            return
        _set_active(which)
        current_min_dec, current_max_dec = _bounds()
        low, high = _pair_decimals()
        if which == "low":
            new_low = min(max(parsed, current_min_dec), high)
            new_high = high
        else:
            new_low = low
            new_high = min(max(parsed, low), current_max_dec)
        pair = (_convert(new_low), _convert(new_high))
        clamped = pair[0] if which == "low" else pair[1]
        with contextlib.suppress(Exception):
            target.value = str(clamped)
        if external_value is not None:
            with contextlib.suppress(Exception):
                external_value.value = pair
        elif internal_value is not None:
            internal_value.value = pair
        if callable(on_change):
            on_change(pair)

    def _make_active_handler(which: str) -> Callable[[Any], None]:
        def _handler(_event_obj: Any = None) -> None:
            _set_active(which)

        return _handler

    def _make_thumb(which: str) -> Any:
        is_low = which == "low"
        thumb_base = _THUMB_LOW_CLASS if is_low else _THUMB_HIGH_CLASS
        label_raw = props.get("aria_label_low" if is_low else "aria_label_high")

        def _now() -> str:
            low, high = _pair_decimals()
            return str(_convert(low if is_low else high))

        def _value_min() -> str:
            if is_low:
                current_min_dec, _current_max_dec = _bounds()
                return str(_convert(current_min_dec))
            low, _high = _pair_decimals()
            return str(_convert(low))

        def _value_max() -> str:
            if is_low:
                _low, high = _pair_decimals()
                return str(_convert(high))
            _current_min_dec, current_max_dec = _bounds()
            return str(_convert(current_max_dec))

        def _style() -> str:
            return "z-index: 3;" if _is_elevated(which) else "z-index: 2;"

        def _data_active() -> str:
            return "true" if _is_elevated(which) else "false"

        thumb_attrs: dict[str, Any] = {
            "type": "range",
            "min": use_computed(lambda: str(_convert(_bounds()[0]))),
            "max": use_computed(lambda: str(_convert(_bounds()[1]))),
            "step": use_computed(lambda: _attr_number(step_raw, 1)),
            "value": use_computed(_now),
            "aria-valuemin": use_computed(_value_min),
            "aria-valuemax": use_computed(_value_max),
            "aria-valuenow": use_computed(_now),
            "class": cls_attr(
                f"{_THUMB_CLASS} {thumb_base}",
                props.get("cls_thumb", None),
                props.get("cls_thumb_low" if is_low else "cls_thumb_high", None),
            ),
            "style": use_computed(_style),
            "data-active": use_computed(_data_active),
            event("input"): lambda ev, w=which: _on_thumb_input(w, ev),
            event("focus"): _make_active_handler(which),
            event("pointerdown"): _make_active_handler(which),
            event("mousedown"): _make_active_handler(which),
        }
        if label_raw is not None:
            thumb_attrs["aria-label"] = str(_unwrap(label_raw, ""))
        if isinstance(disabled_raw, SignalBase):
            thumb_attrs["disabled"] = use_computed(lambda: _is_disabled())
        elif bool(disabled_raw):
            thumb_attrs["disabled"] = True
        return create_element("input", thumb_attrs)

    def _range_style() -> str:
        current_min_dec, current_max_dec = _bounds()
        low, high = _pair_decimals()
        span = current_max_dec - current_min_dec
        left = float((low - current_min_dec) / span * 100)
        width = float((high - low) / span * 100)
        return f"left: {left:g}%; width: {width:g}%;"

    def _readout_text() -> str:
        low, high = _current_pair()
        if callable(format_value):
            return f"{format_value(low)} - {format_value(high)}"
        return f"{low} - {high}"

    range_el = create_element(
        "div",
        {
            "class": cls_attr(_RANGE_CLASS, props.get("cls_range", None)),
            "style": use_computed(_range_style),
        },
    )
    low_thumb = _make_thumb("low")
    high_thumb = _make_thumb("high")
    track_el = create_element(
        "div",
        {"class": cls_attr(_TRACK_CLASS, props.get("cls_track", None))},
        range_el,
        low_thumb,
        high_thumb,
    )
    readout_el = create_element(
        "span",
        {"class": cls_attr(_READOUT_CLASS, props.get("cls_readout", None))},
        use_computed(_readout_text),
    )

    root_attrs: dict[str, Any] = {"class": cls_attr(_ROOT_CLASS, props.get("cls", None))}
    aria_label = props.get("aria_label")
    if aria_label is not None:
        root_attrs["aria-label"] = str(_unwrap(aria_label, ""))
        root_attrs["role"] = "group"
    if props.get("id"):
        root_attrs["id"] = props["id"]
    return create_element("div", root_attrs, track_el, readout_el)
