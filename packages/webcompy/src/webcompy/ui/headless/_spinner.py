"""Headless Spinner component providing an accessible loading status region."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props


class SpinnerProps(TypedDict, total=False):
    """Props accepted by the headless ``Spinner`` component."""

    label: str
    aria_label: str
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-spinner"
_SR_ONLY_CLASS = "webcompy-sr-only"
_STATE = "loading"


@define_component(custom_element_name="headless-spinner")
def Spinner(context: ComponentContext[SpinnerProps]) -> Any:
    """Render an accessible loading status region without visual styling.

    The root element carries ``role="status"``, ``data-state="loading"``,
    and the framework class followed by the user ``cls`` classes.
    The accessible name comes from ``label`` rendered as visually hidden
    text; when ``label`` is empty, ``aria_label`` is applied as the
    ``aria-label`` attribute instead. Supplying neither leaves the status
    region unnamed. No colors, spacing, typography, or animation are
    emitted; style the component through ``cls`` and the
    ``data-state`` attribute.

    Args:
        context: Component context carrying the ``label``, ``aria_label``,
            and ``cls`` props.

    Returns:
        The rendered headless spinner element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    label = props.get("label", "")
    aria_label = props.get("aria_label", "")

    attrs: dict[str, Any] = {
        "role": "status",
        "data-state": _STATE,
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }

    children: list[Any] = []
    if label:
        children.append(create_element("span", {"class": _SR_ONLY_CLASS}, label))
    elif aria_label:
        attrs["aria-label"] = aria_label

    return create_element("div", attrs, *children)
