"""Themed Accordion component composing themed Collapse items."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._accordion import Accordion as HeadlessAccordion
from webcompy.ui.headless._accordion import AccordionItem
from webcompy.ui.headless._accordion import AccordionProps as HeadlessAccordionProps


class ThemedAccordionProps(TypedDict, total=False):
    """Props accepted by the themed ``Accordion`` component."""

    items: list[AccordionItem]
    single_open: bool
    on_toggle: Callable[[str, bool], None]
    cls: ClassValue


@define_component(custom_element_name="webcompy-accordion")
def Accordion(context: ComponentContext[ThemedAccordionProps]) -> Any:
    """Render a themed accordion.

    Composes the headless ``Accordion`` and forwards the themed Collapse
    class hooks and default transition class set to every item, so items
    share the collapse visuals (bordered sections, animated natural-height
    expansion). Behavior, the open policy, and accessibility come from
    the headless component; user classes are appended after the themed
    defaults.

    Args:
        context: Component context carrying the ``items``, ``single_open``,
            ``on_toggle``, and ``cls`` props.

    Returns:
        The rendered themed accordion element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessAccordionProps = {
        "items": props.get("items", []),  # type: ignore[typeddict-item]
        "single_open": bool(props.get("single_open", False)),
        "transition_name": "webcompy-collapse",
        "cls": cls_attr("webcompy-accordion", props.get("cls", None)),
        "cls_trigger": "webcompy-collapse-trigger",
        "cls_content": "webcompy-collapse-content",
    }
    if (on_toggle := props.get("on_toggle")) is not None:
        headless_props["on_toggle"] = on_toggle
    return HeadlessAccordion(headless_props)
