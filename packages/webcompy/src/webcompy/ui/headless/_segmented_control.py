"""Headless SegmentedControl implementing a single-selection radiogroup."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    resolve_bind_target,
)

__all__ = ["SegmentedControl", "SegmentedControlProps", "SegmentedOption"]


class SegmentedOption(TypedDict, total=False):
    """One option entry for the headless ``SegmentedControl`` component."""

    value: str
    label: str
    disabled: bool


class SegmentedControlProps(TypedDict, total=False):
    """Props accepted by the headless ``SegmentedControl`` component."""

    field: Field[Any]
    value: str | SignalBase[Any]
    on_change: Callable[[Any], None]
    options: Sequence[SegmentedOption]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_option: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-segmented-control"
_OPTION_CLASS = "webcompy-headless-segmented-control-option"


@define_component(custom_element_name="headless-segmented-control")
def SegmentedControl(context: ComponentContext[SegmentedControlProps]) -> Any:
    """Render a ``radiogroup`` of ``radio`` options with keyboard support.

    Options render inside a ``role="radiogroup"`` container as
    ``role="radio"`` items carrying ``aria-checked``. The selection
    binds to either a forms-module ``Field`` (``field`` prop) or a raw
    value (``value`` plus optional ``on_change``); supplying both is an
    error. ``ArrowRight`` and ``ArrowLeft`` move across enabled options
    with wrapping, and ``Home`` and ``End`` move to the first and last
    enabled options.

    Args:
        context: Component context carrying the segmented-control props
            plus the ``cls`` and ``cls_option`` props.

    Returns:
        The rendered headless segmented-control element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.
        ValueError: When ``options`` is empty.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    options: list[Any] = list(props.get("options") or [])
    if not options:
        raise ValueError("options must be a non-empty sequence")

    ctx = form_field_context()
    bind = resolve_bind_target(props, "SegmentedControl")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("SegmentedControl 'on_change' requires a bound 'field' or 'value'")

    disabled_raw = props.get("disabled", False)

    def _global_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _option_value(index: int) -> Any:
        return options[index].get("value", "")

    def _option_disabled(index: int) -> bool:
        if _global_disabled():
            return True
        return bool(options[index].get("disabled", False))

    def _enabled_indices() -> list[int]:
        return [i for i in range(len(options)) if not _option_disabled(i)]

    effective_signal: Any = bind.signal
    if effective_signal is None:
        first_value = _option_value(0)
        effective_signal = use_state(lambda v=first_value: v)

    def _selected_index() -> int | None:
        current = effective_signal.value if hasattr(effective_signal, "value") else None
        for i in range(len(options)):
            if _option_value(i) == current:
                return i
        return None

    def _tabbable_index() -> int:
        selected = _selected_index()
        if selected is not None:
            return selected
        enabled = _enabled_indices()
        return enabled[0] if enabled else 0

    def _select_value(value: Any) -> None:
        if bind.field is not None:
            bind.field.dirty.value = True
            with contextlib.suppress(Exception):
                bind.field._clear_parse_error()
        with contextlib.suppress(Exception):
            effective_signal.value = value
        if on_change is not None:
            on_change(value)

    def _touch(_ev: Any = None) -> None:
        if bind.field is not None:
            bind.field.touched.value = True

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

    def _on_click(index: int) -> None:
        if _option_disabled(index):
            return
        _select_value(_option_value(index))

    def _on_keydown(ev: Any, pressed_index: int) -> None:
        key = ev.get("key") if isinstance(ev, dict) else getattr(ev, "key", None)
        if key not in ("ArrowRight", "ArrowLeft", "Home", "End"):
            return
        enabled = _enabled_indices()
        if not enabled:
            return
        selected = _selected_index()
        current = selected if selected is not None else pressed_index
        if key == "Home":
            nxt = enabled[0]
        elif key == "End":
            nxt = enabled[-1]
        elif key == "ArrowRight":
            nxt = enabled[0]
            for cand in enabled:
                if cand > current:
                    nxt = cand
                    break
        else:
            nxt = enabled[-1]
            for cand in reversed(enabled):
                if cand < current:
                    nxt = cand
                    break
        _select_value(_option_value(nxt))
        _focus_option(ev, nxt)
        target_ev = ev
        if hasattr(target_ev, "preventDefault"):
            with contextlib.suppress(Exception):
                target_ev.preventDefault()

    state = control_state(bind.field, ctx)
    root_attrs = compose_attrs(
        {"role": "radiogroup"},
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
        label = option.get("label") or opt_value
        is_opt_disabled = bool(option.get("disabled", False))

        def _checked(v: Any = opt_value) -> str:
            current = effective_signal.value
            return "true" if current == v else "false"

        def _tabindex(i: int = idx) -> str:
            return "0" if _tabbable_index() == i else "-1"

        def _disabled_attr(dis: bool = is_opt_disabled) -> bool:
            return bool(dis or _global_disabled())

        def _aria_disabled(dis: bool = is_opt_disabled) -> Any:
            return "true" if (dis or _global_disabled()) else False

        option_attrs: dict[str, Any] = {
            "type": "button",
            "role": "radio",
            "aria-checked": use_computed(_checked),
            "aria-disabled": use_computed(_aria_disabled),
            "disabled": use_computed(_disabled_attr),
            "tabindex": use_computed(_tabindex),
            "class": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
            "@click": lambda ev, i=idx: _on_click(i),
            "@keydown": lambda ev, i=idx: _on_keydown(ev, i),
            "@blur": lambda ev: _touch(ev),
        }
        children.append(create_element("button", option_attrs, str(label)))

    return create_element("div", root_attrs, *children)
