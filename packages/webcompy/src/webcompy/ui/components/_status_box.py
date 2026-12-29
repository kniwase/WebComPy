"""Themed StatusBox component rendering a status region with token styling."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._status_box import StatusBox as HeadlessStatusBox
from webcompy.ui.headless._status_box import StatusBoxProps as HeadlessStatusBoxProps

__all__ = ["StatusBox", "StatusBoxProps", "ThemedStatusBoxProps"]


class ThemedStatusBoxProps(TypedDict, total=False):
    """Props accepted by the themed ``StatusBox`` component."""

    label: str | SignalBase[str]
    state: Literal["running", "complete", "error"] | SignalBase[str]
    expanded: bool | SignalBase[bool]
    steps: Sequence[str | Mapping[str, Any]] | SignalBase[Any]
    on_toggle: Callable[[bool], None]
    cls: ClassValue
    cls_header: ClassValue
    cls_indicator: ClassValue
    cls_label: ClassValue
    cls_content: ClassValue
    cls_step: ClassValue


StatusBoxProps = ThemedStatusBoxProps


@define_component(custom_element_name="webcompy-status-box")
def StatusBox(context: ComponentContext[ThemedStatusBoxProps]) -> Any:
    """Render a themed collapsible multi-step status region.

    Composes the headless ``StatusBox`` with the
    ``webcompy-status-box`` class family placed before any user
    ``cls`` or ``cls_*`` values. State handling, automatic
    expansion, and toggle behavior follow the headless component
    contract, and the ``default`` slot is forwarded. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the themed status box
            props plus the ``default`` slot.

    Returns:
        The rendered themed status box element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessStatusBoxProps = {
        "cls": cls_attr("webcompy-status-box", props.get("cls", None)),
        "cls_header": cls_attr("webcompy-status-box-header", props.get("cls_header", None)),
        "cls_indicator": cls_attr("webcompy-status-box-indicator", props.get("cls_indicator", None)),
        "cls_label": cls_attr("webcompy-status-box-label", props.get("cls_label", None)),
        "cls_content": cls_attr("webcompy-status-box-content", props.get("cls_content", None)),
        "cls_step": cls_attr("webcompy-status-box-step", props.get("cls_step", None)),
    }
    if "label" in props:
        headless_props["label"] = props["label"]
    if "state" in props:
        headless_props["state"] = props["state"]
    if "expanded" in props:
        headless_props["expanded"] = props["expanded"]
    if "steps" in props:
        headless_props["steps"] = props["steps"]
    if "on_toggle" in props:
        headless_props["on_toggle"] = props["on_toggle"]
    default_content = context.slots("default", fallback=lambda: None)
    if default_content is not None:
        return HeadlessStatusBox(headless_props, slots={"default": lambda c=default_content: c})
    return HeadlessStatusBox(headless_props)
