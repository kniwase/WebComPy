"""Headless ThemeSwitch component updating the provided theme state."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["ThemeSwitch", "ThemeSwitchProps"]


class ThemeSwitchProps(TypedDict, total=False):
    """Props accepted by the headless ``ThemeSwitch`` component."""

    mode: Literal["toggle", "cycle"]
    aria_label: str
    cls: ClassValue


@define_component(custom_element_name="headless-theme-switch")
def ThemeSwitch(context: ComponentContext[ThemeSwitchProps]) -> Any:
    """Render a control that updates the DI-provided theme state.

    The ``mode`` prop (``toggle`` or ``cycle``) selects how activation
    advances the theme provided through dependency injection. The
    ``aria_label`` prop supplies the accessible name for the control.

    Args:
        context: Component context carrying the ``mode``,
            ``aria_label``, and ``cls`` props.

    Returns:
        The rendered headless theme switch element.

    Raises:
        LookupError: If no theme manager is provided through DI.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
