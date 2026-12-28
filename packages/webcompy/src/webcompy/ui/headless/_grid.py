"""Headless Grid component providing column-based child layout."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Grid", "GridProps"]

_FRAMEWORK_CLASS = "webcompy-headless-grid"


class GridProps(TypedDict, total=False):
    """Props accepted by the headless ``Grid`` component."""

    columns: int
    gap: str
    cls: ClassValue


@define_component(custom_element_name="headless-grid")
def Grid(context: ComponentContext[GridProps]) -> Any:
    """Render a grid arranging its children into a column layout.

    The ``columns`` prop (a positive integer; default ``1``) is
    exposed via ``data-columns`` and the ``--wc-grid-columns`` custom
    property. The optional ``gap`` string is exposed via ``data-gap``
    and the ``--wc-grid-gap`` custom property. The ``default`` slot
    supplies the gridded children.

    Args:
        context: Component context carrying the ``columns``, ``gap``,
            and class pass-through props plus the ``default`` slot.

    Returns:
        The rendered headless grid element.

    Raises:
        ValueError: If ``columns`` is not a positive integer.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    columns = props.get("columns", 1)
    if isinstance(columns, bool) or not isinstance(columns, int) or columns <= 0:
        raise ValueError(f"columns must be a positive integer, got {columns!r}")
    gap = props.get("gap")
    attrs: dict[str, Any] = {
        "data-columns": str(columns),
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    if gap:
        attrs["data-gap"] = gap
    style_parts: list[str] = [f"--wc-grid-columns: {columns}"]
    if gap:
        style_parts.append(f"--wc-grid-gap: {gap}")
    attrs["style"] = "; ".join(style_parts)
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, list):
            children.extend(content)
        else:
            children.append(content)
    return create_element("div", attrs, *children)
