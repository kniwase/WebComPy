"""Themed Checkbox component composing the headless Checkbox."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._checkbox import Checkbox as HeadlessCheckbox
from webcompy.ui.headless._checkbox import CheckboxProps as HeadlessCheckboxProps


class CheckboxProps(TypedDict, total=False):
    """Props for the themed ``Checkbox`` component."""

    field: Field[Any]
    value: Any
    on_change: Any
    id: str
    aria_label: str
    label: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue
    cls_label: ClassValue


@define_component(custom_element_name="webcompy-checkbox")
def Checkbox(context: ComponentContext[CheckboxProps]) -> Any:
    """Render a themed checkbox.

    Composes the headless ``Checkbox`` and supplies token-based default
    classes for the root and its parts; behavior and accessibility
    wiring are inherited.

    Args:
        context: Component context with the checkbox props.

    Returns:
        The themed checkbox element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessCheckboxProps = {
        "value": props.get("value"),  # type: ignore[typeddict-item]
        "id": props.get("id", ""),
        "aria_label": props.get("aria_label", ""),
        "label": props.get("label", ""),
        "disabled": props.get("disabled", False),
        "required": props.get("required", False),
        "cls": cls_attr("webcompy-checkbox", props.get("cls", None)),
        "cls_input": cls_attr("webcompy-checkbox-input", props.get("cls_input", None)),
        "cls_label": cls_attr("webcompy-checkbox-label", props.get("cls_label", None)),
    }
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    return HeadlessCheckbox(headless_props)  # type: ignore[call-arg]
