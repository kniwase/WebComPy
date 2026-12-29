"""Headless JsonViewer component rendering a collapsible JSON tree."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue

__all__ = ["JsonViewer", "JsonViewerProps"]


class JsonViewerProps(TypedDict, total=False):
    """Props accepted by the headless ``JsonViewer`` component."""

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


@define_component(custom_element_name="headless-json-viewer")
def JsonViewer(context: ComponentContext[JsonViewerProps]) -> Any:
    """Render a collapsible JSON tree from the ``data`` prop.

    Args:
        context: Component context carrying the JSON viewer props.

    Returns:
        The rendered headless JSON viewer element.

    Raises:
        NotImplementedError: Always, because this is a stub.

    """
    del context
    raise NotImplementedError("stub")
