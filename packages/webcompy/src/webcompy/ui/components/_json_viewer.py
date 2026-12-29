"""Themed JsonViewer component rendering a JSON tree with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._json_viewer import JsonViewer as HeadlessJsonViewer
from webcompy.ui.headless._json_viewer import JsonViewerProps as HeadlessJsonViewerProps

__all__ = ["JsonViewer", "JsonViewerProps", "ThemedJsonViewerProps"]


class ThemedJsonViewerProps(TypedDict, total=False):
    """Props accepted by the themed ``JsonViewer`` component."""

    data: Any
    expand_depth: int
    copyable: bool
    root_name: str | None
    cls: ClassValue
    cls_node: ClassValue
    cls_key: ClassValue
    cls_value: ClassValue
    cls_toggle: ClassValue
    cls_copy: ClassValue


JsonViewerProps = ThemedJsonViewerProps


@define_component(custom_element_name="webcompy-json-viewer")
def JsonViewer(context: ComponentContext[ThemedJsonViewerProps]) -> Any:
    """Render a themed collapsible JSON tree from the ``data`` prop.

    Composes the headless ``JsonViewer`` with the
    ``webcompy-json-viewer`` class family placed before any user
    ``cls`` or ``cls_*`` values. Tree rendering, depth control,
    fallback handling, and copy behavior follow the headless
    component contract. Legacy ``class_name``/``class_*`` props
    raise ``TypeError``.

    Args:
        context: Component context carrying the themed JSON viewer props.

    Returns:
        The rendered themed JSON viewer element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessJsonViewerProps = {
        "cls": cls_attr("webcompy-json-viewer", props.get("cls", None)),
        "cls_node": cls_attr("webcompy-json-viewer-node", props.get("cls_node", None)),
        "cls_key": cls_attr("webcompy-json-viewer-key", props.get("cls_key", None)),
        "cls_value": cls_attr("webcompy-json-viewer-value", props.get("cls_value", None)),
        "cls_toggle": cls_attr("webcompy-json-viewer-toggle", props.get("cls_toggle", None)),
        "cls_copy": cls_attr("webcompy-json-viewer-copy", props.get("cls_copy", None)),
    }
    if "data" in props:
        headless_props["data"] = props["data"]
    if "expand_depth" in props:
        headless_props["expand_depth"] = props["expand_depth"]
    if "copyable" in props:
        headless_props["copyable"] = props["copyable"]
    if "root_name" in props:
        headless_props["root_name"] = props["root_name"]
    return HeadlessJsonViewer(headless_props)
