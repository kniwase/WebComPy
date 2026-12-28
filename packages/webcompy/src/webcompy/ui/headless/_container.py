"""Headless Container component providing a size-constrained content region."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Container", "ContainerProps"]

_SIZES = ("sm", "md", "lg", "xl", "full")

_FRAMEWORK_CLASS = "webcompy-headless-container"


class ContainerProps(TypedDict, total=False):
    """Props accepted by the headless ``Container`` component."""

    size: Literal["sm", "md", "lg", "xl", "full"]
    cls: ClassValue


@define_component(custom_element_name="headless-container")
def Container(context: ComponentContext[ContainerProps]) -> Any:
    """Render a content container constrained to a size preset.

    The ``size`` preset (``sm``, ``md``, ``lg``, ``xl``, or ``full``;
    default ``lg``) is exposed via ``data-size`` and a modifier class
    so styling hooks can target it. The ``default`` slot supplies the
    constrained content.

    Args:
        context: Component context carrying the ``size`` and class
            pass-through props plus the ``default`` slot.

    Returns:
        The rendered headless container element.

    Raises:
        ValueError: If ``size`` is not a supported preset.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    size = props.get("size", "lg")
    if size not in _SIZES:
        raise ValueError(f"size must be one of 'sm', 'md', 'lg', 'xl', 'full', got {size!r}")
    attrs: dict[str, Any] = {
        "data-size": size,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{size}", props.get("cls", None)),
    }
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, list):
            children.extend(content)
        else:
            children.append(content)
    return create_element("div", attrs, *children)
