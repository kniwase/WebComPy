"""Headless Pills component for single- and multi-selection pill groups."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, NotRequired, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue
from webcompy.elements._bind import is_bind_target
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
)

__all__ = ["PillOption", "Pills", "PillsProps"]


class PillOption(TypedDict, total=True):
    """One option entry for the headless ``Pills`` component.

    Attributes:
        value: Option value selected into the bound value.
        label: Visible pill label.
        disabled: Whether this option is disabled.

    """

    value: Any
    label: str
    disabled: NotRequired[bool]


class PillsProps(TypedDict, total=False):
    """Props accepted by the headless ``Pills`` component."""

    field: Field[Any]
    value: Any
    on_change: Callable[[Any], None]
    options: Sequence[PillOption]
    selection_mode: Literal["single", "multi"]
    clearable: bool
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_pill: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-pills"
_OPTION_CLASS = "webcompy-headless-pills-pill"
_BINARY_TYPES = (str, bytes, bytearray, memoryview)


def _validate_options(raw: Any) -> list[dict[str, Any]]:
    """Validate the ``options`` prop for the ``Pills`` component.

    Args:
        raw: Raw options prop value.

    Returns:
        Copied option mappings in presentation order.

    Raises:
        ValueError: When options are not a non-empty sequence or an
            entry is missing ``value``/``label`` or has a non-string
            ``label``.
        TypeError: When an option entry is not a mapping.

    """
    if isinstance(raw, _BINARY_TYPES) or not isinstance(raw, Sequence):
        raise ValueError("options must be a non-empty sequence")
    options = list(raw)
    if not options:
        raise ValueError("options must be a non-empty sequence")
    validated: list[dict[str, Any]] = []
    for entry in options:
        if not isinstance(entry, Mapping):
            raise TypeError("PillOption entries must be mappings")
        if "value" not in entry or "label" not in entry:
            raise ValueError("PillOption entries require 'value' and 'label'")
        if not isinstance(entry["label"], str):
            raise ValueError("PillOption 'label' must be a string")
        validated.append(dict(entry))
    return validated


def _validate_multi_value(value: Any) -> list[Any]:
    """Validate a multi-selection bound value.

    Args:
        value: Raw bound value to validate.

    Returns:
        A fresh list copy of the selected values, treating ``None``
        as an empty selection.

    Raises:
        TypeError: When the value is neither ``None`` nor a
            non-binary sequence.

    """
    if value is None:
        return []
    if isinstance(value, _BINARY_TYPES) or not isinstance(value, Sequence):
        raise TypeError("Pills multi-selection value must be a sequence or None")
    return list(value)


@define_component(custom_element_name="headless-pills")
def Pills(context: ComponentContext[PillsProps]) -> Any:
    """Render a pill group with single- or multi-selection semantics.

    In ``"single"`` mode (the default) the group renders as a
    ``radiogroup`` of ``radio`` options with roving tabindex;
    re-activating the selected option clears to ``None`` when
    ``clearable`` is true. In ``"multi"`` mode the group renders as a
    ``group`` of toggle buttons where ``None`` is treated as an empty
    selection and arrow keys only move focus. The selection binds to
    either a forms-module ``Field`` (``field`` prop) or a raw value
    (``value`` plus optional ``on_change``); supplying both is an
    error.

    Args:
        context: Component context carrying the pills props plus the
            ``cls`` and ``cls_pill`` props.

    Returns:
        The rendered headless pills element.

    Raises:
        WebComPyException: When both binding modes are supplied,
            ``on_change`` is given without a bound value, or the
            bound value signal is not writable.
        ValueError: When the selection mode is invalid.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    field: Any = props.get("field")
    has_value = "value" in props
    value_raw: Any = props.get("value") if has_value else None
    on_change = props.get("on_change")
    if field is not None and has_value:
        raise WebComPyException("Pills accepts either 'field' or 'value'/'on_change', not both")
    if on_change is not None and field is None and not has_value:
        raise WebComPyException("Pills 'on_change' requires a bound 'field' or 'value'")

    options = _validate_options(props.get("options"))
    selection_mode = props.get("selection_mode", "single")
    if selection_mode not in ("single", "multi"):
        raise ValueError(f"unsupported selection_mode {selection_mode!r}")
    is_multi = selection_mode == "multi"
    clearable_raw: Any = props.get("clearable", True)
    clearable = True if clearable_raw is None else bool(clearable_raw)
    required = bool(props.get("required", False))

    external_signal: Any = None
    initial_raw: Any = None
    if field is not None:
        external_signal = field.value
        initial_raw = external_signal.value
    elif has_value:
        if isinstance(value_raw, SignalBase):
            if not is_bind_target(value_raw):
                raise WebComPyException("Pills 'value' signal must be writable")
            external_signal = value_raw
            initial_raw = value_raw.value
        else:
            initial_raw = value_raw

    validated_initial: list[Any] = []
    if is_multi:
        validated_initial = _validate_multi_value(initial_raw)

    validated_signal: Any = Signal(list(validated_initial)) if is_multi else None
    if external_signal is not None:
        write_signal: Any = external_signal
        effective_signal: Any = external_signal
    elif is_multi:
        write_signal = Signal(list(validated_initial))
        effective_signal = write_signal
    else:
        write_signal = Signal(initial_raw)
        effective_signal = write_signal
    if is_multi and external_signal is None:
        effective_signal = validated_signal

    disabled_raw: Any = props.get("disabled", False)
    consumers: list[Any] = []
    destroyed_box: list[bool] = [False]

    def _global_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _option_value(index: int) -> Any:
        return options[index].get("value")

    def _option_disabled(index: int) -> bool:
        if _global_disabled():
            return True
        return bool(options[index].get("disabled", False))

    def _enabled_indices() -> list[int]:
        return [i for i in range(len(options)) if not _option_disabled(i)]

    def _find_index(value: Any) -> int | None:
        for i in range(len(options)):
            option_value = _option_value(i)
            if option_value is not None and value is not None:
                if option_value == value:
                    return i
            elif option_value is value:
                return i
        return None

    def _selected_index() -> int | None:
        return _find_index(effective_signal.value)

    def _tabbable_index() -> int:
        selected = _selected_index()
        if selected is not None and not _option_disabled(selected):
            return selected
        enabled = _enabled_indices()
        return enabled[0] if enabled else 0

    def _is_pressed(value: Any) -> bool:
        current = validated_signal.value if validated_signal is not None else []
        if current is None:
            return False
        for item in current:
            if item is not None and value is not None:
                if item == value:
                    return True
            elif item is value:
                return True
        return False

    def _clear_parse_error() -> None:
        if field is not None:
            with contextlib.suppress(Exception):
                field._clear_parse_error()

    def _mark_field_dirty() -> None:
        if field is not None:
            field.dirty.value = True
            _clear_parse_error()

    def _select_single_value(value: Any) -> None:
        _mark_field_dirty()
        effective_signal.value = value
        if on_change is not None:
            on_change(value)

    def _activate_single(index: int) -> None:
        if _option_disabled(index):
            return
        if clearable and _selected_index() == index:
            _select_single_value(None)
        else:
            _select_single_value(_option_value(index))

    def _activate_multi(index: int) -> None:
        if _option_disabled(index):
            return
        option_value = _option_value(index)
        current = validated_signal.value
        current_list: list[Any] = [] if current is None else list(current)
        new_value: list[Any] = []
        found = False
        for item in current_list:
            if not found and item == option_value:
                found = True
                continue
            new_value.append(item)
        if not found:
            new_value.append(option_value)
        _mark_field_dirty()
        validated_signal.value = list(new_value)
        if write_signal is not validated_signal:
            write_signal.value = list(new_value)
        if on_change is not None:
            on_change(list(new_value))

    def _touch(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _on_external(_value: Any = None) -> None:
        if destroyed_box[0] or external_signal is None or validated_signal is None:
            return
        try:
            new_validated = _validate_multi_value(external_signal.value)
        except TypeError:
            validated_signal.value = []
            _clear_parse_error()
            raise
        validated_signal.value = list(new_validated)

    def _destroy_consumers() -> None:
        destroyed_box[0] = True
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()

    _register_before_destroy_chained(_destroy_consumers)
    if is_multi and external_signal is not None:
        consumers.append(external_signal.on_after_updating(_on_external))

    def _collect_buttons(root: Any) -> list[Any]:
        found: list[Any] = []
        stack = [root]
        while stack:
            node = stack.pop()
            try:
                if str(getattr(node, "nodeName", "")).upper() == "BUTTON":
                    found.append(node)
            except Exception:
                pass
            children = getattr(node, "childNodes", None)
            if children is None:
                continue
            try:
                count = children.length
            except Exception:
                count = len(children)
            for i in reversed(range(count)):
                child = children[i]
                if child is not None:
                    stack.append(child)
        return found

    def _focus_option(ev: Any, index: int) -> None:
        try:
            target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
            node = target
            container = None
            while node is not None:
                try:
                    if node.getAttribute("role") in ("radiogroup", "group"):
                        container = node
                        break
                    node = node.parentNode
                except Exception:
                    break
            if container is None:
                if target is not None:
                    with contextlib.suppress(Exception):
                        target.focus()
                return
            buttons = _collect_buttons(container)
            if 0 <= index < len(buttons):
                buttons[index].focus()
        except Exception:
            pass

    def _prevent_default(ev: Any) -> None:
        if hasattr(ev, "preventDefault"):
            with contextlib.suppress(Exception):
                ev.preventDefault()

    def _next_index(enabled: list[int], current: int, key: str) -> int:
        if key == "Home":
            return enabled[0]
        if key == "End":
            return enabled[-1]
        if key == "ArrowRight":
            for candidate in enabled:
                if candidate > current:
                    return candidate
            return enabled[0]
        for candidate in reversed(enabled):
            if candidate < current:
                return candidate
        return enabled[-1]

    def _on_click(index: int) -> None:
        if is_multi:
            _activate_multi(index)
        else:
            _activate_single(index)

    def _on_keydown(ev: Any, pressed_index: int) -> None:
        key = ev.get("key") if isinstance(ev, dict) else getattr(ev, "key", None)
        if key in (" ", "Enter"):
            if _option_disabled(pressed_index):
                return
            _prevent_default(ev)
            _on_click(pressed_index)
            return
        if key not in ("ArrowRight", "ArrowLeft", "Home", "End"):
            return
        enabled = _enabled_indices()
        if not enabled:
            return
        if is_multi:
            nxt = _next_index(enabled, pressed_index, key)
            _prevent_default(ev)
            _focus_option(ev, nxt)
            return
        selected = _selected_index()
        current = selected if selected is not None else pressed_index
        nxt = _next_index(enabled, current, key)
        _select_single_value(_option_value(nxt))
        _focus_option(ev, nxt)
        _prevent_default(ev)

    state = control_state(field, ctx)
    base_attrs: dict[str, Any] = {
        "role": "group" if is_multi else "radiogroup",
        "aria-required": False if is_multi else ("true" if required else False),
    }
    root_attrs = compose_attrs(
        base_attrs,
        framework_class=_FRAMEWORK_CLASS,
        props=props,
        state=state,
        control_id=compose_control_id(props, ctx),
    )
    if not props.get("aria_label") and ctx is not None and ctx.label:
        root_attrs["aria-label"] = ctx.label
    root_attrs["@blur"] = lambda ev: _touch(ev)

    children: list[Any] = []
    for idx, option in enumerate(options):
        opt_value = _option_value(idx)
        label = option.get("label")
        is_opt_disabled = bool(option.get("disabled", False))

        def _disabled_attr(dis: bool = is_opt_disabled) -> bool:
            return bool(dis or _global_disabled())

        def _aria_disabled_attr(dis: bool = is_opt_disabled) -> Any:
            return "true" if (dis or _global_disabled()) else False

        if is_multi:

            def _pressed(v: Any = opt_value) -> str:
                return "true" if _is_pressed(v) else "false"

            option_attrs: dict[str, Any] = {
                "type": "button",
                "aria-pressed": use_computed(_pressed),
                "aria-disabled": use_computed(_aria_disabled_attr),
                "disabled": use_computed(_disabled_attr),
                "class": cls_attr(_OPTION_CLASS, props.get("cls_pill", None)),
                "@click": lambda ev, i=idx: _on_click(i),
                "@keydown": lambda ev, i=idx: _on_keydown(ev, i),
                "@blur": lambda ev: _touch(ev),
            }
        else:

            def _checked(v: Any = opt_value) -> str:
                current = effective_signal.value
                if current is not None and v is not None:
                    return "true" if current == v else "false"
                return "true" if current is v else "false"

            def _tabindex(i: int = idx) -> str:
                return "0" if _tabbable_index() == i else "-1"

            option_attrs = {
                "type": "button",
                "role": "radio",
                "aria-checked": use_computed(_checked),
                "aria-disabled": use_computed(_aria_disabled_attr),
                "disabled": use_computed(_disabled_attr),
                "tabindex": use_computed(_tabindex),
                "class": cls_attr(_OPTION_CLASS, props.get("cls_pill", None)),
                "@click": lambda ev, i=idx: _on_click(i),
                "@keydown": lambda ev, i=idx: _on_keydown(ev, i),
                "@blur": lambda ev: _touch(ev),
            }
        children.append(create_element("button", option_attrs, str(label)))

    return create_element("div", root_attrs, *children)
