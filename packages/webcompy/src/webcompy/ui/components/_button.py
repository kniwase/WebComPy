"""Themed Button component composing the headless Button with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._button import _SIZES, _TYPES, _VARIANTS
from webcompy.ui.headless._button import Button as HeadlessButton
from webcompy.ui.headless._button import ButtonProps as HeadlessButtonProps

__all__ = ["Button", "ButtonProps", "ThemedButtonProps"]


class ThemedButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``Button`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    cls: ClassValue


ButtonProps = ThemedButtonProps


@define_component(custom_element_name="webcompy-button")
def Button(context: ComponentContext[ThemedButtonProps]) -> Any:
    """Render a themed button with type, variant, size, and state props.

    Composes the headless ``Button`` with the default
    ``webcompy-button`` class plus variant and size modifiers. User
    classes are appended after the themed defaults. The ``type``
    prop defaults to ``button``; ``disabled`` and ``loading`` accept
    a plain boolean or a signal-like object and are forwarded to the
    headless component unchanged. The ``default`` slot supplies the
    button content.

    Args:
        context: Component context carrying the button props plus
            the ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered themed button element.

    Raises:
        ValueError: If ``type``, ``variant``, or ``size`` is not a
            supported value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    button_type = props.get("type", "button")
    if button_type not in _TYPES:
        raise ValueError(f"type must be one of 'button', 'submit', 'reset', got {button_type!r}")
    variant = props.get("variant", "primary")
    if variant not in _VARIANTS:
        raise ValueError(f"variant must be one of 'primary', 'secondary', 'ghost', 'danger', got {variant!r}")
    size = props.get("size", "md")
    if size not in _SIZES:
        raise ValueError(f"size must be one of 'sm', 'md', 'lg', got {size!r}")
    headless_props: HeadlessButtonProps = {
        "type": button_type,
        "variant": variant,
        "size": size,
        "cls": cls_attr(
            f"webcompy-button webcompy-button--{variant} webcompy-button--{size}",
            props.get("cls", None),
        ),
    }
    if (disabled_value := props.get("disabled")) is not None:
        headless_props["disabled"] = disabled_value
    if (loading_value := props.get("loading")) is not None:
        headless_props["loading"] = loading_value
    if (on_click := props.get("on_click")) is not None:
        headless_props["on_click"] = on_click
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessButton(headless_props, slots=slots)
