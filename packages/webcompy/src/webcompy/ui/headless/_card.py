"""Headless Card component providing a structural container with regions."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props


class CardProps(TypedDict, total=False):
    """Props accepted by the headless ``Card`` component."""

    cls: ClassValue
    cls_header: ClassValue
    cls_body: ClassValue
    cls_footer: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-card"
_HEADER_CLASS = "webcompy-headless-card-header"
_BODY_CLASS = "webcompy-headless-card-body"
_FOOTER_CLASS = "webcompy-headless-card-footer"


@define_component(custom_element_name="headless-card")
def Card(context: ComponentContext[CardProps]) -> Any:
    """Render a structural container with header, body, and footer regions.

    Card is behavior-free: it only wires named regions through so layout
    containers share class hooks instead of each application re-deriving
    them. A region element is rendered only when its slot is supplied
    (``header``, ``default`` for the body, ``footer``). Part class props
    style individual regions; ``cls`` targets the root. No visual
    styling is emitted.

    Args:
        context: Component context carrying the region class pass-through
            props and the ``header`` / ``default`` / ``footer`` slots.

    Returns:
        The rendered headless card element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    children: list[Any] = []

    header = context.slots("header", fallback=lambda: None)
    if header is not None:
        header_inner = header if isinstance(header, list) else [header]
        children.append(
            create_element(
                "div",
                {"class": cls_attr(_HEADER_CLASS, props.get("cls_header", None))},
                *header_inner,
            )
        )

    body = context.slots("default", fallback=lambda: None)
    if body is not None:
        body_inner = body if isinstance(body, list) else [body]
        children.append(
            create_element("div", {"class": cls_attr(_BODY_CLASS, props.get("cls_body", None))}, *body_inner)
        )

    footer = context.slots("footer", fallback=lambda: None)
    if footer is not None:
        footer_inner = footer if isinstance(footer, list) else [footer]
        children.append(
            create_element(
                "div",
                {"class": cls_attr(_FOOTER_CLASS, props.get("cls_footer", None))},
                *footer_inner,
            )
        )

    return create_element("div", {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))}, *children)
