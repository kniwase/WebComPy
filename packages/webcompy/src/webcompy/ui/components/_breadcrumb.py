"""Themed Breadcrumb component rendering a semantic navigation trail."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._breadcrumb import Breadcrumb as HeadlessBreadcrumb
from webcompy.ui.headless._breadcrumb import BreadcrumbProps as HeadlessBreadcrumbProps

__all__ = ["Breadcrumb", "BreadcrumbItem", "BreadcrumbProps", "ThemedBreadcrumbProps"]


class BreadcrumbItem(TypedDict, total=False):
    """One item entry accepted by the themed ``Breadcrumb`` component."""

    label: str
    href: str
    on_click: Callable[[], None]


class ThemedBreadcrumbProps(TypedDict, total=False):
    """Props accepted by the themed ``Breadcrumb`` component."""

    items: Sequence[BreadcrumbItem] | SignalBase[Any]
    separator: str
    aria_label: str
    on_navigate: Callable[[str], None]
    cls: ClassValue
    cls_list: ClassValue
    cls_item: ClassValue
    cls_link: ClassValue
    cls_current: ClassValue
    cls_separator: ClassValue


BreadcrumbProps = ThemedBreadcrumbProps

_ROOT_CLASS = "webcompy-breadcrumb"
_LIST_CLASS = "webcompy-breadcrumb-list"
_ITEM_CLASS = "webcompy-breadcrumb-item"
_LINK_CLASS = "webcompy-breadcrumb-link"
_CURRENT_CLASS = "webcompy-breadcrumb-current"
_SEPARATOR_CLASS = "webcompy-breadcrumb-separator"


@define_component(custom_element_name="webcompy-breadcrumb")
def Breadcrumb(context: ComponentContext[ThemedBreadcrumbProps]) -> Any:
    """Render a themed semantic trail composing the headless breadcrumb.

    Safe links, the final ``aria-current`` item, and decorative
    separators follow the headless component contract, with
    token-based default classes supplied by the themed layer.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the breadcrumb props plus
            the ``cls``, ``cls_list``, ``cls_item``, ``cls_link``,
            ``cls_current``, and ``cls_separator`` props.

    Returns:
        The rendered themed breadcrumb element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessBreadcrumbProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_list": cls_attr(_LIST_CLASS, props.get("cls_list", None)),
        "cls_item": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
        "cls_link": cls_attr(_LINK_CLASS, props.get("cls_link", None)),
        "cls_current": cls_attr(_CURRENT_CLASS, props.get("cls_current", None)),
        "cls_separator": cls_attr(_SEPARATOR_CLASS, props.get("cls_separator", None)),
    }
    if props.get("items") is not None:
        headless_props["items"] = props["items"]
    if props.get("separator") is not None:
        headless_props["separator"] = props["separator"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    if props.get("on_navigate") is not None:
        headless_props["on_navigate"] = props["on_navigate"]
    return HeadlessBreadcrumb(headless_props)  # type: ignore[call-arg]
