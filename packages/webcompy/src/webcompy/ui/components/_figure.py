"""Themed Figure component rendering images with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

__all__ = ["Figure", "FigureProps", "ThemedFigureProps"]


class ThemedFigureProps(TypedDict, total=False):
    """Props accepted by the themed ``Figure`` component."""

    src: str | bytes | bytearray | memoryview | SignalBase[Any] | None
    alt: str | SignalBase[str]
    mime_type: str | None
    caption: str | SignalBase[str] | None
    loading: bool | SignalBase[bool]
    zoomable: bool
    downloadable: bool
    filename: str
    cls: ClassValue
    cls_img: ClassValue
    cls_caption: ClassValue
    cls_overlay: ClassValue
    cls_actions: ClassValue
    cls_modal: ClassValue
    cls_modal_backdrop: ClassValue
    cls_modal_panel: ClassValue


FigureProps = ThemedFigureProps


@define_component(custom_element_name="webcompy-figure")
def Figure(context: ComponentContext[ThemedFigureProps]) -> Any:
    """Render a themed image from bytes or a URL inside a figure element.

    Args:
        context: Component context carrying the figure props.

    Returns:
        The rendered themed figure element.

    Raises:
        NotImplementedError: Always, because rendering is not yet implemented.

    """
    raise NotImplementedError("stub")
