"""Headless Sidebar component providing a collapsible navigation region."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id
from webcompy.ui.headless._overlay_utils import _resolve_port

__all__ = ["Sidebar", "SidebarProps"]


class SidebarProps(TypedDict, total=False):
    """Props accepted by the headless ``Sidebar`` component.

    ``collapsed`` may be a plain boolean (parent-controlled), a signal-like
    object (two-way), or omitted for an uncontrolled component that owns
    internal state. ``on_toggle`` receives the new collapsed value whenever
    the toggle is activated or a drawer closes on Escape.
    """

    collapsed: bool | SignalBase[bool]
    on_toggle: Callable[[bool], None]
    drawer_mode: bool
    aria_label: str
    cls: ClassValue
    cls_toggle: ClassValue
    cls_region: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-sidebar"
_TOGGLE_CLASS = "webcompy-headless-sidebar-toggle"
_REGION_CLASS = "webcompy-headless-sidebar-region"


@define_component(custom_element_name="headless-sidebar")
def Sidebar(context: ComponentContext[SidebarProps]) -> Any:
    """Render a collapsible navigation sidebar with a toggle control.

    The root region carries ``data-state="open" | "closed"`` and
    ``data-drawer`` attributes, and always contains the toggle button and
    the ``default`` slot content. The toggle is a ``button`` carrying
    ``aria-expanded`` (``"true"`` when expanded, ``"false"`` when
    collapsed) and ``aria-controls`` pointing at the generated region id.
    The collapsed state follows the control model used by disclosure
    components: an omitted ``collapsed`` prop lets the component own
    internal state (uncontrolled); a signal-like value is written through
    on toggle; a plain boolean keeps the component parent-driven with
    changes delivered to ``on_toggle``. In drawer mode, a document
    ``keydown`` listener for ``Escape`` is attached while the drawer is
    open; pressing Escape collapses it, removes the listener, and
    restores focus to the toggle button. Generated ids are per-instance
    and hydration-stable.

    Args:
        context: Component context carrying the ``collapsed``,
            ``on_toggle``, ``drawer_mode``, ``aria_label``, and class
            pass-through props plus the optional ``toggle`` and
            ``default`` slots.

    Returns:
        The rendered headless sidebar element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_toggle: Callable[[bool], None] | None = props.get("on_toggle")
    drawer_mode = bool(props.get("drawer_mode", False))
    aria_label = props.get("aria_label", "") or ""
    cls_value = props.get("cls", None)
    cls_toggle = props.get("cls_toggle", None)
    cls_region = props.get("cls_region", None)

    collapsed_raw = props.get("collapsed")
    external_signal: Any = collapsed_raw if isinstance(collapsed_raw, SignalBase) else None
    internal: Any = None
    if external_signal is None and collapsed_raw is None:
        internal = use_state(lambda: False)

    def _is_collapsed() -> bool:
        if external_signal is not None:
            return bool(external_signal.value)
        if internal is not None:
            return bool(internal.value)
        return bool(collapsed_raw)

    collapsed_computed = use_computed(lambda: _is_collapsed())

    region_id = component_dom_id("sidebar-region", context)
    toggle_id = component_dom_id("sidebar-toggle", context)

    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None

    def _get_dom() -> Any:
        return _resolve_port(DOM_PORT_KEY, setup_dom)

    cleanups: list[Callable[[], None]] = []
    destroyed: list[bool] = [False]

    def _set_collapsed(new_collapsed: bool) -> None:
        if external_signal is not None:
            with contextlib.suppress(Exception):
                external_signal.value = new_collapsed
        elif internal is not None:
            internal.value = new_collapsed
        if on_toggle is not None:
            on_toggle(new_collapsed)

    def _toggle(_ev: Any = None) -> None:
        _set_collapsed(not bool(collapsed_computed.value))

    def _clear_document_listener() -> None:
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    def _restore_toggle_focus() -> None:
        dom = _get_dom()
        if dom is None:
            return
        toggle_node: Any = None
        try:
            toggle_node = dom.get_element_by_id(toggle_id)
        except Exception:
            toggle_node = None
        if toggle_node is None:
            try:
                toggle_node = dom.query_selector(f"#{toggle_id}")
            except Exception:
                toggle_node = None
        if toggle_node is not None:
            with contextlib.suppress(Exception):
                toggle_node.focus()

    def _on_document_keydown(event: Any) -> None:
        if destroyed[0]:
            return
        key = getattr(event, "key", None)
        if key is None and isinstance(event, dict):
            key = event.get("key")
        if key != "Escape":
            return
        if bool(collapsed_computed.value):
            return
        _set_collapsed(True)
        if bool(collapsed_computed.value):
            _clear_document_listener()
        _restore_toggle_focus()

    def _sync_document_listener() -> None:
        if destroyed[0] or not drawer_mode or bool(collapsed_computed.value):
            _clear_document_listener()
            return
        if cleanups:
            return
        dom = _get_dom()
        if dom is None:
            return
        with contextlib.suppress(Exception):
            cleanups.append(dom.add_document_event_listener("keydown", _on_document_keydown))

    if drawer_mode:

        def _on_collapsed_change(_new_val: bool) -> None:
            _sync_document_listener()

        collapsed_consumer = collapsed_computed.on_after_updating(_on_collapsed_change)
        _sync_document_listener()

        def _on_destroy() -> None:
            destroyed[0] = True
            _clear_document_listener()
            consumer_destroy(collapsed_consumer)

        _register_before_destroy_chained(_on_destroy)

    aria_expanded = use_computed(lambda: "false" if bool(collapsed_computed.value) else "true")
    root_state = use_computed(lambda: "closed" if bool(collapsed_computed.value) else "open")
    region_state = use_computed(lambda: "closed" if bool(collapsed_computed.value) else "open")

    toggle_attrs: dict[str, Any] = {
        "id": toggle_id,
        "type": "button",
        "aria-label": "Toggle sidebar",
        "aria-expanded": aria_expanded,
        "aria-controls": region_id,
        "class": cls_attr(_TOGGLE_CLASS, cls_toggle),
        event("click"): _toggle,
    }
    toggle_slot = context.slots("toggle", fallback=lambda: None)
    if toggle_slot is not None:
        toggle_children = list(toggle_slot) if isinstance(toggle_slot, (list, tuple)) else [toggle_slot]
    else:
        toggle_children = [use_computed(lambda: "»" if bool(collapsed_computed.value) else "«")]
    toggle_btn = create_element("button", toggle_attrs, *toggle_children)

    content_slot = context.slots("default", fallback=lambda: None)
    region_children: list[Any] = []
    if content_slot is not None:
        if isinstance(content_slot, (list, tuple)):
            region_children.extend(content_slot)
        else:
            region_children.append(content_slot)
    region_div = create_element(
        "div",
        {"class": cls_attr(_REGION_CLASS, cls_region), "data-state": region_state},
        *region_children,
    )

    root_attrs: dict[str, Any] = {
        "id": region_id,
        "class": cls_attr(_FRAMEWORK_CLASS, cls_value),
        "data-state": root_state,
        "data-drawer": "true" if drawer_mode else "false",
    }
    if aria_label:
        root_attrs["aria-label"] = aria_label
    return create_element("aside", root_attrs, toggle_btn, region_div)
