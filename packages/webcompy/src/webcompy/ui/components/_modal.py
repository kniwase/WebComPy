"""Themed Modal component composing the headless Modal."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._modal import Modal as HeadlessModal
from webcompy.ui.headless._modal import ModalProps as HeadlessModalProps


class ModalProps(TypedDict, total=False):
    """Props for the themed ``Modal`` component."""

    open: bool | SignalBase[bool]
    on_close: Callable[[], None]
    aria_label: str
    aria_labelledby: str
    close_on_backdrop: bool
    close_on_escape: bool
    transition_name: str | None
    cls: ClassValue
    cls_backdrop: ClassValue
    cls_panel: ClassValue


@define_component(custom_element_name="webcompy-modal")
def Modal(context: ComponentContext[ModalProps]) -> Any:
    """Render a themed modal dialog.

    Args:
        context: Component context with modal props.

    Returns:
        The themed modal element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessModalProps = {
        "open": props.get("open", False),
        "aria_label": props.get("aria_label", ""),
        "aria_labelledby": props.get("aria_labelledby", ""),
        "close_on_backdrop": props.get("close_on_backdrop", True),
        "close_on_escape": props.get("close_on_escape", True),
        "transition_name": props.get("transition_name", "webcompy-modal"),
        "cls": cls_attr("webcompy-modal", props.get("cls", None)),
        "cls_backdrop": cls_attr("webcompy-modal-backdrop", props.get("cls_backdrop", None)),
        "cls_panel": cls_attr("webcompy-modal-panel", props.get("cls_panel", None)),
    }
    if (on_close := props.get("on_close")) is not None:
        headless_props["on_close"] = on_close
    slots: dict[str, Any] = {"default": lambda: context.slots("default", fallback=lambda: None)}
    return HeadlessModal(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
