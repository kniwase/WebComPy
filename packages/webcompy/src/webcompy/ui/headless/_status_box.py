"""Headless StatusBox component rendering a collapsible status region."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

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


@define_component(custom_element_name="headless-status-box")
def StatusBox(context: ComponentContext[StatusBoxProps]) -> Any:
    """Render a collapsible multi-step status region.

    Args:
        context: Component context carrying the status box props.

    Returns:
        The rendered headless status box element.

    Raises:
        NotImplementedError: Always, because this is a stub.

    """
    del context
    raise NotImplementedError("stub")
