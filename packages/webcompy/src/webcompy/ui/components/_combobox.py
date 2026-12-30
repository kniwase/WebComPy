"""Themed Combobox component for searchable single and multi-select."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._combobox import Combobox as HeadlessCombobox
from webcompy.ui.headless._combobox import ComboboxProps as HeadlessComboboxProps

__all__ = ["Combobox", "ComboboxOption", "ComboboxProps", "ThemedComboboxProps"]


class ComboboxOption(TypedDict, total=False):
    """Props accepted by one themed ``Combobox`` option entry."""

    value: str
    label: str
    disabled: bool


class ThemedComboboxProps(TypedDict, total=False):
    """Props accepted by the themed ``Combobox`` component."""

    options: Sequence[ComboboxOption | str] | SignalBase[Any]
    value: str | Sequence[str] | SignalBase[Any]
    on_change: Callable[[Any], None]
    multiple: bool | SignalBase[bool]
    search_mode: str | SignalBase[str]
    query: str | SignalBase[str]
    on_search: Callable[[str], None]
    open: bool | SignalBase[bool]
    on_open_change: Callable[[bool], None]
    on_close: Callable[[], None]
    placeholder: str | SignalBase[str]
    empty_text: str | SignalBase[str]
    disabled: bool | SignalBase[bool]
    aria_label: str
    id: str
    placement: str
    align: str
    positioning: str
    transition_name: str | None
    cls: ClassValue
    cls_control: ClassValue
    cls_input: ClassValue
    cls_chips: ClassValue
    cls_chip: ClassValue
    cls_listbox: ClassValue
    cls_option: ClassValue
    cls_empty: ClassValue


ComboboxProps = ThemedComboboxProps

_ROOT_CLASS = "webcompy-combobox"
_CONTROL_CLASS = "webcompy-combobox-control"
_INPUT_CLASS = "webcompy-combobox-input"
_CHIPS_CLASS = "webcompy-combobox-chips"
_CHIP_CLASS = "webcompy-chip webcompy-combobox-chip"
_LISTBOX_CLASS = "webcompy-combobox-listbox"
_OPTION_CLASS = "webcompy-combobox-option"
_EMPTY_CLASS = "webcompy-combobox-empty"


@define_component(custom_element_name="webcompy-combobox")
def Combobox(context: ComponentContext[ThemedComboboxProps]) -> Any:
    """Render a themed combobox composing the headless combobox.

    Search filtering, keyboard navigation, overlay anchoring, and
    chip removal follow the headless component contract, with
    token-based default classes supplied by the themed layer.
    Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the combobox props plus
            the ``cls``, ``cls_control``, ``cls_input``, ``cls_chips``,
            ``cls_chip``, ``cls_listbox``, ``cls_option``, and
            ``cls_empty`` props.

    Returns:
        The rendered themed combobox element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessComboboxProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_control": cls_attr(_CONTROL_CLASS, props.get("cls_control", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
        "cls_chips": cls_attr(_CHIPS_CLASS, props.get("cls_chips", None)),
        "cls_chip": cls_attr(_CHIP_CLASS, props.get("cls_chip", None)),
        "cls_listbox": cls_attr(_LISTBOX_CLASS, props.get("cls_listbox", None)),
        "cls_option": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
        "cls_empty": cls_attr(_EMPTY_CLASS, props.get("cls_empty", None)),
        "transition_name": props.get("transition_name") or "webcompy-combobox",
    }
    if props.get("options") is not None:
        headless_props["options"] = props["options"]
    if props.get("value") is not None:
        headless_props["value"] = props["value"]
    if props.get("on_change") is not None:
        headless_props["on_change"] = props["on_change"]
    if props.get("multiple") is not None:
        headless_props["multiple"] = props["multiple"]
    if props.get("search_mode") is not None:
        headless_props["search_mode"] = props["search_mode"]
    if props.get("query") is not None:
        headless_props["query"] = props["query"]
    if props.get("on_search") is not None:
        headless_props["on_search"] = props["on_search"]
    if props.get("open") is not None:
        headless_props["open"] = props["open"]
    if props.get("on_open_change") is not None:
        headless_props["on_open_change"] = props["on_open_change"]
    if props.get("on_close") is not None:
        headless_props["on_close"] = props["on_close"]
    if props.get("placeholder") is not None:
        headless_props["placeholder"] = props["placeholder"]
    if props.get("empty_text") is not None:
        headless_props["empty_text"] = props["empty_text"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    if props.get("id") is not None:
        headless_props["id"] = props["id"]
    if props.get("placement") is not None:
        headless_props["placement"] = props["placement"]
    if props.get("align") is not None:
        headless_props["align"] = props["align"]
    if props.get("positioning") is not None:
        headless_props["positioning"] = props["positioning"]
    return HeadlessCombobox(headless_props)  # type: ignore[call-arg]
