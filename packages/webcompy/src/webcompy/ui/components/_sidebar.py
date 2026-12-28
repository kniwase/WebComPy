"""Themed Sidebar component composing the headless Sidebar with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._sidebar import Sidebar as HeadlessSidebar
from webcompy.ui.headless._sidebar import SidebarProps as HeadlessSidebarProps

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

    Composes the headless ``Sidebar`` with the default ``webcompy-sidebar``
    class hooks whose collapsed-width, drawer, toggle, and region rules
    live in the layout stylesheet. The ``collapsed`` prop accepts a
    signal-like object as well as a plain boolean and is forwarded to the
    headless component unchanged; when it is omitted, the key is left out
    entirely so the headless component enters its uncontrolled mode. User
    classes are appended after the themed defaults.

    Args:
        context: Component context carrying the ``collapsed``,
            ``on_toggle``, ``drawer_mode``, ``aria_label``, and class
            pass-through props plus the optional ``toggle`` and
            ``default`` slots.

    Returns:
        The rendered themed sidebar element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessSidebarProps = {
        "drawer_mode": bool(props.get("drawer_mode", False)),
        "aria_label": props.get("aria_label", "") or "",
        "cls": cls_attr("webcompy-sidebar", props.get("cls", None)),
        "cls_toggle": cls_attr("webcompy-sidebar-toggle", props.get("cls_toggle", None)),
        "cls_region": cls_attr("webcompy-sidebar-region", props.get("cls_region", None)),
    }
    if props.get("collapsed") is not None:
        headless_props["collapsed"] = props["collapsed"]
    if (on_toggle := props.get("on_toggle")) is not None:
        headless_props["on_toggle"] = on_toggle
    slots: dict[str, Any] = {}
    toggle_content = context.slots("toggle", fallback=lambda: None)
    if toggle_content is not None:
        slots["toggle"] = lambda c=toggle_content: c
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessSidebar(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
