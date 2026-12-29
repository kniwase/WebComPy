"""Themed Tooltip component."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._tooltip import Tooltip as HeadlessTooltip
from webcompy.ui.headless._tooltip import TooltipProps as HeadlessTooltipProps


class TooltipProps(TypedDict, total=False):
    """Props for the themed ``Tooltip`` component."""

    content: str | None
    open: bool | SignalBase[bool]
    on_open_change: Callable[[bool], None]
    placement: str
    align: str
    positioning: str
    transition_name: str | None
    disabled: bool
    cls: ClassValue
    cls_trigger: ClassValue
    cls_content: ClassValue


_MISSING: Any = object()


@define_component(custom_element_name="webcompy-tooltip")
def Tooltip(context: ComponentContext[TooltipProps]) -> Any:
    """Render a themed tooltip.

    Composes the headless tooltip with the ``webcompy-tooltip``
    class hooks and transition. The tooltip opens on hover or
    focus, closes on leave, blur, or Escape, and anchors to its
    trigger by default; pass ``positioning="none"`` to position the
    content entirely through consumer CSS.

    Args:
        context: Component context with tooltip props and slots.

    Returns:
        The themed tooltip element.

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
    headless_props: HeadlessTooltipProps = {
        "transition_name": props.get("transition_name", "webcompy-tooltip"),
        "placement": props.get("placement", "bottom"),
        "align": props.get("align", "start"),
        "positioning": props.get("positioning", "anchor"),
        "disabled": bool(props.get("disabled", False)),
        "cls": cls_attr("webcompy-tooltip", props.get("cls", None)),
        "cls_trigger": cls_attr("webcompy-tooltip-trigger", props.get("cls_trigger", None)),
        "cls_content": cls_attr("webcompy-tooltip-content", props.get("cls_content", None)),
    }
    if "content" in props:
        headless_props["content"] = props.get("content")
    if "open" in props:
        headless_props["open"] = props.get("open", False)  # type: ignore[typeddict-item]
    if (on_open_change := props.get("on_open_change")) is not None:
        headless_props["on_open_change"] = on_open_change
    return HeadlessTooltip(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
