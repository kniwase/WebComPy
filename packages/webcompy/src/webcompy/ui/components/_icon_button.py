"""Themed IconButton component composing the headless IconButton with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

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
    User classes are appended after the themed defaults.

    Args:
        context: Component context carrying the button props plus
            the ``aria_label`` and ``cls`` props.

    Returns:
        The rendered themed icon button element.

    Raises:
        ValueError: If ``aria_label`` is blank or ``variant`` or
            ``size`` is not a supported value.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
