"""Headless Stepper component rendering ordered step progress."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, repeat
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Stepper", "StepperProps", "StepperStep"]


class StepperStep(TypedDict, total=False):
    """One step entry accepted by the headless ``Stepper`` component."""

    label: str
    description: str
    state: Literal["completed", "active", "upcoming", "error"]
    disabled: bool
    id: str


class StepperProps(TypedDict, total=False):
    """Props accepted by the headless ``Stepper`` component."""

    steps: Sequence[StepperStep] | SignalBase[Any]
    active: int | SignalBase[Any]
    orientation: str
    on_step_click: Callable[[Any], None]
    aria_label: str
    cls: ClassValue
    cls_list: ClassValue
    cls_step: ClassValue
    cls_indicator: ClassValue
    cls_label: ClassValue
    cls_description: ClassValue
    cls_connector: ClassValue


_ROOT_CLASS = "webcompy-headless-stepper"
_LIST_CLASS = "webcompy-headless-stepper-list"
_STEP_CLASS = "webcompy-headless-stepper-step"
_INDICATOR_CLASS = "webcompy-headless-stepper-indicator"
_LABEL_CLASS = "webcompy-headless-stepper-label"
_DESCRIPTION_CLASS = "webcompy-headless-stepper-description"
_CONNECTOR_CLASS = "webcompy-headless-stepper-connector"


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


def _to_int(raw: Any, default: int) -> int:
    """Convert ``raw`` to an integer.

    Args:
        raw: Plain value or ``SignalBase`` holding the number.
        default: Fallback used when conversion fails.

    Returns:
        The integer value.

    """
    value = _unwrap(raw, None)
    if isinstance(value, bool):
        return default
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        try:
            return int(float(value))  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return default


def _normalize_steps(raw: Any, active_index: int) -> list[dict[str, Any]]:
    """Normalize step entries, deriving state from the active index.

    Args:
        raw: Plain sequence, signal holding a sequence, or ``None``.
        active_index: Active step index used for derived states.

    Returns:
        Normalized steps carrying label, description, state, disabled
        flag, index, and total count.

    """
    value = _unwrap(raw, None)
    if value is None or isinstance(value, (str, bytes)):
        return []
    try:
        entries = list(value)
    except TypeError:
        return []
    total = len(entries)
    normalized: list[dict[str, Any]] = []
    for index, entry in enumerate(entries):
        if isinstance(entry, Mapping):
            raw_label = _unwrap(entry.get("label"), None)
            label = "" if raw_label is None else str(raw_label)
            raw_description = _unwrap(entry.get("description"), None)
            description = None if raw_description is None else str(raw_description)
            raw_state = _unwrap(entry.get("state"), None)
            if raw_state is None:
                if index < active_index:
                    state = "completed"
                elif index == active_index:
                    state = "active"
                else:
                    state = "upcoming"
            else:
                state = str(raw_state)
            normalized.append(
                {
                    "label": label,
                    "description": description,
                    "state": state,
                    "disabled": bool(_unwrap(entry.get("disabled", False), False)),
                    "id": entry.get("id"),
                    "index": index,
                    "total": total,
                }
            )
        else:
            if index < active_index:
                state = "completed"
            elif index == active_index:
                state = "active"
            else:
                state = "upcoming"
            normalized.append(
                {
                    "label": str(entry),
                    "description": None,
                    "state": state,
                    "disabled": False,
                    "id": None,
                    "index": index,
                    "total": total,
                }
            )
    return normalized


@define_component(custom_element_name="headless-stepper")
def Stepper(context: ComponentContext[StepperProps]) -> Any:
    """Render ordered step progress.

    Each step carries ``data-state`` reflecting ``completed``,
    ``active``, ``upcoming``, or ``error``; the active step also
    carries ``aria-current="step"``. Disabled steps carry
    ``aria-disabled`` and ``data-disabled`` and never invoke
    ``on_step_click``. Steps render inside an ordered list on a
    root container exposing ``data-orientation``. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the stepper props plus
            the ``cls``, ``cls_list``, ``cls_step``, ``cls_indicator``,
            ``cls_label``, ``cls_description``, and ``cls_connector``
            props.

    Returns:
        The rendered headless stepper element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_step_click = props.get("on_step_click")
    orientation_raw = props.get("orientation", "horizontal")
    aria_label = props.get("aria_label")
    active_raw = props.get("active", 0)

    def _active_index() -> int:
        """Return the current active step index.

        Returns:
            The active index, defaulting to ``0``.

        """
        return _to_int(active_raw, 0)

    def _orientation_value() -> str:
        """Return the current orientation string.

        Returns:
            The orientation value, defaulting to ``"horizontal"``.

        """
        value = _unwrap(orientation_raw, "horizontal")
        return "horizontal" if value is None else str(value)

    def _make_click(step: dict[str, Any]) -> Callable[[Any], None]:
        """Build a click handler for one step.

        Args:
            step: Normalized step mapping.

        Returns:
            The click handler, which returns early when disabled.

        """
        index = int(step.get("index", 0))
        disabled = bool(step.get("disabled", False))

        def _handler(_event_obj: Any = None) -> None:
            """Invoke ``on_step_click`` for an enabled step.

            Args:
                _event_obj: DOM click event.

            """
            if disabled:
                return
            if callable(on_step_click):
                on_step_click(index)

        return _handler

    def _content_children(step: dict[str, Any]) -> list[Any]:
        """Build indicator, label, and description elements for a step.

        Args:
            step: Normalized step mapping.

        Returns:
            The step content elements.

        """
        index = int(step.get("index", 0))
        children: list[Any] = [
            create_element(
                "span",
                {"class": cls_attr(_INDICATOR_CLASS, props.get("cls_indicator", None))},
                str(index + 1),
            ),
            create_element(
                "span",
                {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
                str(step.get("label") or ""),
            ),
        ]
        description = step.get("description")
        if description is not None:
            children.append(
                create_element(
                    "span",
                    {"class": cls_attr(_DESCRIPTION_CLASS, props.get("cls_description", None))},
                    str(description),
                )
            )
        return children

    def _make_step(step: dict[str, Any]) -> Any:
        """Build one step list item for a normalized step.

        Args:
            step: Normalized step mapping.

        Returns:
            The rendered step element.

        """
        index = int(step.get("index", 0))
        total = int(step.get("total", 0))
        state = str(step.get("state") or "upcoming")
        disabled = bool(step.get("disabled", False))

        step_attrs: dict[str, Any] = {
            "data-state": state,
            "class": cls_attr(_STEP_CLASS, props.get("cls_step", None)),
            event("click"): _make_click(step),
        }
        if state == "active":
            step_attrs["aria-current"] = "step"
        if disabled:
            step_attrs["aria-disabled"] = "true"
            step_attrs["data-disabled"] = "true"

        children: list[Any] = []
        if on_step_click is not None:
            button_attrs: dict[str, Any] = {
                "type": "button",
            }
            if disabled:
                button_attrs["disabled"] = True
                button_attrs["aria-disabled"] = "true"
            children.append(create_element("button", button_attrs, *_content_children(step)))
        else:
            children.append(create_element("span", {}, *_content_children(step)))
        if index < total - 1:
            children.append(
                create_element(
                    "span",
                    {
                        "aria-hidden": "true",
                        "class": cls_attr(_CONNECTOR_CLASS, props.get("cls_connector", None)),
                    },
                )
            )
        return create_element("li", step_attrs, *children)

    steps_computed = use_computed(lambda: _normalize_steps(props.get("steps"), _active_index()))
    root_attrs: dict[str, Any] = {
        "data-orientation": use_computed(_orientation_value),
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
    }
    if aria_label is not None:
        root_attrs["aria-label"] = use_computed(lambda: str(_unwrap(aria_label, "") or ""))
        root_attrs["role"] = "group"
    list_el = create_element(
        "ol",
        {"class": cls_attr(_LIST_CLASS, props.get("cls_list", None))},
        repeat(steps_computed, _make_step),
    )
    return create_element("div", root_attrs, list_el)
