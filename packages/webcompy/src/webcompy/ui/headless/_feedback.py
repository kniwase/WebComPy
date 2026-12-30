"""Headless Feedback component for thumbs, faces, and stars ratings."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements._bind import is_bind_target
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
)

__all__ = ["Feedback", "FeedbackProps"]


class FeedbackProps(TypedDict, total=False):
    """Props accepted by the headless ``Feedback`` component."""

    field: Field[Any]
    value: int | SignalBase[int | None] | None
    on_change: Callable[[int | None], None]
    variant: Literal["thumbs", "faces", "stars"]
    clearable: bool
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_option: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-feedback"
_OPTION_CLASS = "webcompy-headless-feedback-option"

_VARIANT_OPTIONS: dict[str, tuple[tuple[int, str, str], ...]] = {
    "thumbs": (
        (0, "👎", "Thumbs down"),
        (1, "👍", "Thumbs up"),
    ),
    "faces": (
        (0, "😞", "Very dissatisfied"),
        (1, "🙁", "Dissatisfied"),
        (2, "😐", "Neutral"),
        (3, "🙂", "Satisfied"),
        (4, "😄", "Very satisfied"),
    ),
    "stars": (
        (1, "★", "1 star"),
        (2, "★", "2 stars"),
        (3, "★", "3 stars"),
        (4, "★", "4 stars"),
        (5, "★", "5 stars"),
    ),
}


@define_component(custom_element_name="headless-feedback")
def Feedback(context: ComponentContext[FeedbackProps]) -> Any:
    """Render a headless feedback rating control.

    The control renders a ``radiogroup`` of ``radio`` options for the
    selected ``variant``: ``"thumbs"`` (the default; ``0`` for down and
    ``1`` for up), ``"faces"`` (``0..4``), or ``"stars"`` (``1..5``).
    The rating binds to either a forms-module ``Field`` (``field``
    prop) or a raw value (``value`` plus optional ``on_change``);
    supplying both is an error, and an explicit ``value=None`` stays
    bound. Re-activating the selected option clears to ``None`` when
    ``clearable`` is true (the default) and retains the value when it
    is false. ``ArrowRight`` and ``ArrowLeft`` wrap the selection and
    focus, and ``Home`` and ``End`` jump to the first and last options;
    ``Space`` and ``Enter`` activation is left to the native button
    click synthesis. When ``disabled`` is true, every option button is
    disabled and ignores clicks and keys. ``required`` maps to
    ``aria-required`` on the group container.

    Args:
        context: Component context carrying the feedback props plus
            the ``cls`` and ``cls_option`` props.

    Returns:
        The rendered headless feedback element.

    Raises:
        WebComPyException: When both binding modes are supplied,
            ``on_change`` is given without a bound value, or the
            bound value signal is not writable.
        ValueError: When ``variant`` is not a supported value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    field: Any = props.get("field")
    has_value = "value" in props
    value_raw: Any = props.get("value") if has_value else None
    on_change = props.get("on_change")
    if field is not None and has_value:
        raise WebComPyException("Feedback accepts either 'field' or 'value'/'on_change', not both")
    if on_change is not None and field is None and not has_value:
        raise WebComPyException("Feedback 'on_change' requires a bound 'field' or 'value'")

    variant = props.get("variant", "thumbs")
    if variant not in _VARIANT_OPTIONS:
        raise ValueError(f"unsupported variant {variant!r}")
    options = _VARIANT_OPTIONS[variant]
    clearable_raw: Any = props.get("clearable", True)
    clearable = True if clearable_raw is None else bool(clearable_raw)
    required_raw: Any = props.get("required", False)

    external_signal: Any = None
    initial_raw: Any = None
    if field is not None:
        external_signal = field.value
        initial_raw = external_signal.value
    elif has_value:
        if isinstance(value_raw, SignalBase):
            if not is_bind_target(value_raw):
                raise WebComPyException("Feedback 'value' signal must be writable")
            external_signal = value_raw
            initial_raw = value_raw.value
        else:
            initial_raw = value_raw

    if external_signal is not None:
        effective_signal: Any = external_signal
    else:
        effective_signal = Signal(initial_raw)

    disabled_raw: Any = props.get("disabled", False)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _is_required() -> bool:
        if isinstance(required_raw, SignalBase):
            return bool(required_raw.value)
        return bool(required_raw)

    def _option_value(index: int) -> int:
        return options[index][0]

    def _enabled_indices() -> list[int]:
        if _is_disabled():
            return []
        return list(range(len(options)))

    def _matches_rating(current: Any, option_value: int) -> bool:
        return current is not None and not isinstance(current, bool) and current == option_value

    def _selected_index() -> int | None:
        current = effective_signal.value
        for i in range(len(options)):
            if _matches_rating(current, _option_value(i)):
                return i
        return None

    def _tabbable_index() -> int:
        selected = _selected_index()
        if selected is not None and not _is_disabled():
            return selected
        enabled = _enabled_indices()
        return enabled[0] if enabled else 0

    def _clear_parse_error() -> None:
        if field is not None:
            with contextlib.suppress(Exception):
                field._clear_parse_error()

    def _select_value(value: int | None) -> None:
        if field is not None:
            field.dirty.value = True
            _clear_parse_error()
        effective_signal.value = value
        if on_change is not None:
            on_change(value)

    def _activate(index: int) -> None:
        if _is_disabled():
            return
        if clearable and _selected_index() == index:
            _select_value(None)
        else:
            _select_value(_option_value(index))

    def _touch(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _collect_radios(root: Any) -> list[Any]:
        found: list[Any] = []
        stack = [root]
        while stack:
            node = stack.pop()
            try:
                if node.getAttribute("role") == "radio":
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
            radiogroup = None
            while node is not None:
                try:
                    if node.getAttribute("role") == "radiogroup":
                        radiogroup = node
                        break
                    node = node.parentNode
                except Exception:
                    break
            if radiogroup is None:
                if target is not None:
                    with contextlib.suppress(Exception):
                        target.focus()
                return
            radios = _collect_radios(radiogroup)
            if 0 <= index < len(radios):
                radios[index].focus()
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
        _activate(index)

    def _on_keydown(ev: Any, pressed_index: int) -> None:
        key = ev.get("key") if isinstance(ev, dict) else getattr(ev, "key", None)
        if key not in ("ArrowRight", "ArrowLeft", "Home", "End"):
            return
        enabled = _enabled_indices()
        if not enabled:
            return
        selected = _selected_index()
        current = selected if selected is not None else pressed_index
        nxt = _next_index(enabled, current, key)
        _select_value(_option_value(nxt))
        _focus_option(ev, nxt)
        _prevent_default(ev)

    state = control_state(field, ctx)
    base_attrs: dict[str, Any] = {
        "role": "radiogroup",
        "aria-required": use_computed(lambda: "true" if _is_required() else False),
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
    for idx in range(len(options)):
        opt_value, opt_label, opt_aria_label = options[idx]

        def _checked(v: Any = opt_value) -> str:
            return "true" if _matches_rating(effective_signal.value, v) else "false"

        def _tabindex(i: int = idx) -> str:
            return "0" if _tabbable_index() == i else "-1"

        def _disabled_attr() -> bool:
            return bool(_is_disabled())

        def _aria_disabled_attr() -> Any:
            return "true" if _is_disabled() else False

        option_attrs: dict[str, Any] = {
            "type": "button",
            "role": "radio",
            "aria-checked": use_computed(_checked),
            "aria-label": opt_aria_label,
            "aria-disabled": use_computed(_aria_disabled_attr),
            "disabled": use_computed(_disabled_attr),
            "tabindex": use_computed(_tabindex),
            "class": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
            "@click": lambda ev, i=idx: _on_click(i),
            "@keydown": lambda ev, i=idx: _on_keydown(ev, i),
            "@blur": lambda ev: _touch(ev),
        }
        children.append(create_element("button", option_attrs, str(opt_label)))

    return create_element("div", root_attrs, *children)
