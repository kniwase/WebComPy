"""Themed ParameterForm component composing the headless ParameterForm with token styling."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._parameter_form import ParameterForm as HeadlessParameterForm
from webcompy.ui.headless._parameter_form import ParameterFormController
from webcompy.ui.headless._parameter_form import ParameterFormProps as HeadlessParameterFormProps

__all__ = ["ParameterForm", "ParameterFormController", "ParameterFormProps", "ThemedParameterFormProps"]


class ThemedParameterFormProps(TypedDict, total=False):
    """Props accepted by the themed ``ParameterForm`` component."""

    fields: Mapping[str, Field[Any] | SignalBase[Any]]
    builder: Callable[[ParameterFormController], Any]
    on_apply: Callable[[dict[str, Any]], None]
    apply_label: str
    reset_label: str
    disabled: bool
    cls: ClassValue
    cls_body: ClassValue
    cls_actions: ClassValue
    cls_apply: ClassValue
    cls_reset: ClassValue


ParameterFormProps = ThemedParameterFormProps

_FRAMEWORK_CLASS = "webcompy-parameter-form"
_BODY_CLASS = "webcompy-parameter-form-body"
_ACTIONS_CLASS = "webcompy-parameter-form-actions"
_APPLY_CLASS = "webcompy-parameter-form-apply"
_RESET_CLASS = "webcompy-parameter-form-reset"


@define_component(custom_element_name="webcompy-parameter-form")
def ParameterForm(context: ComponentContext[ThemedParameterFormProps]) -> Any:
    """Render a themed parameter form composing the headless ``ParameterForm``.

    Composes the headless ``ParameterForm`` with the default
    ``webcompy-parameter-form`` class and body, actions, Apply, and
    Reset classes. User classes are appended after the themed defaults.
    The ``builder`` prop (receiving the shared
    ``ParameterFormController``) and the ``default`` slot are forwarded
    to the headless component. Staged drafts, dirty tracking, the
    clean/invalid Apply gating, Reset restoration, and the single
    ``on_apply`` invocation follow the headless component contract.

    Args:
        context: Component context carrying the parameter-form props
            plus the ``cls``, ``cls_body``, ``cls_actions``,
            ``cls_apply``, and ``cls_reset`` props, and the ``default``
            slot used when no ``builder`` prop is given.

    Returns:
        The rendered themed parameter-form element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessParameterFormProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_body": cls_attr(_BODY_CLASS, props.get("cls_body", None)),
        "cls_actions": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None)),
        "cls_apply": cls_attr(_APPLY_CLASS, props.get("cls_apply", None)),
        "cls_reset": cls_attr(_RESET_CLASS, props.get("cls_reset", None)),
    }
    if props.get("fields") is not None:
        headless_props["fields"] = props["fields"]  # type: ignore[typeddict-item]
    if (builder := props.get("builder")) is not None:
        headless_props["builder"] = builder
    if (on_apply := props.get("on_apply")) is not None:
        headless_props["on_apply"] = on_apply
    for key in ("apply_label", "reset_label"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessParameterForm(headless_props, slots=slots)
