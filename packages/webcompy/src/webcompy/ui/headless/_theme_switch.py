"""Headless ThemeSwitch component updating the provided theme state."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.composables._theme import use_theme

__all__ = ["ThemeSwitch", "ThemeSwitchProps"]


class ThemeSwitchProps(TypedDict, total=False):
    """Props accepted by the headless ``ThemeSwitch`` component."""

    mode: Literal["toggle", "cycle"]
    aria_label: str
    cls: ClassValue


_MODES = ("toggle", "cycle")

_FRAMEWORK_CLASS = "webcompy-headless-theme-switch"


@define_component(custom_element_name="headless-theme-switch")
def ThemeSwitch(context: ComponentContext[ThemeSwitchProps]) -> Any:
    """Render a control that updates the DI-provided theme state.

    The ``mode`` prop (``toggle`` or ``cycle``; default ``toggle``)
    selects how activation advances the theme provided through
    dependency injection: ``toggle`` switches between light and
    dark, while ``cycle`` advances through every available theme.
    The reactive theme value is exposed via ``data-state`` and the
    ``mode`` via ``data-mode``. The ``aria_label`` prop supplies the
    accessible name for the control when provided. The control
    requires a theme manager provided through dependency injection
    and raises ``LookupError`` when none is provided. The
    ``default`` slot supplies any control content.

    Args:
        context: Component context carrying the ``mode``,
            ``aria_label``, and ``cls`` props plus the ``default``
            slot.

    Returns:
        The rendered headless theme switch element.

    Raises:
        ValueError: If ``mode`` is not a supported value.
        LookupError: If no ``ThemeManager`` is provided in the active DI scope.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    mode = props.get("mode", "toggle")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of 'toggle', 'cycle', got {mode!r}")
    try:
        signal, controller = use_theme()
    except LookupError:
        raise
    aria_label = props.get("aria_label")

    def _handle_click(_event_obj: Any = None) -> None:
        if mode == "cycle":
            controller.cycle()
        else:
            controller.toggle()

    attrs: dict[str, Any] = {
        "type": "button",
        "data-state": use_computed(lambda: str(signal.value)),
        "data-mode": mode,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{mode}", props.get("cls", None)),
        event("click"): _handle_click,
    }
    if aria_label:
        attrs["aria-label"] = aria_label
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("button", attrs, *children)
