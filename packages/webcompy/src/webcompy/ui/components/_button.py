"""Themed Button component composing the headless Button with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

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
    classes are appended after the themed defaults. The ``default``
    slot supplies the button content.

    Args:
        context: Component context carrying the button props plus
            the ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered themed button element.

    Raises:
        ValueError: If ``variant`` or ``size`` is not a supported value.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
