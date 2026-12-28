"""Themed Grid component composing the headless Grid with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._grid import Grid as HeadlessGrid
from webcompy.ui.headless._grid import GridProps as HeadlessGridProps

__all__ = ["Grid", "GridProps", "ThemedGridProps"]


class ThemedGridProps(TypedDict, total=False):
    """Props accepted by the themed ``Grid`` component."""

    columns: int
    gap: str
    cls: ClassValue


GridProps = ThemedGridProps


@define_component(custom_element_name="webcompy-grid")
def Grid(context: ComponentContext[ThemedGridProps]) -> Any:
    """Render a themed grid arranging its children into a column layout.

    Composes the headless ``Grid`` with the default ``webcompy-grid``
    class whose column/gap rules live in the layout stylesheet.
    ``columns`` and ``gap`` are forwarded so the headless layer
    exposes them via ``data-*`` attributes and inline custom
    properties. User classes are appended after the themed defaults.

    Args:
        context: Component context carrying the ``columns``, ``gap``,
            and class pass-through props plus the ``default`` slot.

    Returns:
        The rendered themed grid element.

    Raises:
        ValueError: If ``columns`` is not a positive integer.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    columns = props.get("columns", 1)
    if isinstance(columns, bool) or not isinstance(columns, int) or columns <= 0:
        raise ValueError(f"columns must be a positive integer, got {columns!r}")
    headless_props: HeadlessGridProps = {
        "columns": columns,
        "cls": cls_attr("webcompy-grid", props.get("cls", None)),
    }
    if props.get("gap"):
        headless_props["gap"] = props["gap"]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessGrid(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
