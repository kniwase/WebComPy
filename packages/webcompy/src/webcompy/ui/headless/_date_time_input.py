"""Headless DateTimeInput control binding a native datetime-local input to a Field or string signal."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue
from webcompy.elements._bind import is_bind_target
from webcompy.elements.raw import create_element, noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._date_utils import _is_bad_input
from webcompy.ui.headless._form_utils import (
    ControlState,
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    optional_text_attrs,
)
from webcompy.ui.headless._form_utils import (
    event_value as _event_value,
)
from webcompy.ui.headless._temporal_utils import (
    _bound_datetime,
    _datetime_bound_attr,
    _guarded_clear_parse_error,
    _guarded_set_parse_error,
    _step_attr,
    _try_parse_datetime,
    _validate_datetime_value,
)

__all__ = ["DateTimeInput", "DateTimeInputProps"]


class DateTimeInputProps(TypedDict, total=False):
    """Props accepted by the headless ``DateTimeInput`` component."""

    field: Field[Any]
    value: str | SignalBase[str | None] | None
    on_change: Callable[[str | None], None]
    min: str | SignalBase[str | None] | None
    max: str | SignalBase[str | None] | None
    step: int | float | str | SignalBase[Any] | None
    id: str
    aria_label: str
    name: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_input: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-date-time-input"
_INPUT_CLASS = "webcompy-headless-date-time-input-input"


@define_component(custom_element_name="headless-date-time-input")
def DateTimeInput(context: ComponentContext[DateTimeInputProps]) -> Any:
    """Render a native datetime-local input bound to a naive local ISO datetime string.

    The input binds to either a forms-module ``Field`` (``field``
    prop) or a raw value (``value`` plus optional ``on_change``);
    supplying both is an error. Only strict ASCII naive local ISO
    datetimes within the optional ``min``/``max`` bounds are
    committed, preserving the supplied seconds precision.
    Unparseable or out-of-bounds text leaves the bound value
    unchanged and is retained in the input. Clearing the input
    commits ``None``. In raw mode the invalid state is exposed
    directly via ``data-state="invalid"``; inside a ``FormField`` the
    field-mode invalid state follows the canonical
    touched-and-invalid gating until the input is blurred.

    Args:
        context: Component context carrying the datetime-input props
            plus the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered headless datetime-input element.

    Raises:
        WebComPyException: When both binding modes are supplied,
            ``on_change`` is given without a bound value, or the
            bound value signal is not writable.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    field: Any = props.get("field")
    has_value = "value" in props
    value_raw: Any = props.get("value") if has_value else None
    on_change = props.get("on_change")
    if field is not None and has_value:
        raise WebComPyException("DateTimeInput accepts either 'field' or 'value'/'on_change', not both")
    if on_change is not None and field is None and not has_value:
        raise WebComPyException("DateTimeInput 'on_change' requires a bound 'field' or 'value'")

    external_signal: Any = None
    initial_raw: Any = None
    if field is not None:
        external_signal = field.value
        initial_raw = external_signal.value
    elif has_value:
        if isinstance(value_raw, SignalBase):
            if not is_bind_target(value_raw):
                raise WebComPyException("DateTimeInput 'value' signal must be writable")
            external_signal = value_raw
            initial_raw = value_raw.value
        else:
            initial_raw = value_raw
    validated_initial = _validate_datetime_value(initial_raw)
    if external_signal is not None:
        signal: Any = external_signal
    else:
        signal = Signal(validated_initial)

    disabled_raw: Any = props.get("disabled", False)
    input_ref = DomNodeRef()
    draft_text: Signal[str | None] = Signal(None)
    validated_text: Signal[str] = Signal(validated_initial or "")
    guard_box: list[bool] = [False]
    destroyed_box: list[bool] = [False]
    consumers: list[Any] = []

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _clear_parse_error() -> None:
        _guarded_clear_parse_error(field, guard_box)

    def _set_parse_error(message: str) -> None:
        _guarded_set_parse_error(field, guard_box, message)

    def _apply_valid(value: str | None) -> None:
        if field is not None:
            field.dirty.value = True
            _clear_parse_error()
        validated_text.value = value or ""
        draft_text.value = None
        signal.value = value
        _sync_input_value()
        if on_change is not None:
            on_change(value)

    def _mark_invalid(raw: str) -> None:
        draft_text.value = raw
        if field is not None:
            field.dirty.value = True
            _set_parse_error("Invalid datetime")
        _sync_input_value()

    def _on_input(ev: Any) -> None:
        if _is_disabled():
            return
        raw = _event_value(ev)
        if _is_bad_input(ev):
            _mark_invalid(raw)
            return
        if raw == "":
            _apply_valid(None)
            return
        parsed = _try_parse_datetime(raw)
        if parsed is None:
            _mark_invalid(raw)
            return
        min_value = _bound_datetime(props.get("min"))
        max_value = _bound_datetime(props.get("max"))
        if (min_value is not None and parsed < min_value) or (max_value is not None and parsed > max_value):
            _mark_invalid(raw)
            return
        _apply_valid(raw)

    def _on_blur(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _display() -> str:
        if draft_text.value is not None:
            return draft_text.value
        return validated_text.value or ""

    def _sync_input_value() -> None:
        with contextlib.suppress(Exception):
            input_ref.element.value = _display()

    def _on_external(_value: Any = None) -> None:
        if destroyed_box[0] or external_signal is None:
            return
        try:
            validated = _validate_datetime_value(external_signal.value)
        except (TypeError, ValueError):
            draft_text.value = None
            _clear_parse_error()
            validated_text.value = ""
            _sync_input_value()
            raise
        draft_text.value = None
        _clear_parse_error()
        validated_text.value = validated or ""
        _sync_input_value()

    def _on_parse_error_cleared(_value: Any = None) -> None:
        if destroyed_box[0] or guard_box[0] or field is None:
            return
        if field._parse_error.value is not None:
            return
        if draft_text.value is not None:
            draft_text.value = None
            _sync_input_value()

    def _destroy_consumers() -> None:
        destroyed_box[0] = True
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()

    _register_before_destroy_chained(_destroy_consumers)
    if external_signal is not None:
        consumers.append(external_signal.on_after_updating(_on_external))
    if field is not None:
        consumers.append(field._parse_error.on_after_updating(_on_parse_error_cleared))

    canonical = control_state(field, ctx)
    if field is not None:
        state = canonical
    else:
        state = ControlState(
            data_state=use_computed(lambda: "invalid" if draft_text.value is not None else "valid"),
            aria_invalid=use_computed(lambda: "true" if draft_text.value is not None else False),
            aria_describedby=use_computed(lambda: False),
        )

    base: dict[str, Any] = {
        noderef: input_ref,
        "type": "datetime-local",
        "value": use_computed(_display),
        **optional_text_attrs(props, ("name", "disabled", "required")),
    }
    if isinstance(disabled_raw, SignalBase):
        base["disabled"] = use_computed(lambda: bool(disabled_raw.value))
    for bound_attr in ("min", "max"):
        if bound_attr in props and props.get(bound_attr) is not None:
            base[bound_attr] = _datetime_bound_attr(props[bound_attr])
    if "step" in props and props.get("step") is not None:
        base["step"] = _step_attr(props["step"])
    attrs = compose_attrs(
        base,
        framework_class=_INPUT_CLASS,
        props=props,
        state=state,
        control_id=compose_control_id(props, ctx),
    )
    attrs["class"] = cls_attr(_INPUT_CLASS, props.get("cls_input", None))
    attrs["@input"] = _on_input
    attrs["@blur"] = _on_blur
    input_el = create_element("input", attrs)

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        input_el,
    )
