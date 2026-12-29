"""Themed SplitPane component rendering a resizable two-pane container."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._split_pane import SplitPane as HeadlessSplitPane
from webcompy.ui.headless._split_pane import SplitPaneProps as HeadlessSplitPaneProps

__all__ = ["SplitPane", "SplitPaneProps", "ThemedSplitPaneProps"]


class ThemedSplitPaneProps(TypedDict, total=False):
    """Props accepted by the themed ``SplitPane`` component."""

    orientation: str
    ratio: float | SignalBase[Any]
    min_ratio: float
    max_ratio: float
    step: float
    on_change: Callable[[float], None]
    cls: ClassValue
    cls_first: ClassValue
    cls_second: ClassValue
    cls_handle: ClassValue


SplitPaneProps = ThemedSplitPaneProps

_FRAMEWORK_CLASS = "webcompy-split-pane"
_FIRST_CLASS = "webcompy-split-pane-first"
_SECOND_CLASS = "webcompy-split-pane-second"
_HANDLE_CLASS = "webcompy-split-pane-handle"


@define_component(custom_element_name="webcompy-split-pane")
def SplitPane(context: ComponentContext[ThemedSplitPaneProps]) -> Any:
    """Render a themed keyboard- and pointer-resizable two-pane container.

    Composes the headless ``SplitPane`` with the default
    ``webcompy-split-pane`` classes whose token-based rules live in the
    shipped primitives stylesheet. Separator semantics, keyboard and
    pointer adjustment, clamping, and validation follow the headless
    component contract; user classes are appended after the themed
    defaults.

    Args:
        context: Component context carrying the split pane props plus
            the ``cls``, ``cls_first``, ``cls_second``, and
            ``cls_handle`` props and the ``first`` and ``second`` slots.

    Returns:
        The rendered themed split pane element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.
        ValueError: When the orientation or numeric props are invalid.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessSplitPaneProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_first": cls_attr(_FIRST_CLASS, props.get("cls_first", None)),
        "cls_second": cls_attr(_SECOND_CLASS, props.get("cls_second", None)),
        "cls_handle": cls_attr(_HANDLE_CLASS, props.get("cls_handle", None)),
    }
    if props.get("orientation") is not None:
        headless_props["orientation"] = props["orientation"]
    if props.get("ratio") is not None:
        headless_props["ratio"] = props["ratio"]
    if props.get("min_ratio") is not None:
        headless_props["min_ratio"] = props["min_ratio"]
    if props.get("max_ratio") is not None:
        headless_props["max_ratio"] = props["max_ratio"]
    if props.get("step") is not None:
        headless_props["step"] = props["step"]
    if props.get("on_change") is not None:
        headless_props["on_change"] = props["on_change"]
    slots: dict[str, Any] = {}
    for name in ("first", "second"):
        content = context.slots(name, fallback=lambda: None)
        if content is not None:
            slots[name] = lambda c=content: c
    return HeadlessSplitPane(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
