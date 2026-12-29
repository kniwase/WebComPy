"""Themed Stat component rendering a KPI label, value, delta, and sparkline."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._stat import Stat as HeadlessStat
from webcompy.ui.headless._stat import StatProps as HeadlessStatProps

__all__ = ["Stat", "StatProps", "ThemedStatProps"]


class ThemedStatProps(TypedDict, total=False):
    """Props accepted by the themed ``Stat`` component."""

    label: str | SignalBase[Any]
    value: str | int | float | SignalBase[Any]
    delta: int | float | SignalBase[Any]
    delta_label: str | SignalBase[Any]
    inverse: bool | SignalBase[bool]
    sparkline: Sequence[int | float]
    cls: ClassValue
    cls_label: ClassValue
    cls_value: ClassValue
    cls_delta: ClassValue
    cls_sparkline: ClassValue


StatProps = ThemedStatProps

_FRAMEWORK_CLASS = "webcompy-stat"
_LABEL_CLASS = "webcompy-stat-label"
_VALUE_CLASS = "webcompy-stat-value"
_DELTA_CLASS = "webcompy-stat-delta"
_SPARKLINE_CLASS = "webcompy-stat-sparkline"


@define_component(custom_element_name="webcompy-stat")
def Stat(context: ComponentContext[ThemedStatProps]) -> Any:
    """Render a themed KPI metric with an optional delta badge and sparkline.

    Composes the headless ``Stat`` with the default ``webcompy-stat``
    classes whose token-based rules live in the shipped primitives
    stylesheet. Delta polarity (including neutral zero and ``inverse``
    semantics) and the guarded pure-SVG sparkline follow the headless
    component contract; user classes are appended after the themed
    defaults.

    Args:
        context: Component context carrying the stat props plus the
            ``cls``, ``cls_label``, ``cls_value``, ``cls_delta``, and
            ``cls_sparkline`` props.

    Returns:
        The rendered themed stat element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessStatProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_label": cls_attr(_LABEL_CLASS, props.get("cls_label", None)),
        "cls_value": cls_attr(_VALUE_CLASS, props.get("cls_value", None)),
        "cls_delta": cls_attr(_DELTA_CLASS, props.get("cls_delta", None)),
        "cls_sparkline": cls_attr(_SPARKLINE_CLASS, props.get("cls_sparkline", None)),
    }
    if props.get("label") is not None:
        headless_props["label"] = props["label"]
    if props.get("value") is not None:
        headless_props["value"] = props["value"]
    if props.get("delta") is not None:
        headless_props["delta"] = props["delta"]
    if props.get("delta_label") is not None:
        headless_props["delta_label"] = props["delta_label"]
    if props.get("inverse") is not None:
        headless_props["inverse"] = props["inverse"]
    if props.get("sparkline") is not None:
        headless_props["sparkline"] = props["sparkline"]
    return HeadlessStat(headless_props)  # type: ignore[call-arg]
