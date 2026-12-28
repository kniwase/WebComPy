"""Themed AppShell component composing the headless AppShell with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._app_shell import AppShell as HeadlessAppShell
from webcompy.ui.headless._app_shell import AppShellProps as HeadlessAppShellProps

__all__ = ["AppShell", "AppShellProps", "ThemedAppShellProps"]


class ThemedAppShellProps(TypedDict, total=False):
    """Props accepted by the themed ``AppShell`` component."""

    cls: ClassValue
    cls_header: ClassValue
    cls_sidebar: ClassValue
    cls_main: ClassValue


AppShellProps = ThemedAppShellProps


@define_component(custom_element_name="webcompy-app-shell")
def AppShell(context: ComponentContext[ThemedAppShellProps]) -> Any:
    """Render a themed application shell arranging header, sidebar, and main regions.

    Composes the headless ``AppShell`` with the default ``webcompy-app-shell``
    class hooks whose grid rules live in the layout stylesheet; absent slots
    are omitted entirely by the headless component. User classes are appended
    after the themed defaults.

    Args:
        context: Component context carrying the region class pass-through
            props and the ``header`` / ``sidebar`` / ``main`` slots.

    Returns:
        The rendered themed app shell element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessAppShellProps = {
        "cls": cls_attr("webcompy-app-shell", props.get("cls", None)),
        "cls_header": cls_attr("webcompy-app-shell-header", props.get("cls_header", None)),
        "cls_sidebar": cls_attr("webcompy-app-shell-sidebar", props.get("cls_sidebar", None)),
        "cls_main": cls_attr("webcompy-app-shell-main", props.get("cls_main", None)),
    }
    slots: dict[str, Any] = {}
    for slot_name in ("header", "sidebar", "main"):
        content = context.slots(slot_name, fallback=lambda: None)
        if content is not None:
            slots[slot_name] = lambda c=content: c
    return HeadlessAppShell(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
