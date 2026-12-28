"""Themed Slider component composing the headless Slider with token styling."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._slider import Slider as HeadlessSlider
from webcompy.ui.headless._slider import SliderProps as HeadlessSliderProps

__all__ = ["Slider", "SliderProps", "ThemedSliderProps"]


class ThemedSliderProps(TypedDict, total=False):
    """Props accepted by the themed ``Slider`` component."""

    field: Field[Any]
    value: int | float | SignalBase[Any]
    on_change: Callable[[Any], None]
    min: int | float | str | SignalBase[Any] | None
    max: int | float | str | SignalBase[Any] | None
    step: int | float | str | SignalBase[Any] | None
    marks: Mapping[int | float, str]
    format_value: Callable[[Any], str]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue
    cls_marks: ClassValue
    cls_mark: ClassValue
    cls_readout: ClassValue


SliderProps = ThemedSliderProps

_FRAMEWORK_CLASS = "webcompy-slider"
_INPUT_CLASS = "webcompy-slider-input"
_MARKS_CLASS = "webcompy-slider-marks"
_MARK_CLASS = "webcompy-slider-mark"
_READOUT_CLASS = "webcompy-slider-readout"


@define_component(custom_element_name="webcompy-slider")
def Slider(context: ComponentContext[ThemedSliderProps]) -> Any:
    """Render a themed slider composing the headless ``Slider``.

    Binding, bounds, marks, readout formatting, and the canonical
    touched-and-invalid state follow the headless component contract,
    with token-based default classes supplied by the themed layer.

    Args:
        context: Component context carrying the slider props plus the
            ``cls``, ``cls_input``, ``cls_marks``, ``cls_mark``, and
            ``cls_readout`` props.

    Returns:
        The rendered themed slider element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        ValueError: When ``min`` is not below ``max`` or ``step`` is not
            positive.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessSliderProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
        "cls_marks": cls_attr(_MARKS_CLASS, props.get("cls_marks", None)),
        "cls_mark": cls_attr(_MARK_CLASS, props.get("cls_mark", None)),
        "cls_readout": cls_attr(_READOUT_CLASS, props.get("cls_readout", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]  # type: ignore[typeddict-item]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    for key in ("min", "max", "step"):
        if props.get(key) is not None:
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("marks") is not None:
        headless_props["marks"] = props["marks"]  # type: ignore[typeddict-item]
    if props.get("format_value") is not None:
        headless_props["format_value"] = props["format_value"]  # type: ignore[typeddict-item]
    for key in ("id", "aria_label", "name"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessSlider(headless_props)  # type: ignore[call-arg]
