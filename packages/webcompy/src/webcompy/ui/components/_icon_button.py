"""Themed IconButton component composing the headless IconButton with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._icon_button import _SIZES, _TYPES, _VARIANTS
from webcompy.ui.headless._icon_button import IconButton as HeadlessIconButton
from webcompy.ui.headless._icon_button import IconButtonProps as HeadlessIconButtonProps

__all__ = ["IconButton", "IconButtonProps", "ThemedIconButtonProps"]


class ThemedIconButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``IconButton`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    aria_label: str
    cls: ClassValue


IconButtonProps = ThemedIconButtonProps


@define_component(custom_element_name="webcompy-icon-button")
def IconButton(context: ComponentContext[ThemedIconButtonProps]) -> Any:
    """Render a themed icon-only button labelled via ``aria_label``.

    Composes the headless ``IconButton`` with the default
    ``webcompy-icon-button`` class plus variant and size modifiers.
    User classes are appended after the themed defaults. The
    ``type`` prop defaults to ``button``; ``disabled`` and
    ``loading`` accept a plain boolean or a signal-like object and
    are forwarded to the headless component unchanged. The
    ``aria_label`` prop must be a non-blank string. The ``icon``
    slot supplies the icon content and the ``default`` slot supplies
    any additional content.

    Args:
        context: Component context carrying the button props plus
            the ``aria_label`` and ``cls`` props and the ``icon``
            and ``default`` slots.

    Returns:
        The rendered themed icon button element.

    Raises:
        ValueError: If ``aria_label`` is missing or blank, or if
            ``type``, ``variant``, or ``size`` is not a supported
            value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    aria_label = props.get("aria_label")
    if not isinstance(aria_label, str) or not aria_label.strip():
        raise ValueError(f"aria_label must be a non-blank string, got {aria_label!r}")
    button_type = props.get("type", "button")
    if button_type not in _TYPES:
        raise ValueError(f"type must be one of 'button', 'submit', 'reset', got {button_type!r}")
    variant = props.get("variant", "primary")
    if variant not in _VARIANTS:
        raise ValueError(f"variant must be one of 'primary', 'secondary', 'ghost', 'danger', got {variant!r}")
    size = props.get("size", "md")
    if size not in _SIZES:
        raise ValueError(f"size must be one of 'sm', 'md', 'lg', got {size!r}")
    headless_props: HeadlessIconButtonProps = {
        "type": button_type,
        "variant": variant,
        "size": size,
        "aria_label": aria_label,
        "cls": cls_attr(
            f"webcompy-icon-button webcompy-icon-button--{variant} webcompy-icon-button--{size}",
            props.get("cls", None),
        ),
    }
    if (disabled_value := props.get("disabled")) is not None:
        headless_props["disabled"] = disabled_value
    if (loading_value := props.get("loading")) is not None:
        headless_props["loading"] = loading_value
    if (on_click := props.get("on_click")) is not None:
        headless_props["on_click"] = on_click
    slots: dict[str, Any] = {}
    icon_content = context.slots("icon", fallback=lambda: None)
    if icon_content is not None:
        slots["icon"] = lambda c=icon_content: c
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessIconButton(headless_props, slots=slots)
