"""Headless StatusBox component rendering a collapsible status region."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.elements.types._text import TextElement
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id

__all__ = ["StatusBox", "StatusBoxProps"]


class StatusBoxProps(TypedDict, total=False):
    """Props accepted by the headless ``StatusBox`` component."""

    label: str | SignalBase[str]
    state: Literal["running", "complete", "error"] | SignalBase[str]
    expanded: bool | SignalBase[bool]
    steps: Sequence[str | Mapping[str, Any]] | SignalBase[Any]
    on_toggle: Callable[[bool], None]
    cls: ClassValue
    cls_header: ClassValue
    cls_indicator: ClassValue
    cls_label: ClassValue
    cls_content: ClassValue
    cls_step: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-status-box"
_HEADER_CLASS = "webcompy-headless-status-box-header"
_INDICATOR_CLASS = "webcompy-headless-status-box-indicator"
_LABEL_CLASS = "webcompy-headless-status-box-label"
_CONTENT_CLASS = "webcompy-headless-status-box-content"
_STEP_CLASS = "webcompy-headless-status-box-step"
_VALID_STATES = ("running", "complete", "error")


def _read_value(raw: Any) -> Any:
    """Return the current value of a plain value or signal.

    Args:
        raw: Plain value or ``SignalBase``.

    Returns:
        The unwrapped current value.

    """
    return raw.value if isinstance(raw, SignalBase) else raw


def _safe_type_name(value: Any) -> str:
    """Return a safe type name for a value.

    Args:
        value: Value whose type name is needed.

    Returns:
        The type name, or ``"object"`` when it cannot be read safely.

    """
    try:
        name = type(value).__name__
    except Exception:
        return "object"
    return name if isinstance(name, str) and name else "object"


def _safe_text(value: Any) -> str:
    """Convert a value to text without raising.

    Args:
        value: Value to convert.

    Returns:
        The string or repr of the value, or fallback text when both raise.

    """
    try:
        return str(value)
    except Exception:
        pass
    try:
        return repr(value)
    except Exception:
        return f"[Non-JSON {_safe_type_name(value)}]"


def _read_str(raw: Any) -> str:
    """Read a text prop as a string.

    Args:
        raw: Plain value or signal holding the text.

    Returns:
        The text value, or an empty string when missing.

    """
    value = _read_value(raw)
    if value is None:
        return ""
    return value if isinstance(value, str) else _safe_text(value)


def _step_text(step: Any) -> str:
    """Return display text for one step entry.

    Args:
        step: Step entry as text, a mapping, or another value.

    Returns:
        The step text.

    """
    value = _read_value(step)
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, Mapping):
        for key in ("label", "text", "name", "title", "value", "step"):
            if key in value:
                entry_value = _read_value(value[key])
                if entry_value is None:
                    return ""
                return entry_value if isinstance(entry_value, str) else _safe_text(entry_value)
        return ""
    return _safe_text(value)


def _normalize_steps(raw: Any) -> list[str]:
    """Normalize steps into a list of display strings.

    Args:
        raw: Plain steps sequence or a signal holding steps.

    Returns:
        The normalized step texts in order.

    """
    value = _read_value(raw)
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        return [_step_text(value)]
    try:
        entries = list(value)
    except Exception:
        return []
    return [_step_text(entry) for entry in entries]


@define_component(custom_element_name="headless-status-box")
def StatusBox(context: ComponentContext[StatusBoxProps]) -> Any:
    """Render a collapsible multi-step status region.

    The root carries ``data-state`` and ``data-expanded`` attributes
    and a header button with ``aria-expanded`` and
    ``aria-controls``. The content region is mounted only while
    expanded and holds the step list plus the ``default`` slot.
    Without an explicit ``expanded`` prop the region starts expanded
    unless the initial state is ``"complete"`` and then follows state
    transitions automatically until the user toggles it manually; an
    explicit plain boolean starts with a manual override, and a
    signal ``expanded`` value is bound directly. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the status box props plus
            the ``default`` slot rendered inside the content region.

    Returns:
        The rendered headless status box element.

    Raises:
        ValueError: If the initial ``state`` is not ``"running"``,
            ``"complete"``, or ``"error"``. Invalid reactive state
            updates are ignored and keep the last valid state.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    label_raw: Any = props.get("label", "")
    state_raw: Any = props.get("state", "running")
    steps_raw: Any = props.get("steps", [])
    on_toggle: Callable[[bool], None] | None = props.get("on_toggle")

    initial_value = _read_value(state_raw)
    if initial_value not in _VALID_STATES:
        raise ValueError(f"state must be one of 'running', 'complete', 'error', got {initial_value!r}")
    initial_state = str(initial_value)

    expanded_raw: Any = props.get("expanded", None)
    external_expanded: Any = expanded_raw if isinstance(expanded_raw, SignalBase) else None
    internal_expanded: Signal[bool] | None = None
    manual_override = [False]
    if external_expanded is None:
        if "expanded" in props and expanded_raw is not None:
            internal_expanded = Signal(bool(expanded_raw))
            manual_override[0] = True
        else:
            internal_expanded = Signal(initial_state != "complete")

    def _get_expanded() -> bool:
        """Read the current expanded value.

        Returns:
            Whether the content region is expanded.

        """
        if external_expanded is not None:
            return bool(external_expanded.value)
        if internal_expanded is not None:
            return bool(internal_expanded.value)
        return False

    def _set_expanded(new_value: bool) -> None:
        """Write the expanded value through the bound storage.

        Args:
            new_value: Expanded value to store.

        """
        if external_expanded is not None:
            with contextlib.suppress(Exception):
                external_expanded.value = bool(new_value)
        elif internal_expanded is not None:
            internal_expanded.value = bool(new_value)

    consumers: list[Any] = []
    computeds: list[Any] = []
    previous_state = [initial_state]

    def _on_state_change(new_value: Any) -> None:
        """Apply the automatic expand rule for a state transition.

        Args:
            new_value: New state value reported by the observed signal.

        """
        if new_value not in _VALID_STATES:
            return
        validated = str(new_value)
        previous = previous_state[0]
        previous_state[0] = validated
        if validated == previous:
            return
        if manual_override[0]:
            return
        if validated == "complete":
            _set_expanded(False)
        elif validated in ("error", "running"):
            _set_expanded(True)

    if isinstance(state_raw, SignalBase):
        consumers.append(state_raw.on_after_updating(_on_state_change))

    def _render_state() -> str:
        """Read the state for rendering, keeping the last valid value.

        Returns:
            The current valid state, or the last valid state when a
            reactive update carries an unsupported value.

        """
        current = _read_value(state_raw)
        if current in _VALID_STATES:
            return str(current)
        return previous_state[0]

    state_value = use_computed(_render_state)
    computeds.append(state_value)
    label_value = use_computed(lambda: _read_str(label_raw))
    computeds.append(label_value)
    expanded_flag = use_computed(lambda: _get_expanded())
    computeds.append(expanded_flag)
    expanded_text = use_computed(lambda: "true" if _get_expanded() else "false")
    computeds.append(expanded_text)
    steps_value = use_computed(lambda: _normalize_steps(steps_raw))
    computeds.append(steps_value)

    def _on_destroy() -> None:
        """Destroy signal observers and computeds owned by this component."""
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        for computed in computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)

    _register_before_destroy_chained(_on_destroy)

    trigger_id = component_dom_id("status-box-trigger", context)
    content_id = component_dom_id("status-box-content", context)

    def _on_toggle_click(_event_obj: Any = None) -> None:
        """Toggle the content region manually.

        Args:
            _event_obj: DOM event passed by the click handler.

        """
        del _event_obj
        new_value = not _get_expanded()
        manual_override[0] = True
        _set_expanded(new_value)
        if on_toggle is not None:
            on_toggle(new_value)

    indicator = create_element(
        "span",
        {
            "class": cls_attr(_INDICATOR_CLASS, props.get("cls_indicator", None)),
            "data-state": state_value,
            "aria-hidden": "true",
        },
    )
    label_element = create_element(
        "span",
        {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
        label_value,
    )
    header = create_element(
        "button",
        {
            "id": trigger_id,
            "type": "button",
            "aria-expanded": expanded_text,
            "aria-controls": content_id,
            "class": cls_attr(_HEADER_CLASS, props.get("cls_header", None)),
            event("click"): _on_toggle_click,
        },
        indicator,
        label_element,
    )

    slot_children: list[Any] = []
    default_slot = context.slots("default", fallback=lambda: None)
    if default_slot is not None:
        if isinstance(default_slot, (list, tuple)):
            slot_children.extend(default_slot)
        else:
            slot_children.append(default_slot)

    def _make_step(step_text: str) -> Any:
        """Build one step element.

        Args:
            step_text: Text of the step.

        Returns:
            The rendered step element.

        """
        return create_element(
            "li",
            {"class": cls_attr(_STEP_CLASS, props.get("cls_step", None))},
            TextElement(step_text),
        )

    def _make_content() -> Any:
        """Build the expanded content region.

        Returns:
            The rendered content region element.

        """
        content_children: list[Any] = [
            create_element("ul", {}, repeat(steps_value, _make_step)),
        ]
        content_children.extend(slot_children)
        return create_element(
            "div",
            {
                "id": content_id,
                "role": "region",
                "aria-labelledby": trigger_id,
                "class": cls_attr(_CONTENT_CLASS, props.get("cls_content", None)),
            },
            *content_children,
        )

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-state": state_value,
        "data-expanded": expanded_text,
    }
    return create_element(
        "div",
        root_attrs,
        header,
        switch({"case": expanded_flag, "generator": _make_content}),
    )
