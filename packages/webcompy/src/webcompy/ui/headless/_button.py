"""Headless Button component providing button interaction semantics."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Button", "ButtonProps"]


class ButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``Button`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    cls: ClassValue


@define_component(custom_element_name="headless-button")
def Button(context: ComponentContext[ButtonProps]) -> Any:
    """Render a button with type, variant, size, and state props.

    The ``type`` prop defaults to ``button``. The ``variant`` and
    ``size`` props select the button presentation, while ``disabled``
    and ``loading`` suppress click activation. The ``default`` slot
    supplies the button content.

    Args:
        context: Component context carrying the button props plus
            the ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered headless button element.

    Raises:
        ValueError: If ``variant`` or ``size`` is not a supported value.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
