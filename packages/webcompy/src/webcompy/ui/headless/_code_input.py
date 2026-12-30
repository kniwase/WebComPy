"""Headless CodeInput component rendering a monospace code editor."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["CodeInput", "CodeInputProps"]


class CodeInputProps(TypedDict, total=False):
    """Props accepted by the headless ``CodeInput`` component."""

    value: str | SignalBase[Any]
    on_change: Callable[[str], None]
    language: str
    indent: str
    line_numbers: bool
    rows: int
    placeholder: str
    readonly: bool | SignalBase[bool]
    disabled: bool | SignalBase[bool]
    id: str
    name: str
    aria_label: str
    cls: ClassValue
    cls_gutter: ClassValue
    cls_line_number: ClassValue
    cls_textarea: ClassValue
    cls_language: ClassValue


_ROOT_CLASS = "webcompy-headless-code-input"
_GUTTER_CLASS = "webcompy-headless-code-input-gutter"
_LINE_NUMBER_CLASS = "webcompy-headless-code-input-line-number"
_TEXTAREA_CLASS = "webcompy-headless-code-input-textarea"
_LANGUAGE_CLASS = "webcompy-headless-code-input-language"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _read_text(raw: Any, default: str = "") -> str:
    """Read a text prop as a display string.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.
        default: Text used when the unwrapped value is ``None``.

    Returns:
        The text string.

    """
    value = _unwrap(raw, None)
    return default if value is None else str(value)


def _read_bool(raw: Any) -> bool:
    """Read a boolean prop, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` holding the flag.

    Returns:
        The truthiness of the unwrapped value.

    """
    return bool(_unwrap(raw, False))


@define_component(custom_element_name="headless-code-input")
def CodeInput(context: ComponentContext[CodeInputProps]) -> Any:
    """Render a monospace code editor with optional line numbers.

    The editor renders a textarea with spellcheck disabled, an
    optional line-number gutter counting lines from the current
    value, and an optional language badge. Tab inserts the
    configured indent at the selection unless Escape armed focus
    escape, the control is disabled, or it is readonly, in which
    case Tab moves focus out without inserting. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the code input props plus
            the ``cls``, ``cls_gutter``, ``cls_line_number``,
            ``cls_textarea``, and ``cls_language`` props.

    Returns:
        The rendered headless code input element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_change = props.get("on_change")
    value_raw = props.get("value")
    external_value: Any = value_raw if isinstance(value_raw, SignalBase) else None
    internal_value: Any = None
    if external_value is None:
        initial_value = "" if value_raw is None else str(_unwrap(value_raw, ""))
        internal_value = use_state("code-input-value", lambda value=initial_value: value)

    language_raw = props.get("language")
    indent_raw = props.get("indent", "  ")
    line_numbers_raw = props.get("line_numbers", True)
    rows_raw = props.get("rows", 6)
    disabled_raw = props.get("disabled", False)
    readonly_raw = props.get("readonly", False)
    escape_armed: list[bool] = [False]

    def _current_value() -> str:
        """Return the current editor text.

        Returns:
            The current text value.

        """
        if external_value is not None:
            raw = external_value.value
        elif internal_value is not None:
            raw = internal_value.value
        else:
            raw = value_raw
        return "" if raw is None else str(raw)

    def _write_value(new_value: str) -> None:
        """Store ``new_value`` and invoke ``on_change``.

        Args:
            new_value: Text to store and report.

        """
        if external_value is not None:
            with contextlib.suppress(Exception):
                external_value.value = new_value
        elif internal_value is not None:
            internal_value.value = new_value
        if callable(on_change):
            on_change(new_value)

    def _is_disabled() -> bool:
        """Return whether the editor is disabled.

        Returns:
            The effective disabled flag.

        """
        return _read_bool(disabled_raw)

    def _is_readonly() -> bool:
        """Return whether the editor is readonly.

        Returns:
            The effective readonly flag.

        """
        return _read_bool(readonly_raw)

    def _language_value() -> str | None:
        """Return the current language metadata.

        Returns:
            The language string, or ``None`` when not provided.

        """
        value = _unwrap(language_raw, None)
        return None if value is None else str(value)

    def _target_of(event_obj: Any) -> Any:
        """Return the event target element.

        Args:
            event_obj: DOM event or mapping carrying a target.

        Returns:
            The target element, or ``None`` when absent.

        """
        target = getattr(event_obj, "target", None)
        if target is None and isinstance(event_obj, dict):
            target = event_obj.get("target")
        return target

    def _prevent(event_obj: Any) -> None:
        """Prevent the default action of ``event_obj`` when supported.

        Args:
            event_obj: DOM event or mapping to prevent.

        """
        fn = getattr(event_obj, "preventDefault", None)
        if callable(fn):
            with contextlib.suppress(Exception):
                fn()

    def _line_count() -> int:
        """Return the number of lines in the current text.

        Returns:
            The line count, where empty text counts as one line.

        """
        return len(_current_value().replace("\r\n", "\n").split("\n"))

    def _line_numbers_flag() -> bool:
        """Return whether the line-number gutter is shown.

        Returns:
            The effective line numbers flag.

        """
        value = _unwrap(line_numbers_raw, True)
        return True if value is None else bool(value)

    def _rows_value() -> int:
        """Return the textarea row count.

        Returns:
            The row count, defaulting to ``6``.

        """
        value = _unwrap(rows_raw, 6)
        try:
            return int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return 6

    def _on_input(event_obj: Any) -> None:
        """Sync the editor value from a textarea input event.

        Args:
            event_obj: DOM input event.

        """
        target = _target_of(event_obj)
        raw_value = getattr(target, "value", None) if target is not None else None
        new_value = "" if raw_value is None else str(raw_value)
        _write_value(new_value)

    def _on_blur(_event_obj: Any = None) -> None:
        """Reset the escape-armed flag on blur.

        Args:
            _event_obj: DOM blur event.

        """
        escape_armed[0] = False

    def _on_keydown(event_obj: Any) -> None:
        """Handle Escape-arming and Tab indentation for the editor.

        Args:
            event_obj: DOM keyboard event.

        """
        key = getattr(event_obj, "key", None)
        if key is None and isinstance(event_obj, dict):
            key = event_obj.get("key")
        if key == "Escape":
            escape_armed[0] = True
            return
        if key == "Tab":
            if escape_armed[0] or _is_disabled() or _is_readonly():
                escape_armed[0] = False
                return
            escape_armed[0] = False
            _prevent(event_obj)
            target = _target_of(event_obj)
            text = _current_value()
            indent = _read_text(indent_raw, "  ")
            start_raw = getattr(target, "selectionStart", None) if target is not None else None
            end_raw = getattr(target, "selectionEnd", None) if target is not None else None
            try:
                start = len(text) if start_raw is None else int(start_raw)
            except (TypeError, ValueError, OverflowError):
                start = len(text)
            try:
                end = len(text) if end_raw is None else int(end_raw)
            except (TypeError, ValueError, OverflowError):
                end = len(text)
            start = max(0, min(len(text), start))
            end = max(start, min(len(text), end))
            new_value = text[:start] + indent + text[end:]
            caret = start + len(indent)
            _write_value(new_value)
            if target is not None:
                with contextlib.suppress(Exception):
                    target.value = new_value
                with contextlib.suppress(Exception):
                    target.selectionStart = caret
                with contextlib.suppress(Exception):
                    target.selectionEnd = caret
            return
        escape_armed[0] = False

    def _make_line_number(number: int) -> Any:
        """Build one gutter line-number element.

        Args:
            number: One-based line number to display.

        Returns:
            The rendered line-number element.

        """
        return create_element(
            "span",
            {"class": cls_attr(_LINE_NUMBER_CLASS, props.get("cls_line_number", None))},
            str(number),
        )

    def _make_gutter() -> Any:
        """Build the line-number gutter element.

        Returns:
            The rendered gutter element.

        """
        lines = use_computed(lambda: list(range(1, _line_count() + 1)))
        return create_element(
            "div",
            {
                "aria-hidden": "true",
                "class": cls_attr(_GUTTER_CLASS, props.get("cls_gutter", None)),
            },
            repeat(lines, _make_line_number),
        )

    def _make_language() -> Any:
        """Build the language badge element.

        Returns:
            The rendered language badge element, or ``None``.

        """
        language = _language_value()
        if language is None:
            return None
        return create_element(
            "span",
            {"class": cls_attr(_LANGUAGE_CLASS, props.get("cls_language", None))},
            language,
        )

    def _placeholder_value() -> str:
        """Return the current placeholder text.

        Returns:
            The placeholder string.

        """
        return _read_text(props.get("placeholder"))

    def _aria_label_value() -> str:
        """Return the current textarea aria-label text.

        Returns:
            The aria-label string.

        """
        return _read_text(props.get("aria_label"))

    language_case = use_computed(lambda: _language_value() is not None)
    line_numbers_case = use_computed(_line_numbers_flag)

    textarea_attrs: dict[str, Any] = {
        "spellcheck": "false",
        "autocapitalize": "off",
        "autocomplete": "off",
        "class": cls_attr(_TEXTAREA_CLASS, props.get("cls_textarea", None)),
        "style": "font-family: monospace;",
        "rows": use_computed(_rows_value),
        event("input"): _on_input,
        event("keydown"): _on_keydown,
        event("blur"): _on_blur,
    }
    if isinstance(disabled_raw, SignalBase):
        textarea_attrs["disabled"] = use_computed(_is_disabled)
    elif bool(disabled_raw):
        textarea_attrs["disabled"] = True
    if isinstance(readonly_raw, SignalBase):
        textarea_attrs["readonly"] = use_computed(_is_readonly)
    elif bool(readonly_raw):
        textarea_attrs["readonly"] = True
    if props.get("id") is not None:
        textarea_attrs["id"] = _read_text(props.get("id"))
    if props.get("name") is not None:
        textarea_attrs["name"] = _read_text(props.get("name"))
    if props.get("placeholder") is not None:
        textarea_attrs["placeholder"] = use_computed(_placeholder_value)
    if props.get("aria_label") is not None:
        textarea_attrs["aria-label"] = use_computed(_aria_label_value)
    language_for_attr = _language_value()
    if language_for_attr is not None:
        textarea_attrs["data-language"] = use_computed(lambda: _language_value() or False)

    textarea_el = create_element("textarea", textarea_attrs, use_computed(_current_value))

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
    }
    if language_for_attr is not None:
        root_attrs["data-language"] = use_computed(lambda: _language_value() or False)

    return create_element(
        "div",
        root_attrs,
        switch({"case": line_numbers_case, "generator": _make_gutter}),
        switch({"case": language_case, "generator": _make_language}),
        textarea_el,
    )
