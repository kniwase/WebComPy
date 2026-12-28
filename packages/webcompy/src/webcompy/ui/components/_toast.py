"""Themed Toast host."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._toast import ToastHost as HeadlessToastHost
from webcompy.ui.headless._toast import ToastHostProps as HeadlessToastHostProps


class ToastHostProps(TypedDict, total=False):
    """Props for the themed ``ToastHost``."""

    toasts: Any
    on_dismiss: Callable[[str], None]
    on_remove: Callable[[str], None]
    transition_name: str | None
    cls: ClassValue
    cls_item: ClassValue
    cls_dismiss: ClassValue


@define_component(custom_element_name="webcompy-toast-host")
def ToastHost(context: ComponentContext[ToastHostProps]) -> Any:
    """Render a themed toast host.

    Args:
        context: Component context with toast host props.

    Returns:
        The themed toast host element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessToastHostProps = {  # type: ignore[typeddict-item]
        "toasts": props.get("toasts"),
        "transition_name": props.get("transition_name", "webcompy-toast"),
        "cls": cls_attr("webcompy-toast-host", props.get("cls", None)),
        "cls_item": cls_attr("webcompy-toast", props.get("cls_item", None)),
        "cls_dismiss": cls_attr("webcompy-toast-dismiss", props.get("cls_dismiss", None)),
    }
    if (on_dismiss := props.get("on_dismiss")) is not None:
        headless_props["on_dismiss"] = on_dismiss
    if (on_remove := props.get("on_remove")) is not None:
        headless_props["on_remove"] = on_remove
    return HeadlessToastHost(headless_props)  # type: ignore[arg-type]
