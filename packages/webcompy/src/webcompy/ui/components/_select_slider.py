"""Themed SelectSlider component composing the headless SelectSlider."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._select_slider import SelectSlider as HeadlessSelectSlider
from webcompy.ui.headless._select_slider import SelectSliderProps as HeadlessSelectSliderProps

__all__ = ["SelectSlider", "SelectSliderProps", "ThemedSelectSliderProps"]


class ThemedSelectSliderProps(TypedDict, total=False):
    """Props accepted by the themed ``SelectSlider`` component."""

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


SelectSliderProps = ThemedSelectSliderProps

_FRAMEWORK_CLASS = "webcompy-select-slider"
_INPUT_CLASS = "webcompy-select-slider-input"


@define_component(custom_element_name="webcompy-select-slider")
def SelectSlider(context: ComponentContext[ThemedSelectSliderProps]) -> Any:
    """Render a themed select slider composing the headless ``SelectSlider``.

    Index-to-option mapping and ``aria-valuetext`` follow the headless
    component contract, with token-based default classes supplied by
    the themed layer.

    Args:
        context: Component context carrying the select-slider props
            plus the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered themed select-slider element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        ValueError: When ``options`` is empty.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessSelectSliderProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]  # type: ignore[typeddict-item]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    if props.get("options") is not None:
        headless_props["options"] = props["options"]  # type: ignore[typeddict-item]
    for key in ("id", "aria_label", "name"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessSelectSlider(headless_props)  # type: ignore[call-arg]
