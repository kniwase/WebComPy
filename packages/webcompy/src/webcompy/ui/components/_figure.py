"""Themed Figure component rendering images with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._figure import Figure as HeadlessFigure
from webcompy.ui.headless._figure import FigureProps as HeadlessFigureProps

__all__ = ["Figure", "FigureProps", "ThemedFigureProps"]


class ThemedFigureProps(TypedDict, total=False):
    """Props accepted by the themed ``Figure`` component."""

    src: Any
    alt: str | SignalBase[str]
    mime_type: str | None
    dpi: int | None
    close_figure: bool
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

    Composes the headless ``Figure`` with the ``webcompy-figure``
    class family placed before any user ``cls`` or ``cls_*`` values.
    Image rendering, blob URL lifecycle, loading overlay, zoom
    modal, and downloads follow the headless component contract.
    The ``caption`` slot is forwarded to the headless component.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the figure props and the
            optional ``caption`` slot.

    Returns:
        The rendered themed figure element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessFigureProps = {
        "cls": cls_attr("webcompy-figure", props.get("cls", None)),
        "cls_img": cls_attr("webcompy-figure-img", props.get("cls_img", None)),
        "cls_caption": cls_attr("webcompy-figure-caption", props.get("cls_caption", None)),
        "cls_overlay": cls_attr("webcompy-figure-overlay", props.get("cls_overlay", None)),
        "cls_actions": cls_attr("webcompy-figure-actions", props.get("cls_actions", None)),
        "cls_modal": cls_attr("webcompy-modal webcompy-figure-modal", props.get("cls_modal", None)),
        "cls_modal_backdrop": cls_attr("webcompy-modal-backdrop", props.get("cls_modal_backdrop", None)),
        "cls_modal_panel": cls_attr("webcompy-modal-panel", props.get("cls_modal_panel", None)),
    }
    if "src" in props:
        headless_props["src"] = props["src"]
    if "alt" in props:
        headless_props["alt"] = props["alt"]
    if "mime_type" in props:
        headless_props["mime_type"] = props["mime_type"]
    if "dpi" in props:
        headless_props["dpi"] = props["dpi"]
    if "close_figure" in props:
        headless_props["close_figure"] = props["close_figure"]
    if "caption" in props:
        headless_props["caption"] = props["caption"]
    if "loading" in props:
        headless_props["loading"] = props["loading"]
    if "zoomable" in props:
        headless_props["zoomable"] = props["zoomable"]
    if "downloadable" in props:
        headless_props["downloadable"] = props["downloadable"]
    if "filename" in props:
        headless_props["filename"] = props["filename"]
    slots: dict[str, Any] = {"caption": lambda: context.slots("caption", fallback=lambda: None)}
    return HeadlessFigure(headless_props, slots=slots)
