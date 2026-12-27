"""Themed Card component composing the headless Card with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._card import Card as HeadlessCard
from webcompy.ui.headless._card import CardProps as HeadlessCardProps


class ThemedCardProps(TypedDict, total=False):
    """Props accepted by the themed ``Card`` component."""

    cls: ClassValue
    cls_header: ClassValue
    cls_body: ClassValue
    cls_footer: ClassValue


@define_component(custom_element_name="webcompy-card")
def Card(context: ComponentContext[ThemedCardProps]) -> Any:
    """Render a themed structural card.

    Composes the headless ``Card`` with the default ``webcompy-card`` and
    region classes (header/body/footer) whose token-based rules live in
    the shipped primitives stylesheet. Region rendering and slot wiring
    come from the headless component; user classes are appended after the
    themed defaults so user rules win at equal specificity.

    Args:
        context: Component context carrying the region class pass-through
            props and the ``header`` / ``default`` / ``footer`` slots.

    Returns:
        The rendered themed card element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessCardProps = {
        "cls": cls_attr("webcompy-card", props.get("cls", None)),
        "cls_header": cls_attr("webcompy-card-header", props.get("cls_header", None)),
        "cls_body": cls_attr("webcompy-card-body", props.get("cls_body", None)),
        "cls_footer": cls_attr("webcompy-card-footer", props.get("cls_footer", None)),
    }
    slots: dict[str, Any] = {}
    for name in ("header", "default", "footer"):
        content = context.slots(name, fallback=lambda: None)
        if content is not None:
            slots[name] = lambda c=content: c
    return HeadlessCard(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
