"""Themed CodeInput component rendering a monospace code editor."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._code_input import CodeInput as HeadlessCodeInput
from webcompy.ui.headless._code_input import CodeInputProps as HeadlessCodeInputProps

__all__ = ["CodeInput", "CodeInputProps", "ThemedCodeInputProps"]


class ThemedCodeInputProps(TypedDict, total=False):
    """Props accepted by the themed ``CodeInput`` component."""

    value: str | SignalBase[Any]
    on_change: Callable[[str], None]
    language: str
    indent: str
    line_numbers: bool
    readonly: bool | SignalBase[bool]
    rows: int
    placeholder: str
    disabled: bool | SignalBase[bool]
    id: str
    name: str
    aria_label: str
    cls: ClassValue
    cls_gutter: ClassValue
    cls_line_number: ClassValue
    cls_textarea: ClassValue
    cls_language: ClassValue


CodeInputProps = ThemedCodeInputProps

_ROOT_CLASS = "webcompy-code-input"
_GUTTER_CLASS = "webcompy-code-input-gutter"
_LINE_NUMBER_CLASS = "webcompy-code-input-line-number"
_TEXTAREA_CLASS = "webcompy-code-input-textarea"
_LANGUAGE_CLASS = "webcompy-code-input-language"


@define_component(custom_element_name="webcompy-code-input")
def CodeInput(context: ComponentContext[ThemedCodeInputProps]) -> Any:
    """Render a themed monospace editor composing the headless code input.

    Line-number gutter counts, Tab indentation, and Escape focus
    escape follow the headless component contract, with
    token-based default classes supplied by the themed layer.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the code input props plus
            the ``cls``, ``cls_gutter``, ``cls_line_number``,
            ``cls_textarea``, and ``cls_language`` props.

    Returns:
        The rendered themed code input element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessCodeInputProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_gutter": cls_attr(_GUTTER_CLASS, props.get("cls_gutter", None)),
        "cls_line_number": cls_attr(_LINE_NUMBER_CLASS, props.get("cls_line_number", None)),
        "cls_textarea": cls_attr(_TEXTAREA_CLASS, props.get("cls_textarea", None)),
        "cls_language": cls_attr(_LANGUAGE_CLASS, props.get("cls_language", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]
    if props.get("on_change") is not None:
        headless_props["on_change"] = props["on_change"]
    if props.get("language") is not None:
        headless_props["language"] = props["language"]
    if props.get("indent") is not None:
        headless_props["indent"] = props["indent"]
    if props.get("line_numbers") is not None:
        headless_props["line_numbers"] = props["line_numbers"]
    if props.get("readonly") is not None:
        headless_props["readonly"] = props["readonly"]
    if props.get("rows") is not None:
        headless_props["rows"] = props["rows"]
    if props.get("placeholder") is not None:
        headless_props["placeholder"] = props["placeholder"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("id") is not None:
        headless_props["id"] = props["id"]
    if props.get("name") is not None:
        headless_props["name"] = props["name"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    return HeadlessCodeInput(headless_props)  # type: ignore[call-arg]
