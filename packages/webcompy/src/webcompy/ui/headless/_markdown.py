"""Headless Markdown component rendering pre-sanitized Markdown strings."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

__all__ = ["Markdown", "MarkdownProps"]


class MarkdownProps(TypedDict, total=False):
    """Props accepted by the headless ``Markdown`` component."""

    content: str | SignalBase[str]
    heading_ids: bool
    code_blocks: bool
    copyable_code_blocks: bool
    cls: ClassValue


@define_component(custom_element_name="headless-markdown")
def Markdown(context: ComponentContext[MarkdownProps | str | SignalBase[str] | None]) -> Any:
    """Render a pre-sanitized Markdown string reactively.

    Args:
        context: Component context carrying the Markdown props or a
            direct content value.

    Returns:
        The rendered headless Markdown element.

    Raises:
        NotImplementedError: Always, because rendering is not yet implemented.

    """
    raise NotImplementedError("stub")
