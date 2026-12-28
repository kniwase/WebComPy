"""Themed SegmentedControl component composing the headless SegmentedControl."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._segmented_control import SegmentedControl as HeadlessSegmentedControl
from webcompy.ui.headless._segmented_control import SegmentedControlProps as HeadlessSegmentedControlProps
from webcompy.ui.headless._segmented_control import SegmentedOption

__all__ = ["SegmentedControl", "SegmentedControlProps", "ThemedSegmentedControlProps"]


class ThemedSegmentedControlProps(TypedDict, total=False):
    """Props accepted by the themed ``SegmentedControl`` component."""

    field: Field[Any]
    value: str | SignalBase[Any]
    on_change: Callable[[Any], None]
    options: Sequence[SegmentedOption]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_option: ClassValue


SegmentedControlProps = ThemedSegmentedControlProps

_FRAMEWORK_CLASS = "webcompy-segmented-control"
_OPTION_CLASS = "webcompy-segmented-control-option"


@define_component(custom_element_name="webcompy-segmented-control")
def SegmentedControl(context: ComponentContext[ThemedSegmentedControlProps]) -> Any:
    """Render a themed radiogroup composing the headless ``SegmentedControl``.

    Radiogroup semantics and keyboard navigation follow the headless
    component contract, with token-based default classes supplied by
    the themed layer.

    Args:
        context: Component context carrying the segmented-control props
            plus the ``cls`` and ``cls_option`` props.

    Returns:
        The rendered themed segmented-control element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        ValueError: When ``options`` is empty.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessSegmentedControlProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_option": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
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
    return HeadlessSegmentedControl(headless_props)  # type: ignore[call-arg]
