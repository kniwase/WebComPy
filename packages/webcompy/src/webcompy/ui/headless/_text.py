"""Headless Text component rendering styled text content."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Text", "TextProps"]


class TextProps(TypedDict, total=False):
    """Props accepted by the headless ``Text`` component."""

    variant: Literal["body", "muted", "caption"]
    cls: ClassValue


_VARIANTS = ("body", "muted", "caption")

_FRAMEWORK_CLASS = "webcompy-headless-text"


@define_component(custom_element_name="headless-text")
def Text(context: ComponentContext[TextProps]) -> Any:
    """Render text content with the requested ``variant`` styling hook.

    The ``variant`` prop (``body``, ``muted``, or ``caption``; default
    ``body``) selects the text presentation: ``body`` and ``muted``
    render a ``<p>`` element, while ``caption`` renders a ``<span>``.
    The ``default`` slot supplies the text content.

    Args:
        context: Component context carrying the ``variant`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered headless text element.

    Raises:
        ValueError: If ``variant`` is not a supported variant.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    variant = props.get("variant", "body")
    if variant not in _VARIANTS:
        raise ValueError(f"variant must be one of 'body', 'muted', 'caption', got {variant!r}")
    tag = "span" if variant == "caption" else "p"
    attrs: dict[str, Any] = {
        "data-variant": variant,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{variant}", props.get("cls", None)),
    }
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element(tag, attrs, *children)
