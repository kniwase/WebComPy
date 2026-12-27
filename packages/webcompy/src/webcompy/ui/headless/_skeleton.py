"""Headless Skeleton component rendering decorative loading placeholders."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

SkeletonShape = Literal["rectangle", "line", "circle"]

_SHAPES = ("rectangle", "line", "circle")


class SkeletonProps(TypedDict, total=False):
    """Props accepted by the headless ``Skeleton`` component."""

    shape: str
    width: str
    height: str
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-skeleton"


@define_component(custom_element_name="headless-skeleton")
def Skeleton(context: ComponentContext[SkeletonProps]) -> Any:
    """Render a decorative loading placeholder.

    The placeholder is marked ``aria-hidden="true"``: skeletons are
    visual decoration and must not reach assistive technology. The
    surrounding container must carry the accessible loading indication
    (e.g. a ``Spinner`` with ``role="status"`` or visible loading text).
    ``shape`` selects the geometry hook (``data-shape``: rectangle, line,
    or circle; unknown values fall back to rectangle); optional ``width``
    and ``height`` strings are applied as inline styles. The shimmer
    animation belongs to the themed layer.

    Args:
        context: Component context carrying the ``shape``, ``width``,
            ``height``, and ``cls`` props.

    Returns:
        The rendered headless skeleton element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    shape = props.get("shape", "rectangle")
    if shape not in _SHAPES:
        shape = "rectangle"
    attrs: dict[str, Any] = {
        "aria-hidden": "true",
        "data-shape": shape,
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    width = props.get("width", "")
    height = props.get("height", "")
    style = "; ".join(
        part for part in ((f"width: {width}" if width else ""), (f"height: {height}" if height else "")) if part
    )
    if style:
        attrs["style"] = style
    return create_element("div", attrs)
