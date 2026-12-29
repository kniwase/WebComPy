"""Themed Markdown component rendering Markdown strings with prose styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

__all__ = ["Markdown", "MarkdownProps", "ThemedMarkdownProps"]


class ThemedMarkdownProps(TypedDict, total=False):
    """Props accepted by the themed ``Markdown`` component."""

    content: str | SignalBase[str]
    heading_ids: bool
    code_blocks: bool
    copyable_code_blocks: bool
    cls: ClassValue


MarkdownProps = ThemedMarkdownProps


@define_component(custom_element_name="webcompy-markdown")
def Markdown(context: ComponentContext[ThemedMarkdownProps | str | SignalBase[str] | None]) -> Any:
    """Render a themed pre-sanitized Markdown string reactively.

    Args:
        context: Component context carrying the Markdown props or a
            direct content value.

    Returns:
        The rendered themed Markdown element.

    Raises:
        NotImplementedError: Always, because rendering is not yet implemented.

    """
    raise NotImplementedError("stub")
