"""Themed Collapse component composing the headless Collapse with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._collapse import Collapse as HeadlessCollapse
from webcompy.ui.headless._collapse import CollapseProps as HeadlessCollapseProps


class ThemedCollapseProps(TypedDict, total=False):
    """Props accepted by the themed ``Collapse`` component."""

    open: bool | SignalBase[bool]
    on_toggle: Callable[[bool], None]
    animated: bool
    cls: ClassValue
    cls_trigger: ClassValue
    cls_content: ClassValue


@define_component(custom_element_name="webcompy-collapse")
def Collapse(context: ComponentContext[ThemedCollapseProps]) -> Any:
    """Render a themed collapsible disclosure.

    Composes the headless ``Collapse`` with the default ``webcompy-collapse``
    transition class set. The expand/collapse animation uses the
    grid-template-rows technique (``0fr`` to ``1fr`` on the content element
    with direct children clamped to ``min-height: 0``), which animates to
    natural content height without any JS measurement; headless users can
    substitute their own technique through ``transition_name``. Pass
    ``animated=False`` for instant expansion. Behavior and accessibility
    are inherited from the headless component; user classes are appended
    after the themed defaults so user rules win at equal specificity.
    The ``open`` prop accepts a signal-like object as well as a plain
    boolean (forwarded to the headless component unchanged).

    Args:
        context: Component context carrying the ``open``, ``on_toggle``,
            ``animated``, and class pass-through props, plus the
            ``trigger`` and ``default`` slots.

    Returns:
        The rendered themed collapse element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    animated = bool(props.get("animated", True))
    headless_props: HeadlessCollapseProps = {
        "transition_name": "webcompy-collapse" if animated else None,
        "cls": cls_attr("webcompy-collapse", props.get("cls", None)),
        "cls_trigger": cls_attr("webcompy-collapse-trigger", props.get("cls_trigger", None)),
        "cls_content": cls_attr("webcompy-collapse-content", props.get("cls_content", None)),
    }
    if (on_toggle := props.get("on_toggle")) is not None:
        headless_props["on_toggle"] = on_toggle
    # Omit the key entirely when not supplied so the headless component
    # can enter its uncontrolled mode (design D10).
    if props.get("open") is not None:
        headless_props["open"] = props["open"]
    trigger_content = context.slots("trigger", fallback=lambda: None)
    default_content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if trigger_content is not None:
        slots["trigger"] = lambda: trigger_content
    if default_content is not None:
        slots["default"] = lambda: default_content
    return HeadlessCollapse(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
