"""Themed LinkButton component composing the headless LinkButton with token styling."""

from __future__ import annotations

from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._link_button import LinkButton as HeadlessLinkButton

__all__ = ["LinkButton", "LinkButtonProps", "ThemedLinkButtonProps"]


class ThemedLinkButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``LinkButton`` component."""

    href: str | SignalBase[str | None] | None
    external: bool
    target: str | SignalBase[str | None] | None
    rel: str | SignalBase[str | None] | None
    disabled: bool | SignalBase[bool]
    aria_label: str
    id: str
    cls: ClassValue


LinkButtonProps = ThemedLinkButtonProps

_FRAMEWORK_CLASS = "webcompy-link-button"
_FORWARDED_PROPS = (
    "href",
    "external",
    "target",
    "rel",
    "disabled",
    "aria_label",
    "id",
)


@define_component(custom_element_name="webcompy-link-button")
def LinkButton(context: ComponentContext[ThemedLinkButtonProps]) -> Any:
    """Render a themed link button anchor composing the headless ``LinkButton``.

    Composes the headless ``LinkButton`` with the default
    ``webcompy-link-button`` class. URL allowlist validation,
    external-link ``rel`` merging, and disabled handling follow the
    headless component contract; user classes are appended after the
    themed defaults. The ``default`` slot supplies the anchor content.

    Args:
        context: Component context carrying the link props plus the
            ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered themed link button element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessLinkButton(cast("Any", headless_props), slots=slots)
