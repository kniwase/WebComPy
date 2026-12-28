"""Headless IconButton component providing icon-only button semantics."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["IconButton", "IconButtonProps"]


class IconButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``IconButton`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    aria_label: str
    cls: ClassValue


@define_component(custom_element_name="headless-icon-button")
def IconButton(context: ComponentContext[IconButtonProps]) -> Any:
    """Render an icon-only button labelled via ``aria_label``.

    The ``type`` prop defaults to ``button``. The ``variant`` and
    ``size`` props select the button presentation, while ``disabled``
    and ``loading`` suppress click activation. The ``aria_label``
    prop supplies the accessible name for the icon-only control.

    Args:
        context: Component context carrying the button props plus
            the ``aria_label`` and ``cls`` props.

    Returns:
        The rendered headless icon button element.

    Raises:
        ValueError: If ``aria_label`` is blank or ``variant`` or
            ``size`` is not a supported value.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
