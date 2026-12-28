"""Themed ThemeSwitch component composing the headless ThemeSwitch with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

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
    the themed defaults.

    Args:
        context: Component context carrying the ``mode``,
            ``aria_label``, and ``cls`` props.

    Returns:
        The rendered themed theme switch element.

    Raises:
        LookupError: If no theme manager is provided through DI.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
