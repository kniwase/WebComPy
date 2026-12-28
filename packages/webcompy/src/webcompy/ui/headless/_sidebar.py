"""Headless Sidebar component providing a collapsible navigation region."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Sidebar", "SidebarProps"]


class SidebarProps(TypedDict, total=False):
    """Props accepted by the headless ``Sidebar`` component."""

    collapsed: bool | SignalBase[bool]
    on_toggle: Callable[[bool], None]
    drawer_mode: bool
    aria_label: str
    cls: ClassValue
    cls_toggle: ClassValue
    cls_region: ClassValue


@define_component(custom_element_name="headless-sidebar")
def Sidebar(context: ComponentContext[SidebarProps]) -> Any:
    """Render a collapsible navigation sidebar with a toggle control.

    Args:
        context: Component context carrying the ``collapsed``,
            ``on_toggle``, ``drawer_mode``, ``aria_label``, and class
            pass-through props plus the ``default`` slot.

    Returns:
        The rendered headless sidebar element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
