"""Themed Pagination component rendering bounded page controls."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._pagination import Pagination as HeadlessPagination
from webcompy.ui.headless._pagination import PaginationProps as HeadlessPaginationProps

__all__ = ["Pagination", "PaginationProps", "ThemedPaginationProps"]


class ThemedPaginationProps(TypedDict, total=False):
    """Props accepted by the themed ``Pagination`` component."""

    page: int | SignalBase[Any]
    total_pages: int | SignalBase[Any]
    on_page_change: Callable[[int], None]
    sibling_count: int | SignalBase[Any]
    cls: ClassValue
    cls_list: ClassValue
    cls_item: ClassValue
    cls_button: ClassValue
    cls_prev: ClassValue
    cls_next: ClassValue
    cls_ellipsis: ClassValue


PaginationProps = ThemedPaginationProps

_FRAMEWORK_CLASS = "webcompy-pagination"
_LIST_CLASS = "webcompy-pagination-list"
_ITEM_CLASS = "webcompy-pagination-item"
_BUTTON_CLASS = "webcompy-pagination-button"
_PREV_CLASS = "webcompy-pagination-prev"
_NEXT_CLASS = "webcompy-pagination-next"
_ELLIPSIS_CLASS = "webcompy-pagination-ellipsis"


@define_component(custom_element_name="webcompy-pagination")
def Pagination(context: ComponentContext[ThemedPaginationProps]) -> Any:
    """Render themed pagination controls with bounded page navigation.

    Composes the headless ``Pagination`` with the default
    ``webcompy-pagination`` classes whose token-based rules live in the
    shipped primitives stylesheet. Page clamping, boundary disabling,
    ellipsis collapsing, and ``on_page_change`` notification follow the
    headless component contract; user classes are appended after the
    themed defaults.

    Args:
        context: Component context carrying the pagination props plus the
            ``cls``, ``cls_list``, ``cls_item``, ``cls_button``, ``cls_prev``,
            ``cls_next``, and ``cls_ellipsis`` props.

    Returns:
        The rendered themed pagination element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessPaginationProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_list": cls_attr(_LIST_CLASS, props.get("cls_list", None)),
        "cls_item": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
        "cls_button": cls_attr(_BUTTON_CLASS, props.get("cls_button", None)),
        "cls_prev": cls_attr(_PREV_CLASS, props.get("cls_prev", None)),
        "cls_next": cls_attr(_NEXT_CLASS, props.get("cls_next", None)),
        "cls_ellipsis": cls_attr(_ELLIPSIS_CLASS, props.get("cls_ellipsis", None)),
    }
    if props.get("page") is not None:
        headless_props["page"] = props["page"]
    if props.get("total_pages") is not None:
        headless_props["total_pages"] = props["total_pages"]
    if props.get("on_page_change") is not None:
        headless_props["on_page_change"] = props["on_page_change"]
    if props.get("sibling_count") is not None:
        headless_props["sibling_count"] = props["sibling_count"]
    return HeadlessPagination(headless_props)  # type: ignore[call-arg]
