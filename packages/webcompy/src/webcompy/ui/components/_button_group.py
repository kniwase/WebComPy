"""Themed ButtonGroup component composing the headless ButtonGroup with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["ButtonGroup", "ButtonGroupProps", "ThemedButtonGroupProps"]


class ThemedButtonGroupProps(TypedDict, total=False):
    """Props accepted by the themed ``ButtonGroup`` component."""

    aria_label: str
    cls: ClassValue


ButtonGroupProps = ThemedButtonGroupProps


@define_component(custom_element_name="webcompy-button-group")
def ButtonGroup(context: ComponentContext[ThemedButtonGroupProps]) -> Any:
    """Render a themed group wrapping related buttons.

    Composes the headless ``ButtonGroup`` with the default
    ``webcompy-button-group`` class. User classes are appended after
    the themed defaults. The ``default`` slot supplies the grouped
    buttons.

    Args:
        context: Component context carrying the ``aria_label`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered themed button group element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
