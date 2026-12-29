"""Headless Popover component with click-toggle disclosure."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import ClassValue, Teleport, Transition
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._overlay_utils import _resolve_port, overlay_dom_id, setup_overlay_anchor


class PopoverProps(TypedDict, total=False):
    """Props for the headless ``Popover`` component."""

    open: bool | SignalBase[bool]
    on_close: Callable[[], None]
    on_open_change: Callable[[bool], None]
    aria_label: str
    aria_labelledby: str
    placement: str
    align: str
    positioning: str
    transition_name: str | None
    cls: ClassValue
    cls_trigger: ClassValue
    cls_panel: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-popover"
_TRIGGER_CLASS = "webcompy-headless-popover-trigger"
_PANEL_CLASS = "webcompy-headless-popover-panel"
_MISSING: Any = object()


@define_component(custom_element_name="headless-popover")
def Popover(context: ComponentContext[PopoverProps]) -> Any:
    """Render a non-modal popover toggled by its trigger button.

    The trigger is a ``button`` with ``aria-haspopup="dialog"``; the
    panel renders through ``Teleport`` to ``body`` wrapped in a
    ``Transition`` as a non-modal ``role="dialog"`` element anchored
    to the trigger by default. Clicking the trigger toggles the
    panel (stopping propagation); a capture-phase outside click or
    the Escape key closes it and returns focus to the trigger. Every
    close path (trigger toggle, outside click, and Escape) invokes
    both ``on_close`` and ``on_open_change(False)`` when provided;
    when neither callback is provided the component writes its
    internal state or external signal directly, and with callbacks
    the internal uncontrolled state is also closed while an external
    signal remains the callback's responsibility. While
    open, the trigger carries ``aria-controls`` pointing at the
    panel; the attribute is omitted while closed. Listeners are
    registered only while open and removed on close or destroy.

    Args:
        context: Component context carrying popover props and the
            ``trigger`` and ``default`` slots. ``placement`` and
            ``align`` select the anchor position; ``positioning``
            set to ``"none"`` disables built-in anchoring.

    Returns:
        The rendered popover element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_close = props.get("on_close")
    on_open_change = props.get("on_open_change")
    aria_label = props.get("aria_label", "")
    aria_labelledby = props.get("aria_labelledby", "")
    placement = props.get("placement", "bottom")
    align = props.get("align", "start")
    positioning = props.get("positioning", "anchor")
    transition_name = props.get("transition_name")
    cls_value = props.get("cls", None)
    cls_trigger = props.get("cls_trigger", None)
    cls_panel = props.get("cls_panel", None)

    open_raw = props.get("open")
    external_signal: Any = open_raw if isinstance(open_raw, SignalBase) else None
    internal: Any = None
    if external_signal is None and open_raw is None:
        internal = use_state(lambda: False)

    def _is_open() -> bool:
        if external_signal is not None:
            return bool(external_signal.value)
        if internal is not None:
            return bool(internal.value)
        return bool(open_raw)

    open_computed = use_computed(lambda: _is_open())

    trigger_id = overlay_dom_id("popover-trigger", context)
    panel_id = overlay_dom_id("popover-panel", context)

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
    trigger_ref: list[Any] = [None]
    panel_ref: list[Any] = [None]

    def _write_state(value: bool) -> None:
        if internal is not None:
            internal.value = bool(value)
        elif external_signal is not None:
            with contextlib.suppress(Exception):
                external_signal.value = bool(value)

    def _request_close() -> None:
        has_callback = on_close is not None or on_open_change is not None
        if on_close is not None:
            on_close()
        if on_open_change is not None:
            on_open_change(False)
        if not has_callback:
            _write_state(False)
        elif internal is not None:
            internal.value = False

    def _request_toggle() -> None:
        new_val = not _is_open()
        if new_val:
            if on_open_change is not None:
                on_open_change(True)
                if internal is not None:
                    internal.value = True
            else:
                _write_state(True)
        else:
            _request_close()

    cleanups: list[Callable[[], None]] = []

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
                if target_id_attr in (trigger_id, panel_id):
                    return
            except Exception:
                pass
            trigger_el = None
            panel_el = None
            try:
                trigger_el = dom.get_element_by_id(trigger_id)
                panel_el = dom.get_element_by_id(panel_id)
            except Exception:
                trigger_el = None
                panel_el = None
            if trigger_el is None:
                trigger_el = trigger_ref[0]
            if panel_el is None:
                panel_el = panel_ref[0]
            if trigger_el is not None and _node_contains(trigger_el, target, ancestor_id=trigger_id):
                return
            if panel_el is not None and _node_contains(panel_el, target, ancestor_id=panel_id):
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
                    trig = dom.get_element_by_id(trigger_id)
                    if trig is None:
                        trig = trigger_ref[0]
                    if trig is not None and hasattr(trig, "focus"):
                        trig.focus()
                except Exception:
                    pass

        cleanups.append(dom.add_document_event_listener("keydown", _esc))
        cleanups.append(
            setup_overlay_anchor(
                trigger_id=trigger_id,
                target_id=panel_id,
                placement=placement,
                align=align,
                positioning=positioning,
                is_open=_is_open,
                get_trigger=lambda: trigger_ref[0],
                get_target=lambda: panel_ref[0],
                is_destroyed=lambda: destroyed[0],
                dom=setup_dom,
                host=setup_host,
            )
        )

    def _on_open_reactive(new_val: bool) -> None:
        if new_val:
            _setup_listeners()
        else:
            _clear()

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

    from webcompy.components._hooks import _register_before_destroy_chained

    def _on_destroy_popover() -> None:
        destroyed[0] = True
        with contextlib.suppress(Exception):
            consumer_destroy(open_consumer)
        with contextlib.suppress(Exception):
            consumer_destroy(open_computed)
        _clear()

    _register_before_destroy_chained(_on_destroy_popover)

    def _on_trigger_click(event_obj: Any) -> None:
        if hasattr(event_obj, "stopPropagation"):
            with contextlib.suppress(Exception):
                event_obj.stopPropagation()
        if destroyed[0]:
            return
        _request_toggle()

    trigger_attrs: dict[str, Any] = {
        "id": trigger_id,
        "type": "button",
        "aria-haspopup": "dialog",
        "aria-expanded": use_computed(lambda: "true" if bool(open_computed.value) else "false"),
        "aria-controls": use_computed(lambda: panel_id if bool(open_computed.value) else False),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
        "class": cls_attr(_TRIGGER_CLASS, cls_trigger),
        event("click"): _on_trigger_click,
    }

    trigger_slot = context.slots("trigger", fallback=lambda: _MISSING)
    trigger_inner: list[Any] = []
    if trigger_slot is not _MISSING and trigger_slot is not None:
        if isinstance(trigger_slot, list):
            trigger_inner.extend(trigger_slot)
        else:
            trigger_inner.append(trigger_slot)
    trigger_btn = create_element("button", trigger_attrs, *trigger_inner)
    trigger_ref[0] = trigger_btn

    default_slot = context.slots("default", fallback=lambda: _MISSING)
    panel_inner: list[Any] = []
    if default_slot is not _MISSING and default_slot is not None:
        if isinstance(default_slot, list):
            panel_inner.extend(default_slot)
        else:
            panel_inner.append(default_slot)

    panel_attrs: dict[str, Any] = {
        "id": panel_id,
        "role": "dialog",
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
        "data-placement": placement,
        "data-align": align,
        "class": cls_attr(_PANEL_CLASS, cls_panel),
    }
    if aria_label:
        panel_attrs["aria-label"] = aria_label
    elif aria_labelledby:
        panel_attrs["aria-labelledby"] = aria_labelledby
    panel_el = create_element("div", panel_attrs, *panel_inner)
    panel_ref[0] = panel_el

    def _child_gen() -> Any:
        if not bool(open_computed.value):
            return None
        return panel_el

    if transition_name:
        teleported_panel: Any = Transition({"name": transition_name}, _child_gen)
    else:
        teleported_panel = Transition({"name": "webcompy-headless-popover", "duration": 0}, _child_gen)
    teleported: Any = Teleport({"to": "body"}, teleported_panel)

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, cls_value),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
    }
    return create_element("div", root_attrs, trigger_btn, teleported)
