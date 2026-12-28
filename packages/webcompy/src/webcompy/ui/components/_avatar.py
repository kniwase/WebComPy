"""Themed Avatar component composing the headless Avatar with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Avatar", "AvatarProps", "ThemedAvatarProps"]


class ThemedAvatarProps(TypedDict, total=False):
    """Props accepted by the themed ``Avatar`` component."""

    src: str
    name: str
    alt: str
    size: Literal["sm", "md", "lg"]
    cls: ClassValue
    cls_img: ClassValue
    cls_fallback: ClassValue


AvatarProps = ThemedAvatarProps


@define_component(custom_element_name="webcompy-avatar")
def Avatar(context: ComponentContext[ThemedAvatarProps]) -> Any:
    """Render a themed avatar image or deterministic initials fallback.

    Composes the headless ``Avatar`` with the default
    ``webcompy-avatar`` class. User classes are appended after the
    themed defaults, with ``cls_img`` targeting the image and
    ``cls_fallback`` targeting the initials fallback.

    Args:
        context: Component context carrying the ``src``, ``name``,
            ``alt``, and ``size`` props plus the ``cls``, ``cls_img``,
            and ``cls_fallback`` class pass-through props.

    Returns:
        The rendered themed avatar element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
