"""Themed Divider component composing the headless Divider with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._divider import _ORIENTATIONS
from webcompy.ui.headless._divider import Divider as HeadlessDivider
from webcompy.ui.headless._divider import DividerProps as HeadlessDividerProps

__all__ = ["Divider", "DividerProps", "ThemedDividerProps"]


class ThemedDividerProps(TypedDict, total=False):
    """Props accepted by the themed ``Divider`` component."""

    orientation: Literal["horizontal", "vertical"]
    cls: ClassValue


DividerProps = ThemedDividerProps


@define_component(custom_element_name="webcompy-divider")
def Divider(context: ComponentContext[ThemedDividerProps]) -> Any:
    """Render a themed separator dividing content into groups.

    Composes the headless ``Divider`` with the default
    ``webcompy-divider`` class plus a ``webcompy-divider--{orientation}``
    modifier whose border rules live in the layout stylesheet. User
    classes are appended after the themed defaults.

    Args:
        context: Component context carrying the ``orientation`` and
            class pass-through props.

    Returns:
        The rendered themed divider element.

    Raises:
        ValueError: If ``orientation`` is not ``horizontal`` or ``vertical``.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    orientation = props.get("orientation", "horizontal")
    if orientation not in _ORIENTATIONS:
        raise ValueError(f"orientation must be 'horizontal' or 'vertical', got {orientation!r}")
    headless_props: HeadlessDividerProps = {
        "orientation": orientation,
        "cls": cls_attr(f"webcompy-divider webcompy-divider--{orientation}", props.get("cls", None)),
    }
    return HeadlessDivider(headless_props)  # type: ignore[call-arg, arg-type]
