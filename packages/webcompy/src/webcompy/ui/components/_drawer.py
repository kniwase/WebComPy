"""Themed Drawer component."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._drawer import Drawer as HeadlessDrawer
from webcompy.ui.headless._drawer import DrawerProps as HeadlessDrawerProps


class DrawerProps(TypedDict, total=False):
    """Props for the themed ``Drawer``."""

    open: bool | SignalBase[bool]
    on_close: Callable[[], None]
    edge: Literal["left", "right", "top", "bottom"]
    aria_label: str
    aria_labelledby: str
    close_on_backdrop: bool
    close_on_escape: bool
    transition_name: str | None
    cls: ClassValue
    cls_backdrop: ClassValue
    cls_panel: ClassValue


@define_component(custom_element_name="webcompy-drawer")
def Drawer(context: ComponentContext[DrawerProps]) -> Any:
    """Render a themed drawer.

    Args:
        context: Component context with drawer props.

    Returns:
        The themed drawer element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessDrawerProps = {
        "open": props.get("open", False),
        "edge": props.get("edge", "right"),
        "aria_label": props.get("aria_label", ""),
        "aria_labelledby": props.get("aria_labelledby", ""),
        "close_on_backdrop": props.get("close_on_backdrop", True),
        "close_on_escape": props.get("close_on_escape", True),
        "transition_name": props.get("transition_name", "webcompy-drawer"),
        "cls": cls_attr("webcompy-drawer", props.get("cls", None)),
        "cls_backdrop": cls_attr("webcompy-drawer-backdrop", props.get("cls_backdrop", None)),
        "cls_panel": cls_attr("webcompy-drawer-panel", props.get("cls_panel", None)),
    }
    if (on_close := props.get("on_close")) is not None:
        headless_props["on_close"] = on_close
    slots: dict[str, Any] = {"default": lambda: context.slots("default", fallback=lambda: None)}
    return HeadlessDrawer(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
