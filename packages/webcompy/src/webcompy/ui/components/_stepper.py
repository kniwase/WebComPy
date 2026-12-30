"""Themed Stepper component rendering ordered step progress."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._stepper import Stepper as HeadlessStepper
from webcompy.ui.headless._stepper import StepperProps as HeadlessStepperProps

__all__ = ["Stepper", "StepperProps", "StepperStep", "ThemedStepperProps"]


class StepperStep(TypedDict, total=False):
    """One step entry accepted by the themed ``Stepper`` component."""

    label: str
    description: str
    state: Literal["completed", "active", "upcoming", "error"]
    disabled: bool
    id: str


class ThemedStepperProps(TypedDict, total=False):
    """Props accepted by the themed ``Stepper`` component."""

    steps: Sequence[StepperStep] | SignalBase[Any]
    active: int | SignalBase[Any]
    orientation: str
    on_step_click: Callable[[Any], None]
    aria_label: str
    cls: ClassValue
    cls_list: ClassValue
    cls_step: ClassValue
    cls_indicator: ClassValue
    cls_label: ClassValue
    cls_description: ClassValue
    cls_connector: ClassValue


StepperProps = ThemedStepperProps

_ROOT_CLASS = "webcompy-stepper"
_LIST_CLASS = "webcompy-stepper-list"
_STEP_CLASS = "webcompy-stepper-step"
_INDICATOR_CLASS = "webcompy-stepper-indicator"
_LABEL_CLASS = "webcompy-stepper-label"
_DESCRIPTION_CLASS = "webcompy-stepper-description"
_CONNECTOR_CLASS = "webcompy-stepper-connector"


@define_component(custom_element_name="webcompy-stepper")
def Stepper(context: ComponentContext[ThemedStepperProps]) -> Any:
    """Render themed ordered step progress composing the headless stepper.

    Step states, the active ``aria-current`` marker, and disabled
    click blocking follow the headless component contract, with
    token-based default classes supplied by the themed layer.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the stepper props plus
            the ``cls``, ``cls_list``, ``cls_step``, ``cls_indicator``,
            ``cls_label``, ``cls_description``, and ``cls_connector``
            props.

    Returns:
        The rendered themed stepper element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessStepperProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_list": cls_attr(_LIST_CLASS, props.get("cls_list", None)),
        "cls_step": cls_attr(_STEP_CLASS, props.get("cls_step", None)),
        "cls_indicator": cls_attr(_INDICATOR_CLASS, props.get("cls_indicator", None)),
        "cls_label": cls_attr(_LABEL_CLASS, props.get("cls_label", None)),
        "cls_description": cls_attr(_DESCRIPTION_CLASS, props.get("cls_description", None)),
        "cls_connector": cls_attr(_CONNECTOR_CLASS, props.get("cls_connector", None)),
    }
    if props.get("steps") is not None:
        headless_props["steps"] = props["steps"]
    if props.get("active") is not None:
        headless_props["active"] = props["active"]
    if props.get("orientation") is not None:
        headless_props["orientation"] = props["orientation"]
    if props.get("on_step_click") is not None:
        headless_props["on_step_click"] = props["on_step_click"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    return HeadlessStepper(headless_props)  # type: ignore[call-arg]
