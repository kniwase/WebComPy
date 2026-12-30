"""Themed Feedback component composing the headless Feedback with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._feedback import Feedback as HeadlessFeedback

__all__ = ["Feedback", "FeedbackProps", "ThemedFeedbackProps"]


class ThemedFeedbackProps(TypedDict, total=False):
    """Props accepted by the themed ``Feedback`` component."""

    field: Field[Any]
    value: int | SignalBase[int | None] | None
    on_change: Callable[[int | None], None]
    variant: Literal["thumbs", "faces", "stars"]
    clearable: bool
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_option: ClassValue


FeedbackProps = ThemedFeedbackProps

_FRAMEWORK_CLASS = "webcompy-feedback"
_OPTION_CLASS = "webcompy-feedback-option"
_FORWARDED_PROPS = (
    "field",
    "value",
    "on_change",
    "variant",
    "clearable",
    "id",
    "aria_label",
    "disabled",
    "required",
)


@define_component(custom_element_name="webcompy-feedback")
def Feedback(context: ComponentContext[ThemedFeedbackProps]) -> Any:
    """Render a themed feedback rating control composing the headless ``Feedback``.

    Composes the headless ``Feedback`` with the default
    ``webcompy-feedback`` classes. Rating variants, keyboard
    navigation, and validation follow the headless component
    contract; user classes are appended after the themed defaults.

    Args:
        context: Component context carrying the feedback props plus
            the ``cls`` and ``cls_option`` props.

    Returns:
        The rendered themed feedback element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    if props.get("field") is not None and "value" in props:
        raise WebComPyException("Feedback accepts either 'field' or 'value'/'on_change', not both")
    if props.get("on_change") is not None and props.get("field") is None and "value" not in props:
        raise WebComPyException("Feedback 'on_change' requires a bound 'field' or 'value'")
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_option": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
    }
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    return HeadlessFeedback(cast("Any", headless_props))
