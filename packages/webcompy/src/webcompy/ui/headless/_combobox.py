"""Headless Combobox component for searchable single and multi-select."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, Teleport, Transition, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._chip import Chip as HeadlessChip
from webcompy.ui.headless._overlay_utils import _resolve_port, overlay_dom_id, setup_overlay_anchor

__all__ = ["Combobox", "ComboboxOption", "ComboboxProps"]


class ComboboxOption(TypedDict, total=False):
    """Props accepted by one headless ``Combobox`` option entry."""

    value: str
    label: str
    disabled: bool


class ComboboxProps(TypedDict, total=False):
    """Props accepted by the headless ``Combobox`` component."""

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


_ROOT_CLASS = "webcompy-headless-combobox"
_CONTROL_CLASS = "webcompy-headless-combobox-control"
_INPUT_CLASS = "webcompy-headless-combobox-input"
_CHIPS_CLASS = "webcompy-headless-combobox-chips"
_CHIP_CLASS = "webcompy-headless-combobox-chip"
_LISTBOX_CLASS = "webcompy-headless-combobox-listbox"
_OPTION_CLASS = "webcompy-headless-combobox-option"
_EMPTY_CLASS = "webcompy-headless-combobox-empty"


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


def _normalize_option(item: Any) -> dict[str, Any]:
    """Normalize one option entry to a value/label/disabled mapping.

    Args:
        item: A ``ComboboxOption`` mapping, plain string, or scalar.

    Returns:
        The normalized option mapping.

    """
    if isinstance(item, dict):
        raw_value = item.get("value")
        if raw_value is None:
            raw_value = item.get("label", "")
        value = str(raw_value)
        raw_label = item.get("label")
        label = value if raw_label is None else str(raw_label)
        return {"value": value, "label": label, "disabled": bool(item.get("disabled", False))}
    value = str(item)
    return {"value": value, "label": value, "disabled": False}


@define_component(custom_element_name="headless-combobox")
def Combobox(context: ComponentContext[ComboboxProps]) -> Any:
    """Render a searchable single or multi-select combobox control.

    The input carries ``role="combobox"`` and the options render
    through ``Teleport`` to ``body`` wrapped in a ``Transition`` as a
    ``role="listbox"`` anchored to the input by default. Typing
    filters options case-insensitively in ``client`` search mode or
    reports the query through ``on_search`` leaving the options
    unfiltered in ``external`` mode. Arrow keys, Home, and End move
    the active option, Enter selects it, and Escape closes the
    listbox. Selecting in single mode sets the value, displays the
    selected option label in the input, and closes (reverting
    uncommitted typing on close or blur when no external ``query`` is
    supplied); in multiple mode selected values render as removable
    chips and toggling keeps the listbox open. While open,
    capture-phase outside-click and Escape listeners plus anchor
    scroll/resize listeners are registered and removed on close or
    destroy.

    Args:
        context: Component context carrying the combobox props plus
            the ``cls``, ``cls_control``, ``cls_input``, ``cls_chips``,
            ``cls_chip``, ``cls_listbox``, ``cls_option``, and
            ``cls_empty`` props.

    Returns:
        The rendered headless combobox element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_change = props.get("on_change")
    on_search = props.get("on_search")
    on_open_change = props.get("on_open_change")
    on_close = props.get("on_close")
    placement = props.get("placement", "bottom")
    align = props.get("align", "start")
    positioning = props.get("positioning", "anchor")
    transition_name = props.get("transition_name")
    multiple_raw = props.get("multiple", False)
    disabled_raw = props.get("disabled", False)
    placeholder_raw = props.get("placeholder")
    empty_raw = props.get("empty_text", "No results")
    aria_label = props.get("aria_label")
    user_id = props.get("id")
    input_id = user_id if isinstance(user_id, str) and user_id else overlay_dom_id("combobox-input", context)
    listbox_id = overlay_dom_id("combobox-listbox", context)

    open_raw = props.get("open")
    external_open: Any = open_raw if isinstance(open_raw, SignalBase) else None
    internal_open: Any = None
    if external_open is None and open_raw is None:
        internal_open = use_state("combobox-open", lambda: False)

    def _is_open() -> bool:
        if external_open is not None:
            return bool(external_open.value)
        if internal_open is not None:
            return bool(internal_open.value)
        return bool(open_raw)

    open_computed = use_computed(lambda: _is_open())

    value_raw = props.get("value")
    external_value: Any = value_raw if isinstance(value_raw, SignalBase) else None
    internal_value: Any = None
    if external_value is None:
        internal_value = use_state(lambda: list(value_raw) if isinstance(value_raw, (list, tuple)) else value_raw)

    query_raw = props.get("query")
    external_query: Any = query_raw if isinstance(query_raw, SignalBase) else None
    has_external_query = external_query is not None or query_raw is not None
    internal_query: Any = None
    if external_query is None:
        initial_query = "" if query_raw is None else str(query_raw)
        internal_query = use_state("combobox-query", lambda: initial_query)

    is_typing = use_state("combobox-typing", lambda: False)
    active_index = use_state("combobox-active-index", lambda: -1)

    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None
    try:
        setup_host = inject(HOST_PORT_KEY, default=None)
    except Exception:
        setup_host = None

    def _get_dom() -> Any:
        return _resolve_port(DOM_PORT_KEY, setup_dom)

    def _get_host() -> Any:
        return _resolve_port(HOST_PORT_KEY, setup_host)

    destroyed: list[bool] = [False]
    close_in_flight: list[bool] = [False]
    root_ref: list[Any] = [None]
    control_ref: list[Any] = [None]
    input_ref: list[Any] = [None]
    listbox_ref: list[Any] = [None]
    cleanups: list[Callable[[], None]] = []

    def _is_disabled() -> bool:
        return _read_bool(disabled_raw)

    def _is_multiple() -> bool:
        return _read_bool(multiple_raw)

    def _current_value_raw() -> Any:
        if external_value is not None:
            return external_value.value
        if internal_value is not None:
            return internal_value.value
        return value_raw

    def _current_values() -> list[str]:
        raw = _current_value_raw()
        if raw is None:
            return []
        if isinstance(raw, (list, tuple, set)):
            return [str(item) for item in raw]
        text = str(raw)
        return [text] if text else []

    def _current_query() -> str:
        if external_query is not None:
            value = external_query.value
            return "" if value is None else str(value)
        if internal_query is not None:
            value = internal_query.value
            return "" if value is None else str(value)
        return ""

    def _selected_label() -> str:
        raw = _current_value_raw()
        if raw is None or isinstance(raw, (list, tuple, set)):
            return ""
        target = str(raw)
        if not target:
            return ""
        for option in _all_options():
            if option["value"] == target:
                return str(option["label"])
        return target

    def _display_value() -> str:
        if _is_multiple() or has_external_query or bool(is_typing.value):
            return _current_query()
        return _selected_label()

    def _sync_input_dom_value(text: str) -> None:
        if destroyed[0]:
            return
        node: Any = None
        dom = _get_dom()
        if dom is not None:
            with contextlib.suppress(Exception):
                node = dom.get_element_by_id(input_id)
        if node is None:
            node = _resolve_ref(input_ref[0])
        if node is not None:
            with contextlib.suppress(Exception):
                node.value = text

    def _reset_single_typing() -> None:
        if _is_multiple() or has_external_query:
            return
        if bool(is_typing.value):
            is_typing.value = False
        if internal_query is not None and str(internal_query.value or "") != "":
            internal_query.value = ""
        _sync_input_dom_value(_display_value())

    def _search_mode() -> str:
        value = _unwrap(props.get("search_mode"), "client")
        return str(value) if value else "client"

    def _all_options() -> list[dict[str, Any]]:
        raw = props.get("options")
        value = raw.value if isinstance(raw, SignalBase) else raw
        if value is None:
            return []
        return [_normalize_option(item) for item in value]

    def _compute_filtered() -> list[tuple[int, dict[str, Any]]]:
        options = _all_options()
        if _search_mode() != "external":
            query = _current_query().lower()
            if query:
                options = [
                    option for option in options if query in option["label"].lower() or query in option["value"].lower()
                ]
        return list(enumerate(options))

    filtered_computed = use_computed(_compute_filtered)

    def _filtered() -> list[tuple[int, dict[str, Any]]]:
        return list(filtered_computed.value)

    def _active_position() -> int:
        options = _filtered()
        index = int(active_index.value)
        if index < 0 or index >= len(options):
            return -1
        if bool(options[index][1].get("disabled", False)):
            return -1
        return index

    def _active_descendant() -> Any:
        if not _is_open():
            return False
        index = _active_position()
        if index < 0:
            return False
        return f"{listbox_id}-opt-{index}"

    def _is_selected(option_value: str) -> bool:
        if _is_multiple():
            return option_value in _current_values()
        raw = _current_value_raw()
        if raw is None:
            return False
        if isinstance(raw, (list, tuple, set)):
            return option_value in [str(item) for item in raw]
        return str(raw) == option_value

    def _write_open(value: bool) -> None:
        if internal_open is not None:
            internal_open.value = bool(value)
        elif external_open is not None:
            with contextlib.suppress(Exception):
                external_open.value = bool(value)

    def _request_close() -> None:
        if destroyed[0] or not _is_open() or close_in_flight[0]:
            return
        close_in_flight[0] = True
        try:
            has_callback = on_close is not None or on_open_change is not None
            if on_close is not None:
                on_close()
            if on_open_change is not None:
                on_open_change(False)
            if not has_callback:
                _write_open(False)
            elif internal_open is not None:
                internal_open.value = False
            if not _is_open():
                _reset_single_typing()
        finally:
            close_in_flight[0] = False

    def _request_open() -> None:
        if destroyed[0] or _is_open():
            return
        close_in_flight[0] = False
        if on_open_change is not None:
            on_open_change(True)
            if internal_open is not None:
                internal_open.value = True
        else:
            _write_open(True)

    def _commit_value(new_value: Any) -> None:
        if external_value is not None:
            with contextlib.suppress(Exception):
                external_value.value = new_value
        elif internal_value is not None:
            internal_value.value = new_value
        if callable(on_change):
            on_change(new_value)

    def _select_option(option: dict[str, Any]) -> None:
        if destroyed[0] or _is_disabled() or bool(option.get("disabled", False)):
            return
        option_value = str(option["value"])
        if _is_multiple():
            values = _current_values()
            if option_value in values:
                new_value = [value for value in values if value != option_value]
            else:
                new_value = [*values, option_value]
            _commit_value(new_value)
        else:
            _commit_value(option_value)
            _reset_single_typing()
            _request_close()

    def _remove_value(option_value: str) -> None:
        if destroyed[0] or _is_disabled():
            return
        _commit_value([value for value in _current_values() if value != option_value])

    def _prevent(event_obj: Any) -> None:
        prevent = getattr(event_obj, "preventDefault", None)
        if callable(prevent):
            with contextlib.suppress(Exception):
                prevent()

    def _move_active(direction: int) -> None:
        options = _filtered()
        enabled = [index for index, option in options if not bool(option.get("disabled", False))]
        if not enabled:
            active_index.value = -1
            return
        raw_current = int(active_index.value)
        current = raw_current if 0 <= raw_current < len(options) else -1
        if direction > 0:
            following = [index for index in enabled if index > current]
            active_index.value = following[0] if following else enabled[0]
        else:
            preceding = [index for index in reversed(enabled) if index < current]
            active_index.value = preceding[0] if preceding else enabled[-1]

    def _on_input(event_obj: Any) -> None:
        if destroyed[0] or _is_disabled():
            return
        target = getattr(event_obj, "target", None)
        if target is None and isinstance(event_obj, dict):
            target = event_obj.get("target")
        text = str(getattr(target, "value", "") or "") if target is not None else ""
        if not _is_multiple() and not has_external_query:
            is_typing.value = True
        if external_query is not None:
            with contextlib.suppress(Exception):
                external_query.value = text
        elif internal_query is not None:
            internal_query.value = text
        active_index.value = -1
        if _search_mode() == "external" and callable(on_search):
            on_search(text)

    def _on_input_blur(event_obj: Any = None) -> None:
        if destroyed[0]:
            return
        related = (
            event_obj.get("relatedTarget") if isinstance(event_obj, dict) else getattr(event_obj, "relatedTarget", None)
        )
        if related is not None:
            listbox_el = None
            dom = _get_dom()
            if dom is not None:
                with contextlib.suppress(Exception):
                    listbox_el = dom.get_element_by_id(listbox_id)
            if listbox_el is None:
                listbox_el = _resolve_ref(listbox_ref[0])
            if listbox_el is not None and _node_contains(listbox_el, related, ancestor_id=listbox_id):
                return
        _reset_single_typing()

    def _on_input_click(_event_obj: Any) -> None:
        if destroyed[0] or _is_disabled():
            return
        _request_open()

    def _on_input_keydown(event_obj: Any) -> None:
        if destroyed[0] or _is_disabled():
            return
        key = getattr(event_obj, "key", None)
        if key is None and isinstance(event_obj, dict):
            key = event_obj.get("key")
        if key == "ArrowDown":
            _request_open()
            _move_active(1)
            _prevent(event_obj)
        elif key == "ArrowUp":
            _request_open()
            _move_active(-1)
            _prevent(event_obj)
        elif key == "Home":
            _request_open()
            options = _filtered()
            enabled = [index for index, option in options if not bool(option.get("disabled", False))]
            active_index.value = enabled[0] if enabled else -1
            _prevent(event_obj)
        elif key == "End":
            _request_open()
            options = _filtered()
            enabled = [index for index, option in options if not bool(option.get("disabled", False))]
            active_index.value = enabled[-1] if enabled else -1
            _prevent(event_obj)
        elif key == "Enter":
            if not _is_open():
                return
            index = _active_position()
            if index >= 0:
                _prevent(event_obj)
                _select_option(_filtered()[index][1])
        elif key == "Escape":
            if _is_open():
                _prevent(event_obj)
                _request_close()

    def _clear() -> None:
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    def _node_contains(ancestor: Any, target: Any, *, ancestor_id: str | None = None) -> bool:
        contains = getattr(ancestor, "contains", None)
        if callable(contains):
            try:
                if bool(contains(target)):
                    return True
            except Exception:
                pass
        node: Any = target
        visited: set[int] = set()
        while node is not None:
            if id(node) in visited:
                break
            visited.add(id(node))
            if node is ancestor:
                return True
            try:
                if node == ancestor:
                    return True
            except Exception:
                pass
            if ancestor_id is not None:
                get_attr = getattr(node, "getAttribute", None)
                if callable(get_attr):
                    try:
                        if get_attr("id") == ancestor_id:
                            return True
                    except Exception:
                        pass
            try:
                node = node.parentNode
            except Exception:
                return False
        return False

    def _resolve_ref(ref: Any) -> Any:
        if ref is None:
            return None
        getter = getattr(ref, "_get_node", None)
        if callable(getter):
            try:
                node = getter()
            except Exception:
                node = None
            if node is not None:
                return node
        return ref

    def _setup_listeners() -> None:
        _clear()
        if destroyed[0] or not _is_open():
            return
        dom = _get_dom()
        if dom is None:
            return

        def _outside(event_obj: Any) -> None:
            if destroyed[0] or not _is_open():
                return
            target = getattr(event_obj, "target", None)
            if target is None and isinstance(event_obj, dict):
                target = event_obj.get("target")
            if target is None:
                return
            try:
                target_id_attr = getattr(target, "getAttribute", lambda _name: None)("id")
                if target_id_attr in (input_id, listbox_id):
                    return
            except Exception:
                pass
            candidates: list[tuple[Any, str | None]] = []
            input_el = None
            listbox_el = None
            try:
                input_el = dom.get_element_by_id(input_id)
            except Exception:
                input_el = None
            try:
                listbox_el = dom.get_element_by_id(listbox_id)
            except Exception:
                listbox_el = None
            if input_el is None:
                input_el = _resolve_ref(input_ref[0])
            if listbox_el is None:
                listbox_el = _resolve_ref(listbox_ref[0])
            if input_el is not None:
                candidates.append((input_el, input_id))
            if listbox_el is not None:
                candidates.append((listbox_el, listbox_id))
            for ref in (root_ref[0], control_ref[0]):
                resolved = _resolve_ref(ref)
                if resolved is not None:
                    candidates.append((resolved, None))
            for ancestor, ancestor_id in candidates:
                if _node_contains(ancestor, target, ancestor_id=ancestor_id):
                    return
            _request_close()

        cleanups.append(dom.add_document_event_listener("click", _outside, capture=True))

        def _esc(event_obj: Any) -> None:
            if destroyed[0] or not _is_open():
                return
            key = getattr(event_obj, "key", None)
            if key is None and isinstance(event_obj, dict):
                key = event_obj.get("key")
            if key == "Escape":
                _request_close()
                try:
                    target_el = dom.get_element_by_id(input_id)
                    if target_el is None:
                        target_el = _resolve_ref(input_ref[0])
                    if target_el is not None and hasattr(target_el, "focus"):
                        target_el.focus()
                except Exception:
                    pass

        cleanups.append(dom.add_document_event_listener("keydown", _esc))
        cleanups.append(
            setup_overlay_anchor(
                trigger_id=input_id,
                target_id=listbox_id,
                placement=placement,
                align=align,
                positioning=positioning,
                is_open=_is_open,
                get_trigger=lambda: _resolve_ref(input_ref[0]),
                get_target=lambda: _resolve_ref(listbox_ref[0]),
                is_destroyed=lambda: destroyed[0],
                dom=setup_dom,
                host=setup_host,
            )
        )

    def _on_open_reactive(new_val: bool) -> None:
        if new_val:
            close_in_flight[0] = False
            _setup_listeners()
        else:
            _clear()
            _reset_single_typing()

    display_value_computed = use_computed(_display_value)
    display_value_consumer = display_value_computed.on_after_updating(_sync_input_dom_value)

    open_consumer = open_computed.on_after_updating(_on_open_reactive)
    if _is_open():
        host = _get_host()
        if host is not None:

            def _deferred() -> None:
                if destroyed[0] or not _is_open():
                    return
                _setup_listeners()

            with contextlib.suppress(Exception):
                host.schedule_macro_task(_deferred)

    def _on_destroy_combobox() -> None:
        destroyed[0] = True
        with contextlib.suppress(Exception):
            consumer_destroy(display_value_consumer)
        with contextlib.suppress(Exception):
            consumer_destroy(display_value_computed)
        with contextlib.suppress(Exception):
            consumer_destroy(open_consumer)
        with contextlib.suppress(Exception):
            consumer_destroy(open_computed)
        _clear()

    _register_before_destroy_chained(_on_destroy_combobox)

    def _compute_selected_options() -> list[dict[str, Any]]:
        by_value = {option["value"]: option for option in _all_options()}
        return [by_value[value] for value in _current_values() if value in by_value]

    selected_computed = use_computed(_compute_selected_options)
    multiple_computed = use_computed(lambda: _is_multiple())

    def _make_chip(option: dict[str, Any]) -> Any:
        option_value = str(option["value"])

        def _on_remove(_event_obj: Any = None, value: str = option_value) -> None:
            _remove_value(value)

        chip_disabled: Any = True if bool(option.get("disabled", False)) else disabled_raw
        return HeadlessChip(
            {
                "label": str(option["label"]),
                "removable": True,
                "on_remove": _on_remove,
                "disabled": chip_disabled,
                "cls": cls_attr(_CHIP_CLASS, props.get("cls_chip", None)),
            }
        )  # type: ignore[call-arg]

    def _make_chips() -> Any:
        return create_element(
            "div",
            {"class": cls_attr(_CHIPS_CLASS, props.get("cls_chips", None))},
            repeat(selected_computed, _make_chip),
        )

    chips_node = switch({"case": multiple_computed, "generator": _make_chips})

    input_attrs: dict[str, Any] = {
        "id": input_id,
        "type": "text",
        "role": "combobox",
        "aria-autocomplete": "list",
        "class": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
        "value": display_value_computed,
        "aria-expanded": use_computed(lambda: "true" if bool(open_computed.value) else "false"),
        "aria-controls": use_computed(lambda: listbox_id if bool(open_computed.value) else False),
        "aria-activedescendant": use_computed(lambda: _active_descendant()),
        event("click"): _on_input_click,
        event("input"): _on_input,
        event("keydown"): _on_input_keydown,
        event("blur"): _on_input_blur,
    }
    if placeholder_raw is not None:
        input_attrs["placeholder"] = use_computed(lambda: _read_text(placeholder_raw))
    if aria_label is not None:
        input_attrs["aria-label"] = use_computed(lambda: _read_text(aria_label))
    if isinstance(disabled_raw, SignalBase):
        input_attrs["disabled"] = use_computed(lambda: _is_disabled())
    elif _is_disabled():
        input_attrs["disabled"] = True
    input_el = create_element("input", input_attrs)
    input_ref[0] = input_el

    def _make_option(item: tuple[int, dict[str, Any]]) -> Any:
        index, option = item
        option_value = str(option["value"])

        def _aria_selected() -> str:
            return "true" if _is_selected(option_value) else "false"

        def _data_active() -> str:
            return "true" if _active_position() == index else "false"

        option_attrs: dict[str, Any] = {
            "id": f"{listbox_id}-opt-{index}",
            "role": "option",
            "aria-selected": use_computed(_aria_selected),
            "aria-disabled": "true" if bool(option.get("disabled", False)) else "false",
            "data-active": use_computed(_data_active),
            "class": cls_attr(_OPTION_CLASS, props.get("cls_option", None)),
            event("click"): lambda _ev, opt=option: _select_option(opt),
        }
        return create_element("li", option_attrs, str(option["label"]))

    def _make_empty() -> Any:
        return create_element(
            "li",
            {"class": cls_attr(_EMPTY_CLASS, props.get("cls_empty", None))},
            use_computed(lambda: _read_text(empty_raw, "No results") or "No results"),
        )

    has_no_options = use_computed(lambda: len(filtered_computed.value) == 0)

    def _build_listbox() -> Any:
        listbox_attrs: dict[str, Any] = {
            "id": listbox_id,
            "role": "listbox",
            "data-state": "open" if bool(open_computed.value) else "closed",
            "data-placement": placement,
            "data-align": align,
            "class": cls_attr(_LISTBOX_CLASS, props.get("cls_listbox", None)),
            event("mousedown"): _prevent,
        }
        el = create_element(
            "ul",
            listbox_attrs,
            switch({"case": has_no_options, "generator": _make_empty}),
            repeat(filtered_computed, _make_option),
        )
        listbox_ref[0] = el
        return el

    def _child_gen() -> Any:
        if not bool(open_computed.value):
            return None
        return _build_listbox()

    teleported_panel: Any = Transition(
        {"name": transition_name or "webcompy-headless-combobox", "duration": 0},
        _child_gen,
    )
    teleported: Any = Teleport({"to": "body"}, teleported_panel)

    control_el = create_element(
        "div",
        {"class": cls_attr(_CONTROL_CLASS, props.get("cls_control", None))},
        chips_node,
        input_el,
    )
    control_ref[0] = control_el

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
    }
    root_el = create_element("div", root_attrs, control_el, teleported)
    root_ref[0] = root_el
    return root_el
