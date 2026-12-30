"""Themed RangeSlider component binding a dual-thumb numeric range."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._range_slider import RangeSlider as HeadlessRangeSlider
from webcompy.ui.headless._range_slider import RangeSliderProps as HeadlessRangeSliderProps

__all__ = ["RangeSlider", "RangeSliderProps", "ThemedRangeSliderProps"]


class ThemedRangeSliderProps(TypedDict, total=False):
    """Props accepted by the themed ``RangeSlider`` component."""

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


RangeSliderProps = ThemedRangeSliderProps

_ROOT_CLASS = "webcompy-range-slider"
_TRACK_CLASS = "webcompy-range-slider-track"
_RANGE_CLASS = "webcompy-range-slider-range"
_THUMB_CLASS = "webcompy-range-slider-thumb"
_THUMB_LOW_CLASS = "webcompy-range-slider-thumb-low"
_THUMB_HIGH_CLASS = "webcompy-range-slider-thumb-high"
_READOUT_CLASS = "webcompy-range-slider-readout"


@define_component(custom_element_name="webcompy-range-slider")
def RangeSlider(context: ComponentContext[ThemedRangeSliderProps]) -> Any:
    """Render a themed range slider composing the headless control.

    Dual-thumb clamping, accessible bounds, overlap elevation, and
    readout formatting follow the headless component contract, with
    token-based default classes supplied by the themed layer.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the range slider props
            plus the ``cls``, ``cls_track``, ``cls_range``,
            ``cls_thumb``, ``cls_thumb_low``, ``cls_thumb_high``, and
            ``cls_readout`` props.

    Returns:
        The rendered themed range slider element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessRangeSliderProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_track": cls_attr(_TRACK_CLASS, props.get("cls_track", None)),
        "cls_range": cls_attr(_RANGE_CLASS, props.get("cls_range", None)),
        "cls_thumb": cls_attr(_THUMB_CLASS, props.get("cls_thumb", None)),
        "cls_thumb_low": cls_attr(_THUMB_LOW_CLASS, props.get("cls_thumb_low", None)),
        "cls_thumb_high": cls_attr(_THUMB_HIGH_CLASS, props.get("cls_thumb_high", None)),
        "cls_readout": cls_attr(_READOUT_CLASS, props.get("cls_readout", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]
    if props.get("on_change") is not None:
        headless_props["on_change"] = props["on_change"]
    if props.get("min") is not None:
        headless_props["min"] = props["min"]
    if props.get("max") is not None:
        headless_props["max"] = props["max"]
    if props.get("step") is not None:
        headless_props["step"] = props["step"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    if props.get("aria_label_low") is not None:
        headless_props["aria_label_low"] = props["aria_label_low"]
    if props.get("aria_label_high") is not None:
        headless_props["aria_label_high"] = props["aria_label_high"]
    if props.get("format_value") is not None:
        headless_props["format_value"] = props["format_value"]
    if props.get("id") is not None:
        headless_props["id"] = props["id"]
    if props.get("name") is not None:
        headless_props["name"] = props["name"]
    return HeadlessRangeSlider(headless_props)  # type: ignore[call-arg]
