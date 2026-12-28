"""Headless ColorInput control synchronizing a native color input and a hex text input."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    ControlState,
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    optional_text_attrs,
    resolve_bind_target,
)

__all__ = ["ColorInput", "ColorInputProps"]


class ColorInputProps(TypedDict, total=False):
    """Props accepted by the headless ``ColorInput`` component."""

    field: Field[Any]
    value: str | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    id: str
    aria_label: str
    name: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_color: ClassValue
    cls_text: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-color-input"
_COLOR_CLASS = "webcompy-headless-color-input-color"
_TEXT_CLASS = "webcompy-headless-color-input-text"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_DEFAULT_COLOR = "#000000"


def _normalize_hex(value: Any) -> str | None:
    """Normalize a full ``#RRGGBB`` hex string to lowercase.

    Args:
        value: Candidate hex color value.

    Returns:
        The lowercase ``#rrggbb`` text, or ``None`` when invalid.

    """
    if not isinstance(value, str):
        return None
    if not _HEX_RE.match(value):
        return None
    return value.lower()


def _event_value(ev: Any) -> str:
    """Read the typed text from an input event target.

    Args:
        ev: DOM event or event mapping carrying the input target.

    Returns:
        The target's current value as text, or an empty string.

    """
    target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
    if target is None:
        return ""
    raw = getattr(target, "value", None)
    if raw is None:
        getter = getattr(target, "getAttribute", None)
        if callable(getter):
            with contextlib.suppress(Exception):
                raw = getter("value")
    return "" if raw is None else str(raw)


@define_component(custom_element_name="headless-color-input")
def ColorInput(context: ComponentContext[ColorInputProps]) -> Any:
    """Render a native color input synchronized with a hex text input.

    The inputs bind to either a forms-module ``Field`` (``field`` prop)
    or a raw ``#RRGGBB`` hex string value (``value`` plus optional
    ``on_change``); supplying both is an error. The native color input
    and the hex text input always show the same value: entering a full
    ``#RRGGBB`` hex value in either input updates the other input and
    the bound value, normalizing uppercase hex to lowercase. Shorthand
    values such as ``"#fff"`` and other invalid strings are rejected
    without overwriting the bound value or the color input, with the
    typed draft text retained in the text input. The native color
    picker carries an accessible name derived from ``aria_label`` or
    the FormField label (``Color picker`` by default). In raw mode the
    invalid state is exposed directly via ``data-state="invalid"`` on
    the text input; inside a ``FormField`` the field-mode invalid state
    follows the canonical touched-and-invalid gating, and blurring the
    text input touches the field.

    Args:
        context: Component context carrying the color-input props plus
            the ``cls``, ``cls_color``, and ``cls_text`` props.

    Returns:
        The rendered headless color-input element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    bind = resolve_bind_target(props, "ColorInput")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("ColorInput 'on_change' requires a bound 'field' or 'value'")

    field = bind.field
    signal = bind.signal
    disabled_raw = props.get("disabled", False)
    draft_text: Signal[str | None] = Signal(None)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _apply_valid(normalized: str) -> None:
        if field is not None:
            field.dirty.value = True
            with contextlib.suppress(Exception):
                field._clear_parse_error()
        if signal is not None:
            signal.value = normalized
        draft_text.value = None
        if on_change is not None:
            on_change(normalized)

    def _mark_invalid(raw: str) -> None:
        draft_text.value = raw
        if field is not None:
            field.dirty.value = True
            with contextlib.suppress(Exception):
                field._set_parse_error("Invalid color")

    def _set_target_value(ev: Any, value: str) -> None:
        target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
        if target is not None:
            with contextlib.suppress(Exception):
                target.value = value

    def _on_text_input(ev: Any) -> None:
        if _is_disabled():
            return
        raw = _event_value(ev)
        normalized = _normalize_hex(raw)
        if normalized is None:
            _mark_invalid(raw)
            return
        _apply_valid(normalized)
        _set_target_value(ev, normalized)

    def _on_color_input(ev: Any) -> None:
        if _is_disabled():
            return
        raw = _event_value(ev)
        normalized = _normalize_hex(raw)
        if normalized is None:
            return
        _apply_valid(normalized)
        _set_target_value(ev, normalized)

    def _on_blur(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _text_display() -> str:
        if draft_text.value is not None:
            return draft_text.value
        if signal is None:
            return ""
        current = signal.value
        if current is None:
            return ""
        return str(current)

    def _color_display() -> str:
        if signal is None:
            return _DEFAULT_COLOR
        normalized = _normalize_hex(signal.value)
        return normalized if normalized is not None else _DEFAULT_COLOR

    canonical = control_state(field, ctx)
    if field is not None:
        state = canonical
    else:
        state = ControlState(
            data_state=use_computed(lambda: "invalid" if draft_text.value is not None else "valid"),
            aria_invalid=use_computed(lambda: "true" if draft_text.value is not None else False),
            aria_describedby=use_computed(lambda: False),
        )

    text_base: dict[str, Any] = {
        "type": "text",
        "value": use_computed(_text_display),
        **optional_text_attrs(props, ("name", "disabled", "required")),
    }
    text_control_id = compose_control_id(props, ctx)
    text_attrs = compose_attrs(
        text_base,
        framework_class=_TEXT_CLASS,
        props=props,
        state=state,
        control_id=text_control_id,
    )
    text_attrs["class"] = cls_attr(_TEXT_CLASS, props.get("cls_text", None))
    text_attrs["@input"] = _on_text_input
    text_attrs["@blur"] = _on_blur
    text_el = create_element("input", text_attrs)

    base_label = props.get("aria_label") or (ctx.label if ctx is not None and ctx.label else "")
    color_label = f"{base_label} (color picker)" if base_label else "Color picker"
    color_attrs: dict[str, Any] = {
        "type": "color",
        "class": cls_attr(_COLOR_CLASS, props.get("cls_color", None)),
        "aria-label": color_label,
        "value": use_computed(_color_display),
        "@input": _on_color_input,
    }
    if props.get("name"):
        color_attrs["name"] = props["name"]
    if isinstance(disabled_raw, SignalBase):
        color_attrs["disabled"] = use_computed(_is_disabled)
    elif disabled_raw:
        color_attrs["disabled"] = True
    if text_control_id:
        color_attrs["id"] = f"{text_control_id}-color"
    color_el = create_element("input", color_attrs)

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        color_el,
        text_el,
    )
