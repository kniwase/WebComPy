"""Themed Popover component."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._popover import Popover as HeadlessPopover
from webcompy.ui.headless._popover import PopoverProps as HeadlessPopoverProps


class PopoverProps(TypedDict, total=False):
    """Props for the themed ``Popover`` component."""

    open: bool | SignalBase[bool]
    on_close: Callable[[], None]
    on_open_change: Callable[[bool], None]
    aria_label: str
    aria_labelledby: str
    placement: str
    align: str
    positioning: str
    transition_name: str | None
    cls: ClassValue
    cls_trigger: ClassValue
    cls_panel: ClassValue


_MISSING: Any = object()


@define_component(custom_element_name="webcompy-popover")
def Popover(context: ComponentContext[PopoverProps]) -> Any:
    """Render a themed popover.

    Composes the headless popover with the ``webcompy-popover``
    class hooks and transition. The panel toggles on trigger click,
    closes on outside click or Escape, and anchors to its trigger
    by default; pass ``positioning="none"`` to position the panel
    entirely through consumer CSS.

    Args:
        context: Component context with popover props and slots.

    Returns:
        The themed popover element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    trigger_content = context.slots("trigger", fallback=lambda: _MISSING)
    default_content = context.slots("default", fallback=lambda: _MISSING)
    slots: dict[str, Any] = {}
    if trigger_content is not _MISSING:
        slots["trigger"] = lambda: trigger_content
    if default_content is not _MISSING:
        slots["default"] = lambda: default_content
    headless_props: HeadlessPopoverProps = {
        "transition_name": props.get("transition_name", "webcompy-popover"),
        "placement": props.get("placement", "bottom"),
        "align": props.get("align", "start"),
        "positioning": props.get("positioning", "anchor"),
        "cls": cls_attr("webcompy-popover", props.get("cls", None)),
        "cls_trigger": cls_attr("webcompy-popover-trigger", props.get("cls_trigger", None)),
        "cls_panel": cls_attr("webcompy-popover-panel", props.get("cls_panel", None)),
    }
    if "open" in props:
        headless_props["open"] = props.get("open", False)  # type: ignore[typeddict-item]
    if (on_close := props.get("on_close")) is not None:
        headless_props["on_close"] = on_close
    if (on_open_change := props.get("on_open_change")) is not None:
        headless_props["on_open_change"] = on_open_change
    if (aria_label := props.get("aria_label")) is not None:
        headless_props["aria_label"] = aria_label
    if (aria_labelledby := props.get("aria_labelledby")) is not None:
        headless_props["aria_labelledby"] = aria_labelledby
    return HeadlessPopover(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
