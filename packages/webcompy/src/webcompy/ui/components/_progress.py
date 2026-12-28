"""Themed Progress component composing the headless Progress with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._progress import Progress as HeadlessProgress
from webcompy.ui.headless._progress import ProgressProps as HeadlessProgressProps


class ThemedProgressProps(TypedDict, total=False):
    """Props accepted by the themed ``Progress`` component."""

    value: float | SignalBase[float] | SignalBase[int]
    min: float | SignalBase[float] | SignalBase[int]
    max: float | SignalBase[float] | SignalBase[int]
    indeterminate: bool | SignalBase[bool]
    aria_label: str
    cls: ClassValue
    cls_fill: ClassValue


@define_component(custom_element_name="webcompy-progress")
def Progress(context: ComponentContext[ThemedProgressProps]) -> Any:
    """Render a themed progress bar.

    Composes the headless ``Progress`` with the default ``webcompy-progress``
    track and ``webcompy-progress-fill`` classes whose rules live in the
    shipped primitives stylesheet; the indeterminate mode animates an
    internal sweep and honors reduced motion. ARIA semantics and the
    reactive value binding come from the headless component, whose
    ``value``, ``min``, ``max``, and ``indeterminate`` props accept
    signal-like objects as well as plain values.

    Args:
        context: Component context carrying the ``value``, ``min``,
            ``max``, ``indeterminate``, ``aria_label``, and class
            pass-through props.

    Returns:
        The rendered themed progress element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessProgressProps = {
        "value": props.get("value", 0),
        "min": props.get("min", 0),
        "max": props.get("max", 100),
        "indeterminate": props.get("indeterminate", False),
        "aria_label": props.get("aria_label", ""),
        "cls": cls_attr("webcompy-progress", props.get("cls", None)),
        "cls_fill": cls_attr("webcompy-progress-fill", props.get("cls_fill", None)),
    }
    return HeadlessProgress(headless_props)
