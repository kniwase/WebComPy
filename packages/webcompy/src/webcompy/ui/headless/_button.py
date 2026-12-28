"""Headless Button component providing button interaction semantics."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Button", "ButtonProps"]


class ButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``Button`` component."""

    type: Literal["button", "submit", "reset"]
    variant: Literal["primary", "secondary", "ghost", "danger"]
    size: Literal["sm", "md", "lg"]
    disabled: bool | SignalBase[bool]
    loading: bool | SignalBase[bool]
    on_click: Callable[[Any], None]
    cls: ClassValue


_TYPES = ("button", "submit", "reset")
_VARIANTS = ("primary", "secondary", "ghost", "danger")
_SIZES = ("sm", "md", "lg")

_FRAMEWORK_CLASS = "webcompy-headless-button"


def _read_bool(raw: Any) -> bool:
    if isinstance(raw, SignalBase):
        return bool(raw.value)
    return bool(raw)


@define_component(custom_element_name="headless-button")
def Button(context: ComponentContext[ButtonProps]) -> Any:
    """Render a button with type, variant, size, and state props.

    The ``type`` prop defaults to ``button``. The ``variant`` and
    ``size`` props select the button presentation and are exposed via
    ``data-variant`` and ``data-size`` plus modifier classes, while
    ``disabled`` and ``loading`` suppress click activation. Each of
    ``disabled`` and ``loading`` accepts a plain boolean or a
    signal-like object; while loading, the button carries
    ``aria-busy="true"`` and is disabled. The ``default`` slot
    supplies the button content.

    Args:
        context: Component context carrying the button props plus
            the ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered headless button element.

    Raises:
        ValueError: If ``type``, ``variant``, or ``size`` is not a
            supported value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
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
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("button", attrs, *children)
