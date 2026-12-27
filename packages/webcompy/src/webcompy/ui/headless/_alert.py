"""Headless Alert component providing inline feedback with announcement roles."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed, use_state
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

AlertVariant = Literal["info", "success", "warning", "error"]

_ROLE_BY_VARIANT: dict[str, str] = {"info": "status", "success": "status", "warning": "alert", "error": "alert"}


class AlertProps(TypedDict, total=False):
    """Props accepted by the headless ``Alert`` component."""

    variant: str
    dismissable: bool
    on_dismiss: Callable[[], None]
    dismiss_label: str
    cls: ClassValue
    cls_dismiss: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-alert"
_DISMISS_CLASS = "webcompy-headless-alert-dismiss"


@define_component(custom_element_name="headless-alert")
def Alert(context: ComponentContext[AlertProps]) -> Any:
    """Render an inline feedback region with variant-driven semantics.

    The error and warning variants announce assertively through
    ``role="alert"``; info and success are polite via ``role="status"``.
    When ``dismissable`` is set the alert renders an accessible dismiss
    button; activating it hides the alert (the root carries the boolean
    ``hidden`` attribute, removing it from the accessibility tree) and
    invokes the optional ``on_dismiss`` callback. The ``data-variant``
    attribute mirrors the variant for styling hooks; no interaction state
    beyond dismissal is exposed. No visual styling is emitted.

    Args:
        context: Component context carrying the ``variant``,
            ``dismissable``, ``on_dismiss``, ``dismiss_label``, and class
            pass-through props. The ``default`` slot supplies the message.

    Returns:
        The rendered headless alert element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    variant = props.get("variant", "info")
    if variant not in _ROLE_BY_VARIANT:
        variant = "info"
    dismissable = bool(props.get("dismissable", False))
    on_dismiss: Callable[[], None] | None = props.get("on_dismiss")
    dismiss_label = props.get("dismiss_label", "Dismiss")

    dismissed = use_state(lambda: False)

    def _dismiss(_ev: Any = None) -> None:
        dismissed.value = True
        if on_dismiss is not None:
            on_dismiss()

    attrs: dict[str, Any] = {
        "role": _ROLE_BY_VARIANT[variant],
        "data-variant": variant,
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "hidden": use_computed(lambda: bool(dismissed.value)),
    }

    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, list):
            children.extend(content)
        else:
            children.append(content)
    if dismissable:
        dismiss_attrs: dict[str, Any] = {
            "type": "button",
            "aria-label": dismiss_label,
            "class": cls_attr(_DISMISS_CLASS, props.get("cls_dismiss", None)),
            event("click"): _dismiss,
        }
        children.append(create_element("button", dismiss_attrs, dismiss_label))

    return create_element("div", attrs, *children)
