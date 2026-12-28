"""Headless IconButton component providing icon-only button semantics."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["IconButton", "IconButtonProps"]


class IconButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``IconButton`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    aria_label: str
    cls: ClassValue


_TYPES = ("button", "submit", "reset")
_VARIANTS = ("primary", "secondary", "ghost", "danger")
_SIZES = ("sm", "md", "lg")

_FRAMEWORK_CLASS = "webcompy-headless-icon-button"


def _read_bool(raw: Any) -> bool:
    if isinstance(raw, SignalBase):
        return bool(raw.value)
    return bool(raw)


@define_component(custom_element_name="headless-icon-button")
def IconButton(context: ComponentContext[IconButtonProps]) -> Any:
    """Render an icon-only button labelled via ``aria_label``.

    The ``type`` prop defaults to ``button``. The ``variant`` and
    ``size`` props select the button presentation and are exposed via
    ``data-variant`` and ``data-size`` plus modifier classes, while
    ``disabled`` and ``loading`` suppress click activation. Each of
    ``disabled`` and ``loading`` accepts a plain boolean or a
    signal-like object; while loading, the button carries
    ``aria-busy="true"`` and is disabled. The ``aria_label`` prop
    must be a non-blank string supplying the accessible name for the
    icon-only control. The ``icon`` slot supplies the icon content
    and the ``default`` slot supplies any additional content.

    Args:
        context: Component context carrying the button props plus
            the ``aria_label`` and ``cls`` props and the ``icon``
            and ``default`` slots.

    Returns:
        The rendered headless icon button element.

    Raises:
        ValueError: If ``aria_label`` is missing or blank, or if
            ``type``, ``variant``, or ``size`` is not a supported
            value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    aria_label = props.get("aria_label")
    if not isinstance(aria_label, str) or not aria_label.strip():
        raise ValueError(f"aria_label must be a non-blank string, got {aria_label!r}")
    button_type = props.get("type", "button")
    if button_type not in _TYPES:
        raise ValueError(f"type must be one of 'button', 'submit', 'reset', got {button_type!r}")
    variant = props.get("variant", "primary")
    if variant not in _VARIANTS:
        raise ValueError(f"variant must be one of 'primary', 'secondary', 'ghost', 'danger', got {variant!r}")
    size = props.get("size", "md")
    if size not in _SIZES:
        raise ValueError(f"size must be one of 'sm', 'md', 'lg', got {size!r}")
    disabled_raw = props.get("disabled", False)
    loading_raw = props.get("loading", False)
    on_click = props.get("on_click")

    def _is_loading() -> bool:
        return _read_bool(loading_raw)

    def _is_disabled() -> bool:
        return _read_bool(disabled_raw) or _is_loading()

    def _handle_click(event_obj: Any = None) -> None:
        if _is_disabled():
            return
        if on_click is not None:
            on_click(event_obj)

    attrs: dict[str, Any] = {
        "type": button_type,
        "data-variant": variant,
        "data-size": size,
        "aria-label": aria_label,
        "class": cls_attr(
            f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{variant} {_FRAMEWORK_CLASS}--{size}",
            props.get("cls", None),
        ),
        event("click"): _handle_click,
    }
    if isinstance(disabled_raw, SignalBase) or isinstance(loading_raw, SignalBase):
        attrs["disabled"] = use_computed(lambda: bool(_is_disabled()))
        attrs["aria-busy"] = use_computed(lambda: "true" if _is_loading() else False)
    else:
        if _is_loading():
            attrs["aria-busy"] = "true"
        if _is_disabled():
            attrs["disabled"] = True
    children: list[Any] = []
    for slot_name in ("icon", "default"):
        content = context.slots(slot_name, fallback=lambda: None)
        if content is not None:
            if isinstance(content, (list, tuple)):
                children.extend(content)
            else:
                children.append(content)
    return create_element("button", attrs, *children)
