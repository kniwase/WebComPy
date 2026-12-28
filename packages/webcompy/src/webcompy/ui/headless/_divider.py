"""Headless Divider component providing a separator between content groups."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Divider", "DividerProps"]

_ORIENTATIONS = ("horizontal", "vertical")

_FRAMEWORK_CLASS = "webcompy-headless-divider"


class DividerProps(TypedDict, total=False):
    """Props accepted by the headless ``Divider`` component."""

    orientation: Literal["horizontal", "vertical"]
    cls: ClassValue


@define_component(custom_element_name="headless-divider")
def Divider(context: ComponentContext[DividerProps]) -> Any:
    """Render a separator dividing content into groups.

    The ``orientation`` prop (``horizontal`` or ``vertical``; default
    ``horizontal``) is exposed via ``aria-orientation``,
    ``data-orientation``, and a modifier class on an element carrying
    ``role="separator"``.

    Args:
        context: Component context carrying the ``orientation`` and
            class pass-through props.

    Returns:
        The rendered headless divider element.

    Raises:
        ValueError: If ``orientation`` is not ``horizontal`` or ``vertical``.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    orientation = props.get("orientation", "horizontal")
    if orientation not in _ORIENTATIONS:
        raise ValueError(f"orientation must be 'horizontal' or 'vertical', got {orientation!r}")
    attrs: dict[str, Any] = {
        "role": "separator",
        "aria-orientation": orientation,
        "data-orientation": orientation,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{orientation}", props.get("cls", None)),
    }
    return create_element("div", attrs)
