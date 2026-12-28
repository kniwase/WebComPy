"""Headless ButtonGroup component grouping related buttons."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["ButtonGroup", "ButtonGroupProps"]


class ButtonGroupProps(TypedDict, total=False):
    """Props accepted by the headless ``ButtonGroup`` component."""

    aria_label: str
    cls: ClassValue


@define_component(custom_element_name="headless-button-group")
def ButtonGroup(context: ComponentContext[ButtonGroupProps]) -> Any:
    """Render a group wrapping related buttons.

    The ``aria_label`` prop supplies the accessible name for the
    group, and the ``default`` slot supplies the grouped buttons.

    Args:
        context: Component context carrying the ``aria_label`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered headless button group element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
