"""Themed FormField component composing the headless FormField wrapper."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id
from webcompy.ui.headless._form_field import FormField as HeadlessFormField
from webcompy.ui.headless._form_field import FormFieldProps as HeadlessFormFieldProps
from webcompy.ui.headless._form_field_context import FormFieldContext
from webcompy.ui.headless._form_utils import providing_form_field_context


class FormFieldProps(TypedDict, total=False):
    """Props for the themed ``FormField`` component."""

    field: Field[Any]
    label: str
    control_id: str
    error_id: str
    cls: ClassValue
    cls_label: ClassValue
    cls_control: ClassValue
    cls_error: ClassValue


@define_component(custom_element_name="webcompy-form-field")
def FormField(context: ComponentContext[FormFieldProps]) -> Any:
    """Render a themed form field wrapper.

    Composes the headless ``FormField`` and supplies token-based default
    classes for the label, control wrapper, and error region; the error
    gating behavior is inherited. Because slot content evaluates eagerly
    in this wrapper's pass, the association ids are generated here from
    the instance's transfer id, provided to the DI scope for the duration
    of this render pass only (siblings rendered afterwards never observe
    them), and forwarded to the headless wrapper as ``control_id`` /
    ``error_id`` props so caption, control, and error region agree.

    Args:
        context: Component context with the field props and the control
            slot content.

    Returns:
        The themed form field element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    control_id = props.get("control_id", "") or component_dom_id("form-field-control", context)
    error_id = props.get("error_id", "") or component_dom_id("form-field-error", context)
    with providing_form_field_context(
        context, FormFieldContext(control_id=control_id, error_id=error_id, label=props.get("label", ""))
    ):
        slot_content = context.slots("default", fallback=lambda: None)
        headless_props: HeadlessFormFieldProps = {
            "label": props.get("label", ""),
            "control_id": control_id,
            "error_id": error_id,
            "cls": cls_attr("webcompy-form-field", props.get("cls", None)),
            "cls_label": cls_attr("webcompy-form-field-label", props.get("cls_label", None)),
            "cls_control": cls_attr("webcompy-form-field-control", props.get("cls_control", None)),
            "cls_error": cls_attr("webcompy-form-field-error", props.get("cls_error", None)),
        }
        if (field := props.get("field")) is not None:
            headless_props["field"] = field
        slots: dict[str, Any] = {}
        if slot_content is not None:
            slots["default"] = lambda: slot_content
        return HeadlessFormField(headless_props, slots=slots)  # type: ignore[call-arg]
