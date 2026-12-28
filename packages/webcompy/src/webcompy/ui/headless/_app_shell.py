"""Headless AppShell component providing a responsive application shell layout."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["AppShell", "AppShellProps"]


class AppShellProps(TypedDict, total=False):
    """Props accepted by the headless ``AppShell`` component."""

    cls: ClassValue
    cls_header: ClassValue
    cls_sidebar: ClassValue
    cls_main: ClassValue


@define_component(custom_element_name="headless-app-shell")
def AppShell(context: ComponentContext[AppShellProps]) -> Any:
    """Render an application shell arranging header, sidebar, and main regions.

    Args:
        context: Component context carrying the region class pass-through
            props and the ``header`` / ``sidebar`` / ``main`` slots.

    Returns:
        The rendered headless app shell element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
