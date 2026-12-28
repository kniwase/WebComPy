"""Themed Sidebar component composing the headless Sidebar with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Sidebar", "SidebarProps", "ThemedSidebarProps"]


class ThemedSidebarProps(TypedDict, total=False):
    """Props accepted by the themed ``Sidebar`` component."""

    collapsed: bool | SignalBase[bool]
    on_toggle: Callable[[bool], None]
    drawer_mode: bool
    aria_label: str
    cls: ClassValue
    cls_toggle: ClassValue
    cls_region: ClassValue


SidebarProps = ThemedSidebarProps


@define_component(custom_element_name="webcompy-sidebar")
def Sidebar(context: ComponentContext[ThemedSidebarProps]) -> Any:
    """Render a themed collapsible navigation sidebar with a toggle control.

    Args:
        context: Component context carrying the ``collapsed``,
            ``on_toggle``, ``drawer_mode``, ``aria_label``, and class
            pass-through props plus the ``default`` slot.

    Returns:
        The rendered themed sidebar element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
