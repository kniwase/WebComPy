"""Headless AppShell component providing a responsive application shell layout."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["AppShell", "AppShellProps"]


class AppShellProps(TypedDict, total=False):
    """Props accepted by the headless ``AppShell`` component."""

    cls: ClassValue
    cls_header: ClassValue
    cls_sidebar: ClassValue
    cls_main: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-app-shell"
_HEADER_CLASS = "webcompy-headless-app-shell-header"
_SIDEBAR_CLASS = "webcompy-headless-app-shell-sidebar"
_MAIN_CLASS = "webcompy-headless-app-shell-main"


@define_component(custom_element_name="headless-app-shell")
def AppShell(context: ComponentContext[AppShellProps]) -> Any:
    """Render an application shell arranging header, sidebar, and main regions.

    The root element carries a CSS Grid class hook plus ``data-has-header``,
    ``data-has-sidebar``, and ``data-has-main`` attributes so styling can
    reflow the grid when a region is absent. Each supplied slot is wrapped
    in its semantic region element (``header``, ``aside``, or ``main``)
    carrying the matching region class hook; a slot that is not supplied
    emits no element at all, including no empty wrapper.

    Args:
        context: Component context carrying the region class pass-through
            props and the ``header`` / ``sidebar`` / ``main`` slots.

    Returns:
        The rendered headless app shell element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    cls_value = props.get("cls", None)
    cls_header = props.get("cls_header", None)
    cls_sidebar = props.get("cls_sidebar", None)
    cls_main = props.get("cls_main", None)

    def _slot_children(name: str) -> list[Any]:
        content = context.slots(name, fallback=lambda: None)
        if content is None:
            return []
        if isinstance(content, (list, tuple)):
            return [child for child in content if child is not None]
        return [content]

    header_children = _slot_children("header")
    sidebar_children = _slot_children("sidebar")
    main_children = _slot_children("main")

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, cls_value),
        "data-has-header": "true" if header_children else "false",
        "data-has-sidebar": "true" if sidebar_children else "false",
        "data-has-main": "true" if main_children else "false",
    }

    children: list[Any] = []
    if header_children:
        children.append(create_element("header", {"class": cls_attr(_HEADER_CLASS, cls_header)}, *header_children))
    if sidebar_children:
        children.append(create_element("aside", {"class": cls_attr(_SIDEBAR_CLASS, cls_sidebar)}, *sidebar_children))
    if main_children:
        children.append(create_element("main", {"class": cls_attr(_MAIN_CLASS, cls_main)}, *main_children))

    return create_element("div", root_attrs, *children)
