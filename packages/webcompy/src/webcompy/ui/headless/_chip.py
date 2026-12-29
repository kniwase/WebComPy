"""Headless Chip component rendering a removable tag label."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Chip", "ChipProps"]


class ChipProps(TypedDict, total=False):
    """Props accepted by the headless ``Chip`` component."""

    label: str | SignalBase[Any]
    removable: bool | SignalBase[bool]
    on_remove: Callable[[], None]
    variant: str | SignalBase[str]
    disabled: bool | SignalBase[bool]
    remove_label: str | SignalBase[str]
    cls: ClassValue
    cls_label: ClassValue
    cls_remove: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-chip"
_LABEL_CLASS = "webcompy-headless-chip-label"
_REMOVE_CLASS = "webcompy-headless-chip-remove"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _read_text(raw: Any, default: str = "") -> str:
    """Read a text prop as a display string.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.
        default: Text used when the unwrapped value is ``None``.

    Returns:
        The text string.

    """
    value = _unwrap(raw, None)
    return default if value is None else str(value)


def _read_bool(raw: Any) -> bool:
    """Read a boolean prop, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` holding the flag.

    Returns:
        The truthiness of the unwrapped value.

    """
    return bool(_unwrap(raw, False))


@define_component(custom_element_name="headless-chip")
def Chip(context: ComponentContext[ChipProps]) -> Any:
    """Render a tag label with an optional dismiss button.

    The remove button renders when ``removable`` is set or an
    ``on_remove`` callback is provided; activating it invokes
    ``on_remove`` once unless the chip is ``disabled``. A signal
    ``removable`` shows and hides the remove button reactively, and
    a signal ``variant`` updates ``data-variant`` reactively (the
    attribute is omitted while the variant is ``None``).
    ``remove_label`` supplies the remove button's ``aria-label`` and
    ``variant``, when given, is exposed as ``data-variant``. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the chip props plus the
            ``cls``, ``cls_label``, and ``cls_remove`` props.

    Returns:
        The rendered headless chip element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    label_raw = props.get("label", "")
    disabled_raw = props.get("disabled", False)
    removable_raw = props.get("removable", False)
    on_remove = props.get("on_remove")
    remove_label_raw = props.get("remove_label", "Remove")
    variant_raw = props.get("variant")

    def _disabled() -> bool:
        """Return the effective disabled flag."""
        return _read_bool(disabled_raw)

    def _handle_remove(_event_obj: Any = None) -> None:
        """Invoke ``on_remove`` once when the chip is enabled."""
        if _disabled():
            return
        if callable(on_remove):
            on_remove()

    children: list[Any] = [
        create_element(
            "span",
            {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
            use_computed(lambda: _read_text(label_raw)),
        )
    ]

    def _make_remove_button() -> Any:
        """Build the remove button element."""
        remove_attrs: dict[str, Any] = {
            "type": "button",
            "aria-label": use_computed(lambda: _read_text(remove_label_raw, "Remove") or "Remove"),
            "class": cls_attr(_REMOVE_CLASS, props.get("cls_remove", None)),
            event("click"): _handle_remove,
        }
        if isinstance(disabled_raw, SignalBase):
            remove_attrs["disabled"] = use_computed(lambda: _disabled())
            remove_attrs["aria-disabled"] = use_computed(lambda: "true" if _disabled() else "false")
        elif _disabled():
            remove_attrs["disabled"] = True
            remove_attrs["aria-disabled"] = "true"
        return create_element(
            "button",
            remove_attrs,
            create_element("span", {"aria-hidden": "true"}, "\u00d7"),
        )

    if isinstance(removable_raw, SignalBase) or on_remove is not None:
        show_remove = use_computed(lambda: _read_bool(removable_raw) or on_remove is not None)
        children.append(switch({"case": show_remove, "generator": _make_remove_button}))
    elif _read_bool(removable_raw):
        children.append(_make_remove_button())

    root_attrs: dict[str, Any] = {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))}
    if variant_raw is not None:

        def _variant_value() -> Any:
            """Return the current ``data-variant`` value or ``False`` to omit it."""
            value = _unwrap(variant_raw, None)
            return str(value) if value is not None else False

        root_attrs["data-variant"] = use_computed(_variant_value)
    return create_element("span", root_attrs, *children)
