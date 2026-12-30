"""Headless MenuButton component with a Teleported menu."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, NotRequired, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, Teleport, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id
from webcompy.ui.headless._overlay_utils import setup_overlay_anchor

__all__ = ["MenuButton", "MenuButtonProps", "MenuItem"]


class MenuItem(TypedDict, total=True):
    """One selectable entry in a ``MenuButton`` menu.

    Attributes:
        label: Visible menu item label.
        on_select: Callback invoked once when the item is activated.
        disabled: Whether this item is disabled.

    """

    label: str
    on_select: Callable[[], Any]
    disabled: NotRequired[bool]


class MenuButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``MenuButton`` component."""

    label: str
    items: Sequence[MenuItem]
    placement: Literal["top", "bottom", "left", "right"]
    align: Literal["start", "end"]
    positioning: Literal["anchor", "none"]
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    cls: ClassValue
    cls_trigger: ClassValue
    cls_menu: ClassValue
    cls_item: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-menu-button"
_TRIGGER_CLASS = "webcompy-headless-menu-button-trigger"
_MENU_CLASS = "webcompy-headless-menu-button-menu"
_ITEM_CLASS = "webcompy-headless-menu-button-item"


@define_component(custom_element_name="headless-menu-button")
def MenuButton(context: ComponentContext[MenuButtonProps]) -> Any:
    """Render a headless menu button with an anchored menu.

    The trigger is a ``button`` with ``aria-haspopup="menu"``; the
    ``trigger`` slot overrides the ``label`` prop as its content, and
    omitting both renders an empty trigger button. While open, the
    ``role="menu"`` listing renders instantly through ``Teleport`` to
    ``body``, anchored to the trigger unless ``positioning`` is
    ``"none"``. Activating an enabled item refocuses the trigger,
    closes the menu, and then invokes the item callback once. Escape
    closes and refocuses only while open, a capture-phase outside
    click closes, and a reactive ``disabled`` transition to true
    closes without moving focus.

    Args:
        context: Component context carrying the menu button props plus
            the ``trigger`` slot.

    Returns:
        The rendered headless menu button element.

    Raises:
        TypeError: When ``items`` is not a sequence of mappings (or
            is a bare string or binary value), or when an entry is
            not a mapping.
        ValueError: When an entry is missing a string ``label`` or a
            callable ``on_select``, or when ``placement``, ``align``,
            or ``positioning`` is not a supported value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    items_raw: Any = props.get("items", None)
    items_list: list[Mapping[str, Any]] = []
    if items_raw is None:
        items_list = []
    elif isinstance(items_raw, (str, bytes, bytearray, memoryview)) or not isinstance(items_raw, Sequence):
        raise TypeError("MenuButton 'items' must be a sequence of menu item mappings")
    else:
        for entry in items_raw:
            if not isinstance(entry, Mapping):
                raise TypeError("MenuButton 'items' entries must be mappings")
            if "label" not in entry or not isinstance(entry.get("label"), str):
                raise ValueError("MenuButton 'items' entries require a string 'label'")
            if "on_select" not in entry or not callable(entry.get("on_select")):
                raise ValueError("MenuButton 'items' entries require a callable 'on_select'")
            items_list.append(entry)
    placement = props.get("placement", "bottom")
    if placement not in ("top", "bottom", "left", "right"):
        raise ValueError(f"unsupported MenuButton placement {placement!r}")
    align = props.get("align", "start")
    if align not in ("start", "end"):
        raise ValueError(f"unsupported MenuButton align {align!r}")
    positioning = props.get("positioning", "anchor")
    if positioning not in ("anchor", "none"):
        raise ValueError(f"unsupported MenuButton positioning {positioning!r}")

    try:
        setup_host = inject(HOST_PORT_KEY, default=None)
    except Exception:
        setup_host = None
    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None

    def _get_host() -> Any:
        if setup_host is not None:
            return setup_host
        try:
            return inject(HOST_PORT_KEY, default=None)
        except Exception:
            return None

    def _get_dom() -> Any:
        if setup_dom is not None:
            return setup_dom
        try:
            return inject(DOM_PORT_KEY, default=None)
        except Exception:
            return None

    label_raw: Any = props.get("label")
    aria_label = props.get("aria_label")
    disabled_raw: Any = props.get("disabled", False)
    cls_value = props.get("cls", None)
    cls_trigger_value = props.get("cls_trigger", None)
    cls_menu_value = props.get("cls_menu", None)
    cls_item_value = props.get("cls_item", None)

    explicit_id: Any = props.get("id")
    if explicit_id:
        trigger_id = str(explicit_id)
        menu_id = f"{trigger_id}-menu"
    else:
        trigger_id = component_dom_id("menu-button-trigger", context)
        menu_id = component_dom_id("menu-button-menu", context)

    open_signal = use_state(lambda: False)
    open_computed = use_computed(lambda: bool(open_signal.value))

    def _is_open() -> bool:
        return bool(open_signal.value)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _item_disabled(item: Mapping[str, Any]) -> bool:
        return bool(item.get("disabled", False))

    destroyed: list[bool] = [False]
    cleanups: list[Callable[[], None]] = []
    trigger_ref: list[Any] = [None]
    menu_ref: list[Any] = [None]

    def _clear() -> None:
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    def _dom_node_of(virtual: Any) -> Any:
        if virtual is None:
            return None
        getter = getattr(virtual, "_get_node", None)
        if callable(getter):
            try:
                return getter()
            except Exception:
                return None
        return virtual

    def _node_contains(ancestor: Any, target: Any, ancestor_id: str | None = None) -> bool:
        if ancestor is None or target is None:
            return False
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

    def _focus_trigger() -> None:
        dom = _get_dom()
        trig: Any = None
        if dom is not None:
            try:
                trig = dom.get_element_by_id(trigger_id)
            except Exception:
                trig = None
        if trig is None:
            trig = _dom_node_of(trigger_ref[0])
        if trig is not None:
            focus_fn = getattr(trig, "focus", None)
            if callable(focus_fn):
                with contextlib.suppress(Exception):
                    focus_fn()

    def _close() -> None:
        open_signal.value = False

    def _open() -> None:
        if destroyed[0] or _is_disabled() or not items_list:
            return
        open_signal.value = True

    def _toggle() -> None:
        if _is_open():
            _close()
        else:
            _open()

    def _menuitem_nodes() -> list[Any]:
        dom = _get_dom()
        if dom is None:
            return []
        menu_el: Any = None
        try:
            menu_el = dom.get_element_by_id(menu_id)
        except Exception:
            menu_el = None
        if menu_el is None:
            menu_el = _dom_node_of(menu_ref[0])
        if menu_el is None:
            return []
        try:
            nodes = dom.query_selector_all('[role="menuitem"]', root=menu_el)
        except Exception:
            return []
        return list(nodes) if nodes is not None else []

    def _index_of_node(nodes: list[Any], candidate: Any) -> int | None:
        if candidate is None:
            return None
        for index, node in enumerate(nodes):
            if node is candidate:
                return index
            try:
                if node == candidate:
                    return index
            except Exception:
                continue
        return None

    def _active_element() -> Any:
        host = _get_host()
        if host is None:
            return None
        try:
            getter = host.create_js_global_getter(
                "document",
                wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
            )
            return getter()
        except Exception:
            return None

    def _focus_first(attempts_remaining: int = 10) -> None:
        if destroyed[0] or not _is_open():
            return
        nodes = _menuitem_nodes()
        if not nodes:
            if attempts_remaining > 0:
                host = _get_host()
                if host is not None:
                    with contextlib.suppress(Exception):
                        host.schedule_macro_task(lambda: _focus_first(attempts_remaining - 1))
            return
        for index, node in enumerate(nodes):
            if index >= len(items_list):
                break
            if _item_disabled(items_list[index]):
                continue
            get_attr = getattr(node, "getAttribute", None)
            if callable(get_attr):
                try:
                    if get_attr("aria-disabled") == "true":
                        continue
                except Exception:
                    pass
            focus_fn = getattr(node, "focus", None)
            if callable(focus_fn):
                with contextlib.suppress(Exception):
                    focus_fn()
            return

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
                if target_id_attr in (trigger_id, menu_id):
                    return
            except Exception:
                pass
            trigger_el: Any = None
            menu_el: Any = None
            try:
                trigger_el = dom.get_element_by_id(trigger_id)
                menu_el = dom.get_element_by_id(menu_id)
            except Exception:
                trigger_el = None
                menu_el = None
            if trigger_el is None:
                trigger_el = _dom_node_of(trigger_ref[0])
            if menu_el is None:
                menu_el = _dom_node_of(menu_ref[0])
            if _node_contains(trigger_el, target, ancestor_id=trigger_id):
                return
            if _node_contains(menu_el, target, ancestor_id=menu_id):
                return
            _close()

        cleanups.append(dom.add_document_event_listener("click", _outside, capture=True))

        def _esc(event_obj: Any) -> None:
            if destroyed[0] or not _is_open():
                return
            key = getattr(event_obj, "key", None)
            if key is None and isinstance(event_obj, dict):
                key = event_obj.get("key")
            if key == "Escape":
                with contextlib.suppress(Exception):
                    if hasattr(event_obj, "preventDefault"):
                        event_obj.preventDefault()
                with contextlib.suppress(Exception):
                    if hasattr(event_obj, "stopPropagation"):
                        event_obj.stopPropagation()
                _close()
                _focus_trigger()

        cleanups.append(dom.add_document_event_listener("keydown", _esc, capture=True))
        cleanups.append(
            setup_overlay_anchor(
                trigger_id=trigger_id,
                target_id=menu_id,
                placement=placement,
                align=align,
                positioning=positioning,
                is_open=_is_open,
                get_trigger=lambda: trigger_ref[0],
                get_target=lambda: menu_ref[0],
                is_destroyed=lambda: destroyed[0],
                dom=dom,
                host=_get_host(),
            )
        )

    def _on_open_change(new_val: Any) -> None:
        if destroyed[0]:
            return
        if bool(new_val):
            _setup_listeners()
            host = _get_host()
            if host is not None:
                with contextlib.suppress(Exception):
                    host.schedule_macro_task(_focus_first)
        else:
            _clear()

    def _on_disabled_change(new_val: Any) -> None:
        if destroyed[0]:
            return
        if bool(new_val) and _is_open():
            _close()

    def _event_key(event_obj: Any) -> Any:
        if isinstance(event_obj, dict):
            return event_obj.get("key")
        return getattr(event_obj, "key", None)

    def _event_target(event_obj: Any) -> Any:
        if isinstance(event_obj, dict):
            return event_obj.get("target")
        return getattr(event_obj, "target", None)

    def _prevent_default(event_obj: Any) -> None:
        with contextlib.suppress(Exception):
            if hasattr(event_obj, "preventDefault"):
                event_obj.preventDefault()

    def _stop_propagation(event_obj: Any) -> None:
        with contextlib.suppress(Exception):
            if hasattr(event_obj, "stopPropagation"):
                event_obj.stopPropagation()

    def _activate(item: Mapping[str, Any]) -> None:
        _focus_trigger()
        _close()
        on_select = item.get("on_select")
        if callable(on_select):
            on_select()

    def _on_item_click(index: int, _event_obj: Any = None) -> None:
        if destroyed[0] or not _is_open():
            return
        if index >= len(items_list):
            return
        item = items_list[index]
        if _item_disabled(item):
            return
        _activate(item)

    def _on_trigger_click(event_obj: Any = None) -> None:
        if destroyed[0] or _is_disabled():
            return
        _stop_propagation(event_obj)
        _toggle()

    def _move_focus(event_obj: Any, key: str) -> None:
        nodes = _menuitem_nodes()
        if not nodes:
            return
        enabled_positions = [
            pos for pos, _node in enumerate(nodes) if pos < len(items_list) and not _item_disabled(items_list[pos])
        ]
        if not enabled_positions:
            return
        current = _index_of_node(nodes, _event_target(event_obj))
        if current is None:
            current = _index_of_node(nodes, _active_element())
        target_pos: int
        if key == "Home":
            target_pos = enabled_positions[0]
        elif key == "End":
            target_pos = enabled_positions[-1]
        elif key == "ArrowDown":
            if current is None:
                target_pos = enabled_positions[0]
            else:
                later = [pos for pos in enabled_positions if pos > current]
                target_pos = later[0] if later else enabled_positions[0]
        else:
            if current is None:
                target_pos = enabled_positions[-1]
            else:
                earlier = [pos for pos in enabled_positions if pos < current]
                target_pos = earlier[-1] if earlier else enabled_positions[-1]
        focus_fn = getattr(nodes[target_pos], "focus", None)
        if callable(focus_fn):
            with contextlib.suppress(Exception):
                focus_fn()

    def _on_trigger_keydown(event_obj: Any) -> None:
        if destroyed[0] or _is_disabled():
            return
        key = _event_key(event_obj)
        if key in ("Enter", " "):
            _prevent_default(event_obj)
            _toggle()
            return
        if key == "Escape":
            if _is_open():
                _prevent_default(event_obj)
                _stop_propagation(event_obj)
                _close()
                _focus_trigger()
            return
        if key in ("ArrowDown", "ArrowUp"):
            _prevent_default(event_obj)
            if _is_open():
                _move_focus(event_obj, key)
            else:
                _open()
            return

    def _on_menu_keydown(event_obj: Any) -> None:
        if destroyed[0] or not _is_open():
            return
        key = _event_key(event_obj)
        if key == "Escape":
            _prevent_default(event_obj)
            _stop_propagation(event_obj)
            _close()
            _focus_trigger()
            return
        if key in ("ArrowDown", "ArrowUp", "Home", "End"):
            _prevent_default(event_obj)
            _move_focus(event_obj, key)
            return
        if key in ("Enter", " "):
            nodes = _menuitem_nodes()
            index = _index_of_node(nodes, _event_target(event_obj))
            if index is None:
                index = _index_of_node(nodes, _active_element())
            if index is None or index >= len(items_list):
                return
            item = items_list[index]
            if _item_disabled(item):
                _prevent_default(event_obj)
                return
            _prevent_default(event_obj)
            _stop_propagation(event_obj)
            _activate(item)
            return

    open_consumer = open_signal.on_after_updating(_on_open_change)
    disabled_consumer: Any = None
    if isinstance(disabled_raw, SignalBase):
        disabled_consumer = disabled_raw.on_after_updating(_on_disabled_change)

    def _on_destroy() -> None:
        destroyed[0] = True
        _clear()
        with contextlib.suppress(Exception):
            consumer_destroy(open_consumer)
        if disabled_consumer is not None:
            with contextlib.suppress(Exception):
                consumer_destroy(disabled_consumer)
        with contextlib.suppress(Exception):
            consumer_destroy(open_computed)

    _register_before_destroy_chained(_on_destroy)

    missing_slot: Any = object()
    trigger_slot = context.slots("trigger", fallback=lambda: missing_slot)
    trigger_inner: list[Any] = []
    if trigger_slot is missing_slot:
        if label_raw is not None:
            trigger_inner.append(label_raw)
    elif trigger_slot is not None:
        if isinstance(trigger_slot, (list, tuple)):
            trigger_inner.extend(trigger_slot)
        else:
            trigger_inner.append(trigger_slot)

    trigger_attrs: dict[str, Any] = {
        "id": trigger_id,
        "type": "button",
        "aria-haspopup": "menu",
        "aria-expanded": use_computed(lambda: "true" if bool(open_computed.value) else "false"),
        "aria-controls": use_computed(lambda: menu_id if bool(open_computed.value) else False),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
        "disabled": use_computed(lambda: bool(_is_disabled())),
        "class": cls_attr(_TRIGGER_CLASS, cls_trigger_value),
        event("click"): _on_trigger_click,
        event("keydown"): _on_trigger_keydown,
    }
    if aria_label:
        trigger_attrs["aria-label"] = aria_label
    trigger_btn = create_element("button", trigger_attrs, *trigger_inner)
    trigger_ref[0] = trigger_btn

    def _make_menu() -> Any:
        children: list[Any] = []
        for idx, item in enumerate(items_list):
            item_attrs: dict[str, Any] = {
                "type": "button",
                "role": "menuitem",
                "tabindex": "-1",
                "aria-disabled": "true" if _item_disabled(item) else False,
                "class": cls_attr(_ITEM_CLASS, cls_item_value),
                event("click"): lambda ev, i=idx: _on_item_click(i, ev),
            }
            item_btn = create_element("button", item_attrs, str(item.get("label", "")))
            children.append(create_element("li", {"role": "none"}, item_btn))
        menu_attrs: dict[str, Any] = {
            "id": menu_id,
            "role": "menu",
            "data-state": "open",
            "class": cls_attr(_MENU_CLASS, cls_menu_value),
            event("keydown"): _on_menu_keydown,
        }
        menu_el = create_element("ul", menu_attrs, *children)
        menu_ref[0] = menu_el
        return Teleport({"to": "body"}, menu_el)

    teleported = switch({"case": open_signal, "generator": _make_menu})
    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, cls_value),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
    }
    return create_element("div", root_attrs, trigger_btn, teleported)
