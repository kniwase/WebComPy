"""Themed Markdown component rendering Markdown strings with prose styling."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._markdown import Markdown as HeadlessMarkdown
from webcompy.ui.headless._markdown import MarkdownProps as HeadlessMarkdownProps

__all__ = ["Markdown", "MarkdownProps", "ThemedMarkdownProps"]


class ThemedMarkdownProps(TypedDict, total=False):
    """Props accepted by the themed ``Markdown`` component."""

    content: str | SignalBase[str] | None
    heading_ids: bool
    code_blocks: bool
    copyable_code_blocks: bool
    cls: ClassValue


MarkdownProps = ThemedMarkdownProps


@define_component(custom_element_name="webcompy-markdown")
def Markdown(context: ComponentContext[ThemedMarkdownProps | str | SignalBase[str] | None]) -> Any:
    """Render themed pre-sanitized Markdown strings.

    Composes the headless ``Markdown`` component with the
    ``webcompy-markdown`` and ``prose`` classes placed before any
    user ``cls`` value. Content is accepted as a props mapping, a
    direct string, or a signal or computed following the headless
    contract. The prose stylesheet is linked automatically by default
    via ``WebComPyAppConfig.use_prose_style``. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the Markdown props or a
            direct content value.

    Returns:
        The rendered themed Markdown element.

    """
    raw_props: Any = context.props
    if isinstance(raw_props, Mapping):
        reject_legacy_class_props(raw_props)
        headless_props: HeadlessMarkdownProps = {
            "cls": cls_attr("webcompy-markdown prose", raw_props.get("cls", None)),
        }
        if "content" in raw_props:
            headless_props["content"] = raw_props["content"]
        if "heading_ids" in raw_props:
            headless_props["heading_ids"] = raw_props["heading_ids"]
        if "code_blocks" in raw_props:
            headless_props["code_blocks"] = raw_props["code_blocks"]
        if "copyable_code_blocks" in raw_props:
            headless_props["copyable_code_blocks"] = raw_props["copyable_code_blocks"]
        return HeadlessMarkdown(headless_props)
    direct_props: HeadlessMarkdownProps = {
        "cls": cls_attr("webcompy-markdown prose", None),
        "content": raw_props,
    }
    return HeadlessMarkdown(direct_props)
