"""Headless Tooltip component with hover and focus disclosure."""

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


class TooltipProps(TypedDict, total=False):
    """Props for the headless ``Tooltip`` component."""

    content: str | None
    open: bool | SignalBase[bool]
    on_open_change: Callable[[bool], None]
    placement: str
    align: str
    positioning: str
    transition_name: str | None
    disabled: bool
    cls: ClassValue
    cls_trigger: ClassValue
    cls_content: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-tooltip"
_TRIGGER_CLASS = "webcompy-headless-tooltip-trigger"
_CONTENT_CLASS = "webcompy-headless-tooltip-content"
_MISSING: Any = object()


@define_component(custom_element_name="headless-tooltip")
def Tooltip(context: ComponentContext[TooltipProps]) -> Any:
    """Render a non-modal tooltip that opens on hover or focus.

    The trigger wraps the trigger content and the tooltip content
    renders through ``Teleport`` to ``body`` wrapped in a
    ``Transition``, anchored to the trigger by default. While open,
    the trigger carries ``aria-describedby`` pointing at the tooltip
    element (``role="tooltip"``); the attribute is omitted while
    closed. Hover/focus opens the tooltip, leave/blur and the
    document Escape key close it, and a disabled tooltip never opens
    on hover or focus. Trigger content should be focusable so
    keyboard and screen-reader users can reach it: a plain-text
    trigger receives ``tabindex="0"`` on the wrapper span, while
    content containing a focusable element (such as a button or
    link) leaves the wrapper unfocusable to avoid an extra tab stop
    and opens from the descendant's ``focusin``. Movement between
    trigger descendants (a ``relatedTarget`` inside the trigger)
    does not close and reopen the tooltip.

    Args:
        context: Component context carrying tooltip props and slots.
            When a ``trigger`` slot is provided it becomes the trigger
            content and the content element uses the ``content`` prop
            (or the ``default`` slot); otherwise the ``default`` slot
            becomes the trigger content and the content element uses
            the ``content`` prop. ``placement`` and ``align`` select
            the anchor position; ``positioning`` set to ``"none"``
            disables built-in anchoring.

    Returns:
        The rendered tooltip element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    content_prop = props.get("content")
    on_open_change = props.get("on_open_change")
    placement = props.get("placement", "bottom")
    align = props.get("align", "start")
    positioning = props.get("positioning", "anchor")
    transition_name = props.get("transition_name")
    disabled = bool(props.get("disabled", False))
    cls_value = props.get("cls", None)
    cls_trigger = props.get("cls_trigger", None)
    cls_content = props.get("cls_content", None)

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

    trigger_id = overlay_dom_id("tooltip-trigger", context)
    tooltip_id = overlay_dom_id("tooltip-content", context)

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

    def _request_open(value: bool) -> None:
        new_val = bool(value)
        if new_val == _is_open():
            return
        if internal is not None:
            internal.value = new_val
        if on_open_change is not None:
            on_open_change(new_val)
        elif external_signal is not None:
            with contextlib.suppress(Exception):
                external_signal.value = new_val

    cleanups: list[Callable[[], None]] = []
    trigger_ref: list[Any] = [None]
    content_ref: list[Any] = [None]
    destroyed: list[bool] = [False]

    def _clear() -> None:
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    def _setup_listeners() -> None:
        _clear()
        if destroyed[0] or not _is_open():
            return
        dom = _get_dom()
        if dom is None:
            return

        def _esc(event_obj: Any) -> None:
            if destroyed[0] or not _is_open():
                return
            key = getattr(event_obj, "key", None)
            if key is None and isinstance(event_obj, dict):
                key = event_obj.get("key")
            if key == "Escape":
                _request_open(False)

        cleanups.append(dom.add_document_event_listener("keydown", _esc))
        cleanups.append(
            setup_overlay_anchor(
                trigger_id=trigger_id,
                target_id=tooltip_id,
                placement=placement,
                align=align,
                positioning=positioning,
                is_open=_is_open,
                get_trigger=lambda: trigger_ref[0],
                get_target=lambda: content_ref[0],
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

    def _on_destroy_tooltip() -> None:
        destroyed[0] = True
        with contextlib.suppress(Exception):
            consumer_destroy(open_consumer)
        with contextlib.suppress(Exception):
            consumer_destroy(open_computed)
        _clear()

    _register_before_destroy_chained(_on_destroy_tooltip)

    def _open_on_hover(_ev: Any = None) -> None:
        if disabled or destroyed[0]:
            return
        _request_open(True)

    def _close_on_leave(_ev: Any = None) -> None:
        if destroyed[0]:
            return
        _request_open(False)

    def _related_target(event_obj: Any) -> Any:
        if isinstance(event_obj, dict):
            return event_obj.get("relatedTarget")
        return getattr(event_obj, "relatedTarget", None)

    def _inside_trigger(node: Any) -> bool:
        if node is None:
            return False
        trigger_el: Any = None
        dom = _get_dom()
        if dom is not None:
            try:
                trigger_el = dom.get_element_by_id(trigger_id)
            except Exception:
                trigger_el = None
        if trigger_el is None:
            trigger_el = trigger_ref[0]
        if trigger_el is None:
            return False
        current: Any = node
        visited: set[int] = set()
        while current is not None:
            if id(current) in visited:
                break
            visited.add(id(current))
            if current is trigger_el:
                return True
            get_attr = getattr(current, "getAttribute", None)
            if callable(get_attr):
                try:
                    if get_attr("id") == trigger_id:
                        return True
                except Exception:
                    pass
            try:
                current = current.parentNode
            except Exception:
                break
        contains = getattr(trigger_el, "contains", None)
        if callable(contains):
            try:
                return bool(contains(node))
            except Exception:
                return False
        return False

    def _open_on_bubbling(event_obj: Any = None) -> None:
        if _inside_trigger(_related_target(event_obj)):
            return
        _open_on_hover(event_obj)

    def _close_on_bubbling(event_obj: Any = None) -> None:
        if _inside_trigger(_related_target(event_obj)):
            return
        _close_on_leave(event_obj)

    trigger_slot = context.slots("trigger", fallback=lambda: _MISSING)
    default_slot = context.slots("default", fallback=lambda: _MISSING)
    has_trigger_slot = trigger_slot is not _MISSING

    def _normalize(content: Any) -> list[Any]:
        items: list[Any] = []
        if content is None or content is _MISSING:
            return items
        if isinstance(content, list):
            items.extend(content)
        else:
            items.append(content)
        return items

    trigger_inner = _normalize(trigger_slot if has_trigger_slot else default_slot)
    plain_text_trigger = bool(trigger_inner) and all(isinstance(item, str) for item in trigger_inner)

    trigger_attrs: dict[str, Any] = {
        "id": trigger_id,
        "class": cls_attr(_TRIGGER_CLASS, cls_trigger),
        "aria-describedby": use_computed(lambda: tooltip_id if bool(open_computed.value) else False),
        event("mouseenter"): _open_on_hover,
        event("mouseover"): _open_on_bubbling,
        event("focus"): _open_on_hover,
        event("focusin"): _open_on_bubbling,
        event("mouseleave"): _close_on_leave,
        event("mouseout"): _close_on_bubbling,
        event("blur"): _close_on_leave,
        event("focusout"): _close_on_bubbling,
    }
    if plain_text_trigger:
        trigger_attrs["tabindex"] = "0"
    trigger_span = create_element("span", trigger_attrs, *trigger_inner)
    trigger_ref[0] = trigger_span

    if content_prop is not None:
        content_inner: list[Any] = [content_prop]
    elif has_trigger_slot:
        content_inner = _normalize(default_slot)
    else:
        content_inner = []

    content_attrs: dict[str, Any] = {
        "id": tooltip_id,
        "role": "tooltip",
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
        "data-placement": placement,
        "data-align": align,
        "class": cls_attr(_CONTENT_CLASS, cls_content),
    }
    content_el = create_element("div", content_attrs, *content_inner)
    content_ref[0] = content_el

    def _child_gen() -> Any:
        if not bool(open_computed.value):
            return None
        return content_el

    if transition_name:
        teleported_content: Any = Transition({"name": transition_name}, _child_gen)
    else:
        teleported_content = Transition({"name": "webcompy-headless-tooltip", "duration": 0}, _child_gen)
    teleported: Any = Teleport({"to": "body"}, teleported_content)

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, cls_value),
        "data-state": use_computed(lambda: "open" if bool(open_computed.value) else "closed"),
    }
    return create_element("div", root_attrs, trigger_span, teleported)
