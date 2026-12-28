"""Themed Textarea component composing the headless Textarea."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._textarea import Textarea as HeadlessTextarea
from webcompy.ui.headless._textarea import TextareaProps as HeadlessTextareaProps


class TextareaProps(TypedDict, total=False):
    """Props for the themed ``Textarea`` component."""

    field: Field[Any]
    value: Any
    on_change: Any
    id: str
    aria_label: str
    placeholder: str
    name: str
    rows: int
    disabled: bool
    required: bool
    cls: ClassValue


@define_component(custom_element_name="webcompy-textarea")
def Textarea(context: ComponentContext[TextareaProps]) -> Any:
    """Render a themed multiline text area.

    Composes the headless ``Textarea`` and supplies token-based default
    classes; behavior and accessibility wiring are inherited.

    Args:
        context: Component context with the textarea props.

    Returns:
        The themed textarea element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessTextareaProps = {
        "value": props.get("value"),  # type: ignore[typeddict-item]
        "id": props.get("id", ""),
        "aria_label": props.get("aria_label", ""),
        "placeholder": props.get("placeholder", ""),
        "name": props.get("name", ""),
        "rows": props.get("rows", 4),
        "disabled": props.get("disabled", False),
        "required": props.get("required", False),
        "cls": cls_attr("webcompy-textarea", props.get("cls", None)),
    }
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    return HeadlessTextarea(headless_props)  # type: ignore[call-arg]
