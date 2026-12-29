"""Themed KeyValue component rendering structured pairs as a definition list."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._key_value import KeyValue as HeadlessKeyValue
from webcompy.ui.headless._key_value import KeyValueProps as HeadlessKeyValueProps

__all__ = ["KeyValue", "KeyValueProps", "ThemedKeyValueProps"]


class ThemedKeyValueProps(TypedDict, total=False):
    """Props accepted by the themed ``KeyValue`` component."""

    items: Mapping[str, Any] | Sequence[tuple[str, Any]] | SignalBase[Any]
    copyable: bool | SignalBase[bool]
    layout: str | SignalBase[str]
    cls: ClassValue
    cls_item: ClassValue
    cls_key: ClassValue
    cls_value: ClassValue
    cls_copy: ClassValue


KeyValueProps = ThemedKeyValueProps

_FRAMEWORK_CLASS = "webcompy-key-value"
_ITEM_CLASS = "webcompy-key-value-item"
_KEY_CLASS = "webcompy-key-value-key"
_VALUE_CLASS = "webcompy-key-value-value"
_COPY_CLASS = "webcompy-key-value-copy"


@define_component(custom_element_name="webcompy-key-value")
def KeyValue(context: ComponentContext[ThemedKeyValueProps]) -> Any:
    """Render themed key-value pairs inside a definition list.

    Composes the headless ``KeyValue`` with the default
    ``webcompy-key-value`` classes whose token-based rules live in the
    shipped primitives stylesheet. Definition-list rendering and the
    clipboard copy actions follow the headless component contract;
    user classes are appended after the themed defaults.

    Args:
        context: Component context carrying the key-value props plus
            the ``cls``, ``cls_item``, ``cls_key``, ``cls_value``, and
            ``cls_copy`` props.

    Returns:
        The rendered themed key-value element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessKeyValueProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_item": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
        "cls_key": cls_attr(_KEY_CLASS, props.get("cls_key", None)),
        "cls_value": cls_attr(_VALUE_CLASS, props.get("cls_value", None)),
        "cls_copy": cls_attr(_COPY_CLASS, props.get("cls_copy", None)),
    }
    if props.get("items") is not None:
        headless_props["items"] = props["items"]
    if props.get("copyable") is not None:
        headless_props["copyable"] = props["copyable"]
    if props.get("layout") is not None:
        headless_props["layout"] = props["layout"]
    return HeadlessKeyValue(headless_props)  # type: ignore[call-arg]
