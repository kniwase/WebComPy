"""Themed Dropdown component."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dropdown import Dropdown as HeadlessDropdown
from webcompy.ui.headless._dropdown import DropdownProps as HeadlessDropdownProps


class DropdownProps(TypedDict, total=False):
    """Props for the themed ``Dropdown``."""

    open: bool | SignalBase[bool]
    on_close: Callable[[], None]
    transition_name: str | None
    cls: ClassValue
    cls_trigger: ClassValue
    cls_menu: ClassValue
    render_closed: bool
    align: str
    positioning: str


@define_component(custom_element_name="webcompy-dropdown")
def Dropdown(context: ComponentContext[DropdownProps]) -> Any:
    """Render a themed dropdown.

    The menu is anchored to the trigger by default: the framework
    measures the trigger position while open and keeps the menu pinned
    below it across scroll and resize. Pass ``positioning="none"`` to
    control the menu position entirely through consumer CSS, and
    ``align="end"`` to right-align the menu to the trigger's end edge.

    Args:
        context: Component context with dropdown props and slots.

    Returns:
        The themed dropdown element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    # Collect slots
    trigger_content = context.slots("trigger", fallback=lambda: None)
    default_content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if trigger_content is not None:
        slots["trigger"] = lambda: trigger_content
    if default_content is not None:
        slots["default"] = lambda: default_content
    headless_props: HeadlessDropdownProps = {
        "open": props.get("open", False),
        "transition_name": props.get("transition_name", "webcompy-dropdown"),
        "cls": cls_attr("webcompy-dropdown", props.get("cls", None)),
        "cls_trigger": cls_attr("webcompy-dropdown-trigger", props.get("cls_trigger", None)),
        "cls_menu": cls_attr("webcompy-dropdown-menu", props.get("cls_menu", None)),
        "render_closed": bool(props.get("render_closed", False)),
        "align": props.get("align", "start"),
        "positioning": props.get("positioning", "anchor"),
    }
    if (on_close := props.get("on_close")) is not None:
        headless_props["on_close"] = on_close
    return HeadlessDropdown(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
