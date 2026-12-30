"""Themed TreeView component rendering hierarchical expandable items."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._tree_view import TreeView as HeadlessTreeView
from webcompy.ui.headless._tree_view import TreeViewProps as HeadlessTreeViewProps

__all__ = ["ThemedTreeViewProps", "TreeNode", "TreeView", "TreeViewProps"]


class TreeNode(TypedDict, total=False):
    """One node entry accepted by the themed ``TreeView`` component."""

    id: str
    label: str
    children: Sequence[TreeNode]
    disabled: bool
    icon: str


class ThemedTreeViewProps(TypedDict, total=False):
    """Props accepted by the themed ``TreeView`` component."""

    items: Sequence[TreeNode] | SignalBase[Any]
    selected: str | SignalBase[Any]
    expanded: Sequence[str] | SignalBase[Any]
    default_expanded: Sequence[str]
    on_select: Callable[[str], None]
    on_expand_change: Callable[[Any], None]
    aria_label: str
    cls: ClassValue
    cls_item: ClassValue
    cls_row: ClassValue
    cls_toggle: ClassValue
    cls_label: ClassValue
    cls_group: ClassValue


TreeViewProps = ThemedTreeViewProps

_ROOT_CLASS = "webcompy-tree-view"
_ITEM_CLASS = "webcompy-tree-view-item"
_ROW_CLASS = "webcompy-tree-view-row"
_TOGGLE_CLASS = "webcompy-tree-view-toggle"
_LABEL_CLASS = "webcompy-tree-view-label"
_GROUP_CLASS = "webcompy-tree-view-group"


@define_component(custom_element_name="webcompy-tree-view")
def TreeView(context: ComponentContext[ThemedTreeViewProps]) -> Any:
    """Render a themed hierarchical tree view composing the headless tree.

    Expansion, selection, roving focus, and keyboard navigation
    follow the headless component contract, with token-based
    default classes supplied by the themed layer. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the tree view props plus
            the ``cls``, ``cls_item``, ``cls_row``, ``cls_toggle``,
            ``cls_label``, and ``cls_group`` props.

    Returns:
        The rendered themed tree view element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessTreeViewProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_item": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
        "cls_row": cls_attr(_ROW_CLASS, props.get("cls_row", None)),
        "cls_toggle": cls_attr(_TOGGLE_CLASS, props.get("cls_toggle", None)),
        "cls_label": cls_attr(_LABEL_CLASS, props.get("cls_label", None)),
        "cls_group": cls_attr(_GROUP_CLASS, props.get("cls_group", None)),
    }
    if props.get("items") is not None:
        headless_props["items"] = props["items"]
    if props.get("selected") is not None:
        headless_props["selected"] = props["selected"]
    if props.get("expanded") is not None:
        headless_props["expanded"] = props["expanded"]
    if props.get("default_expanded") is not None:
        headless_props["default_expanded"] = props["default_expanded"]
    if props.get("on_select") is not None:
        headless_props["on_select"] = props["on_select"]
    if props.get("on_expand_change") is not None:
        headless_props["on_expand_change"] = props["on_expand_change"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    return HeadlessTreeView(headless_props)  # type: ignore[call-arg]
