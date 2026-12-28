"""Themed Avatar component composing the headless Avatar with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._avatar import _SIZES
from webcompy.ui.headless._avatar import Avatar as HeadlessAvatar
from webcompy.ui.headless._avatar import AvatarProps as HeadlessAvatarProps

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

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    size_value = props.get("size", "md")
    if size_value not in _SIZES:
        size_value = "md"
    headless_props: HeadlessAvatarProps = {
        "size": size_value,
        "cls": cls_attr(f"webcompy-avatar webcompy-avatar--{size_value}", props.get("cls", None)),
        "cls_img": cls_attr("webcompy-avatar-img", props.get("cls_img", None)),
        "cls_fallback": cls_attr("webcompy-avatar-fallback", props.get("cls_fallback", None)),
    }
    if props.get("src") is not None:
        headless_props["src"] = props["src"]
    if props.get("name") is not None:
        headless_props["name"] = props["name"]
    if props.get("alt") is not None:
        headless_props["alt"] = props["alt"]
    return HeadlessAvatar(headless_props)
