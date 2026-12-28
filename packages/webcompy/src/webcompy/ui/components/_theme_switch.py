"""Themed ThemeSwitch component composing the headless ThemeSwitch with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._theme_switch import _MODES
from webcompy.ui.headless._theme_switch import ThemeSwitch as HeadlessThemeSwitch
from webcompy.ui.headless._theme_switch import ThemeSwitchProps as HeadlessThemeSwitchProps

__all__ = ["ThemeSwitch", "ThemeSwitchProps", "ThemedThemeSwitchProps"]


class ThemedThemeSwitchProps(TypedDict, total=False):
    """Props accepted by the themed ``ThemeSwitch`` component."""

    mode: Literal["toggle", "cycle"]
    aria_label: str
    cls: ClassValue


ThemeSwitchProps = ThemedThemeSwitchProps


@define_component(custom_element_name="webcompy-theme-switch")
def ThemeSwitch(context: ComponentContext[ThemedThemeSwitchProps]) -> Any:
    """Render a themed control that updates the DI-provided theme state.

    Composes the headless ``ThemeSwitch`` with the default
    ``webcompy-theme-switch`` class. User classes are appended after
    the themed defaults. The ``mode`` prop (``toggle`` or ``cycle``;
    default ``toggle``) selects how activation advances the theme,
    and the ``aria_label`` prop supplies the accessible name for the
    control when provided. When rendered without a theme manager
    provided through dependency injection, the composed headless
    ``ThemeSwitch`` raises ``LookupError``. The ``default`` slot
    supplies any control content.

    Args:
        context: Component context carrying the ``mode``,
            ``aria_label``, and ``cls`` props plus the ``default``
            slot.

    Returns:
        The rendered themed theme switch element.

    Raises:
        ValueError: If ``mode`` is not a supported value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    mode = props.get("mode", "toggle")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of 'toggle', 'cycle', got {mode!r}")
    headless_props: HeadlessThemeSwitchProps = {
        "mode": mode,
        "cls": cls_attr(f"webcompy-theme-switch webcompy-theme-switch--{mode}", props.get("cls", None)),
    }
    if (aria_label := props.get("aria_label")) is not None:
        headless_props["aria_label"] = aria_label
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessThemeSwitch(headless_props, slots=slots)
