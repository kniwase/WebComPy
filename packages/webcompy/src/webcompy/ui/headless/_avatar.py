"""Headless Avatar component rendering an image or initials fallback."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Avatar", "AvatarProps"]


class AvatarProps(TypedDict, total=False):
    """Props accepted by the headless ``Avatar`` component."""

    src: str
    name: str
    alt: str
    size: Literal["sm", "md", "lg"]
    cls: ClassValue
    cls_img: ClassValue
    cls_fallback: ClassValue


@define_component(custom_element_name="headless-avatar")
def Avatar(context: ComponentContext[AvatarProps]) -> Any:
    """Render an avatar image or a deterministic initials fallback.

    When ``src`` is provided the avatar renders an image; otherwise
    it falls back to initials derived from ``name``. The ``size``
    prop (``sm``, ``md``, or ``lg``) selects the avatar size.

    Args:
        context: Component context carrying the ``src``, ``name``,
            ``alt``, and ``size`` props plus the ``cls``, ``cls_img``,
            and ``cls_fallback`` class pass-through props.

    Returns:
        The rendered headless avatar element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
