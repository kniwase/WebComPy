"""Headless TreeView component rendering hierarchical expandable items."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id
from webcompy.ui.headless._overlay_utils import _resolve_port

__all__ = ["TreeNode", "TreeView", "TreeViewProps"]


class TreeNode(TypedDict, total=False):
    """One node entry accepted by the headless ``TreeView`` component."""

    id: str
    label: str
    children: Sequence[TreeNode]
    disabled: bool
    icon: str


class TreeViewProps(TypedDict, total=False):
    """Props accepted by the headless ``TreeView`` component."""

    items: Sequence[TreeNode] | SignalBase[Any]
    selected: str | SignalBase[Any]
    expanded: Sequence[str] | SignalBase[Any]
    default_expanded: Sequence[str]
    on_select: Callable[[str], None]
    on_expand_change: Callable[[Any], None]
    aria_label: str
    cls: ClassValue
    cls_item: ClassValue
    cls_row: ClassValue
    cls_toggle: ClassValue
    cls_label: ClassValue
    cls_group: ClassValue


_ROOT_CLASS = "webcompy-headless-tree-view"
_ITEM_CLASS = "webcompy-headless-tree-view-item"
_ROW_CLASS = "webcompy-headless-tree-view-row"
_TOGGLE_CLASS = "webcompy-headless-tree-view-toggle"
_LABEL_CLASS = "webcompy-headless-tree-view-label"
_GROUP_CLASS = "webcompy-headless-tree-view-group"
_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")
_HANDLED_KEYS = frozenset({"ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft", "Home", "End", "Enter", " ", "Spacebar"})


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


def _safe_id(value: Any) -> str:
    """Return ``value`` sanitized for inclusion in a DOM id.

    Args:
        value: Node identifier to sanitize.

    Returns:
        The sanitized identifier, or ``"node"`` when empty.

    """
    text = _SAFE_ID_RE.sub("-", str(value).strip())
    return text.strip("-") or "node"


def _normalize_node(item: Any) -> dict[str, Any]:
    """Normalize one tree entry into a node mapping.

    Args:
        item: A ``TreeNode`` mapping or a plain string.

    Returns:
        The normalized node mapping with ``id``, ``label``, ``children``,
        ``disabled``, and ``icon`` keys.

    """
    if isinstance(item, Mapping):
        raw_id = _unwrap(item.get("id"), None)
        raw_label = _unwrap(item.get("label"), None)
        node_id = "" if raw_id is None else str(raw_id)
        label = "" if raw_label is None else str(raw_label)
        if not node_id:
            node_id = label
        if not label:
            label = node_id
        raw_icon = _unwrap(item.get("icon"), None)
        return {
            "id": node_id,
            "label": label,
            "children": _normalize_items(item.get("children")),
            "disabled": bool(_unwrap(item.get("disabled", False), False)),
            "icon": "" if raw_icon is None else str(raw_icon),
        }
    text = str(item)
    return {"id": text, "label": text, "children": [], "disabled": False, "icon": ""}


def _normalize_items(raw: Any) -> list[dict[str, Any]]:
    """Normalize a sequence of tree entries.

    Args:
        raw: Plain sequence, signal holding a sequence, or ``None``.

    Returns:
        The normalized node mappings in order.

    """
    value = _unwrap(raw, None)
    if value is None or isinstance(value, (str, bytes)):
        return []
    try:
        entries = list(value)
    except TypeError:
        return []
    return [_normalize_node(entry) for entry in entries]


def _expanded_set(raw: Any) -> set[str]:
    """Coerce an expanded prop value to a set of node ids.

    Args:
        raw: A single id, a set or sequence of ids, or ``None``.

    Returns:
        The expanded node ids as a set of strings.

    """
    value = _unwrap(raw, None)
    if value is None:
        return set()
    if isinstance(value, str):
        return {value} if value else set()
    try:
        return {str(entry) for entry in value}
    except TypeError:
        return {str(value)}


@define_component(custom_element_name="headless-tree-view")
def TreeView(context: ComponentContext[TreeViewProps]) -> Any:
    """Render a hierarchical tree view with keyboard navigation.

    The root renders as ``role="tree"`` and each node as a nested
    ``role="treeitem"`` carrying ``aria-level``, ``aria-selected``,
    a roving ``tabindex``, and ``aria-expanded`` only on branches.
    Expanded branches render their children inside a ``role="group"``
    list. Arrow keys move focus between visible items, ArrowRight
    expands a collapsed branch or moves to its first child,
    ArrowLeft collapses an expanded branch or moves to the parent,
    Home and End jump to the first and last visible items, clicking
    an enabled item selects and focuses it (while branch toggle
    buttons only expand or collapse), and Enter or Space selects the
    focused item unless disabled. Legacy ``class_name``/``class_*``
    props raise ``TypeError``.

    Args:
        context: Component context carrying the tree view props plus
            the ``cls``, ``cls_item``, ``cls_row``, ``cls_toggle``,
            ``cls_label``, and ``cls_group`` props.

    Returns:
        The rendered headless tree view element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_select = props.get("on_select")
    on_expand_change = props.get("on_expand_change")
    aria_label = props.get("aria_label")
    prefix = component_dom_id("tree-view", context)

    selected_raw = props.get("selected")
    external_selected: Any = selected_raw if isinstance(selected_raw, SignalBase) else None
    internal_selected: Any = None
    if external_selected is None:
        initial_selected = None if selected_raw is None else str(_unwrap(selected_raw))
        internal_selected = use_state("tree-view-selected", lambda value=initial_selected: value)

    expanded_raw = props.get("expanded")
    external_expanded: Any = expanded_raw if isinstance(expanded_raw, SignalBase) else None
    internal_expanded: Any = None
    if external_expanded is None:
        if expanded_raw is not None:
            initial_expanded = _expanded_set(expanded_raw)
        elif props.get("default_expanded") is not None:
            initial_expanded = _expanded_set(props.get("default_expanded"))
        else:
            initial_expanded = set()
        internal_expanded = use_state(
            "tree-view-expanded",
            lambda seed=frozenset(initial_expanded): set(seed),
        )

    snapshot = _normalize_items(props.get("items"))
    first_id: Any = snapshot[0]["id"] if snapshot else None
    focused_state = use_state("tree-view-focused", lambda value=first_id: value)

    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None

    def _current_selected() -> str | None:
        """Return the current selected node id.

        Returns:
            The selected node id, or ``None`` when nothing is selected.

        """
        if external_selected is not None:
            raw = external_selected.value
        elif internal_selected is not None:
            raw = internal_selected.value
        else:
            raw = None
        return None if raw is None else str(raw)

    def _expanded_values() -> set[str]:
        """Return the current expanded node ids.

        Returns:
            The expanded node ids as a set.

        """
        if external_expanded is not None:
            return _expanded_set(external_expanded.value)
        if internal_expanded is not None:
            return _expanded_set(internal_expanded.value)
        return set()

    def _all_ids() -> list[str]:
        """Return every node id in depth-first order.

        Returns:
            All node ids regardless of expansion state.

        """
        ordered: list[str] = []

        def _visit(nodes: list[dict[str, Any]]) -> None:
            for node in nodes:
                ordered.append(str(node["id"]))
                _visit(list(node.get("children") or []))

        _visit(_normalize_items(props.get("items")))
        return ordered

    def _write_expanded(new_set: set[str]) -> None:
        """Store a new expanded set and notify ``on_expand_change``.

        Args:
            new_set: Expanded node ids to store.

        """
        written: Any = set(new_set)
        if external_expanded is not None:
            old = external_expanded.value
            if isinstance(old, tuple):
                written = tuple(node_id for node_id in _all_ids() if node_id in new_set)
            elif isinstance(old, list):
                written = [node_id for node_id in _all_ids() if node_id in new_set]
            with contextlib.suppress(Exception):
                external_expanded.value = written
        elif internal_expanded is not None:
            internal_expanded.value = set(new_set)
        if callable(on_expand_change):
            on_expand_change(written)

    def _select(node_id: str) -> None:
        """Store a selection and notify ``on_select``.

        Args:
            node_id: Node id to select.

        """
        if external_selected is not None:
            with contextlib.suppress(Exception):
                external_selected.value = node_id
        elif internal_selected is not None:
            internal_selected.value = node_id
        if callable(on_select):
            on_select(node_id)

    def _visible_maps() -> tuple[list[str], dict[str, str | None], dict[str, dict[str, Any]]]:
        """Compute visible node order, parents, and nodes by id.

        Returns:
            A tuple of visible ids, parent id by node id, and node by id.

        """
        expanded = _expanded_values()
        visible: list[str] = []
        parents: dict[str, str | None] = {}
        by_id: dict[str, dict[str, Any]] = {}

        def _visit(nodes: list[dict[str, Any]], parent_id: str | None) -> None:
            for node in nodes:
                node_id = str(node["id"])
                by_id[node_id] = node
                parents[node_id] = parent_id
                visible.append(node_id)
                children = list(node.get("children") or [])
                if children and node_id in expanded:
                    _visit(children, node_id)

        _visit(_normalize_items(props.get("items")), None)
        return visible, parents, by_id

    def _effective_focused(visible: list[str] | None = None) -> str | None:
        """Return the focused id, falling back to the first visible item.

        Args:
            visible: Visible ids to check against, computed when omitted.

        Returns:
            The effective focused node id, or ``None`` for an empty tree.

        """
        raw = focused_state.value
        current = None if raw is None else str(raw)
        ids = _visible_maps()[0] if visible is None else visible
        if current is not None and current in ids:
            return current
        return ids[0] if ids else None

    def _stop(event_obj: Any) -> None:
        """Stop propagation of ``event_obj`` when supported.

        Args:
            event_obj: DOM event or mapping to stop.

        """
        fn = getattr(event_obj, "stopPropagation", None)
        if callable(fn):
            with contextlib.suppress(Exception):
                fn()

    def _prevent(event_obj: Any) -> None:
        """Prevent the default action of ``event_obj`` when supported.

        Args:
            event_obj: DOM event or mapping to prevent.

        """
        fn = getattr(event_obj, "preventDefault", None)
        if callable(fn):
            with contextlib.suppress(Exception):
                fn()

    def _event_key(event_obj: Any) -> Any:
        """Return the key carried by ``event_obj``.

        Args:
            event_obj: DOM event or mapping carrying a key.

        Returns:
            The event key, or ``None`` when absent.

        """
        key = getattr(event_obj, "key", None)
        if key is None and isinstance(event_obj, dict):
            key = event_obj.get("key")
        return key

    def _focus_dom(node_id: str) -> None:
        """Move DOM focus to the element rendering ``node_id``.

        Args:
            node_id: Node id whose element should receive focus.

        """
        dom = _resolve_port(DOM_PORT_KEY, setup_dom)
        if dom is None:
            return
        try:
            element = dom.get_element_by_id(f"{prefix}-item-{_safe_id(node_id)}")
        except Exception:
            element = None
        if element is not None and hasattr(element, "focus"):
            with contextlib.suppress(Exception):
                element.focus()

    def _set_focus(node_id: str) -> None:
        """Record ``node_id`` as focused and move DOM focus to it.

        Args:
            node_id: Node id to focus.

        """
        focused_state.value = node_id
        _focus_dom(node_id)

    def _toggle_expanded(node_id: str) -> None:
        """Toggle expansion of ``node_id`` and notify observers.

        Args:
            node_id: Branch node id to toggle.

        """
        current = _expanded_values()
        updated = set(current)
        if node_id in updated:
            updated.discard(node_id)
        else:
            updated.add(node_id)
        _write_expanded(updated)

    def _handle_key(event_obj: Any, current_id: str | None) -> None:
        """Handle a tree keyboard event relative to ``current_id``.

        Args:
            event_obj: DOM keyboard event.
            current_id: Node the event was dispatched on, if any.

        """
        key = _event_key(event_obj)
        if key not in _HANDLED_KEYS:
            return
        _stop(event_obj)
        _prevent(event_obj)
        visible, parents, by_id = _visible_maps()
        if not visible:
            return
        current = current_id if current_id in visible else _effective_focused(visible)
        if current is None:
            return
        node = by_id.get(current) or {}
        children = list(node.get("children") or [])
        disabled = bool(node.get("disabled", False))
        target = current
        if key == "ArrowDown":
            index = visible.index(current)
            if index + 1 < len(visible):
                target = visible[index + 1]
        elif key == "ArrowUp":
            index = visible.index(current)
            if index > 0:
                target = visible[index - 1]
        elif key == "Home":
            target = visible[0]
        elif key == "End":
            target = visible[-1]
        elif key == "ArrowRight":
            if children:
                if current not in _expanded_values():
                    if not disabled:
                        _toggle_expanded(current)
                else:
                    target = str(children[0]["id"])
        elif key == "ArrowLeft":
            if children and current in _expanded_values():
                if not disabled:
                    _toggle_expanded(current)
            else:
                parent = parents.get(current)
                if parent is not None:
                    target = parent
        elif key in ("Enter", " ", "Spacebar"):
            if not disabled:
                _select(current)
        _set_focus(target)

    def _make_key_handler(node_id: str) -> Callable[[Any], None]:
        """Build a keydown handler bound to ``node_id``.

        Args:
            node_id: Node id the handler acts on.

        Returns:
            The keydown handler.

        """

        def _handler(event_obj: Any = None) -> None:
            """Handle a keydown event for the bound node.

            Args:
                event_obj: DOM keyboard event.

            """
            _handle_key(event_obj, node_id)

        return _handler

    def _make_click_handler(node_id: str, disabled: bool) -> Callable[[Any], None]:
        """Build a click handler focusing and selecting ``node_id``.

        Args:
            node_id: Node id the handler focuses and selects.
            disabled: Whether the node is disabled.

        Returns:
            The click handler.

        """

        def _handler(event_obj: Any = None) -> None:
            """Focus and select the bound node without bubbling to parent items.

            Args:
                event_obj: DOM click event.

            """
            _stop(event_obj)
            _set_focus(node_id)
            if not disabled:
                _select(node_id)

        return _handler

    def _make_toggle_handler(node_id: str, disabled: bool) -> Callable[[Any], None]:
        """Build a toggle handler for a branch node.

        Args:
            node_id: Branch node id to toggle.
            disabled: Whether the branch is disabled.

        Returns:
            The toggle click handler.

        """

        def _handler(event_obj: Any = None) -> None:
            """Toggle the bound branch without bubbling to parent items.

            Args:
                event_obj: DOM click event.

            """
            _stop(event_obj)
            if disabled:
                return
            _toggle_expanded(node_id)
            _set_focus(node_id)

        return _handler

    def _make_item(node: dict[str, Any], level: int) -> Any:
        """Build one ``treeitem`` element for ``node``.

        Args:
            node: Normalized node mapping.
            level: One-based tree level of the node.

        Returns:
            The rendered treeitem element.

        """
        node_id = str(node["id"])
        label = str(node["label"])
        children = list(node.get("children") or [])
        has_children = bool(children)
        disabled = bool(node.get("disabled", False))
        icon = str(node.get("icon") or "")

        def _aria_selected(nid: str = node_id) -> str:
            """Return the selected state for the bound node.

            Args:
                nid: Identifier of the tree node being evaluated.

            Returns:
                ``"true"`` when selected, otherwise ``"false"``.

            """
            return "true" if _current_selected() == nid else "false"

        def _tabindex_value(nid: str = node_id) -> str:
            """Return the roving tabindex for the bound node.

            Args:
                nid: Identifier of the tree node being evaluated.

            Returns:
                ``"0"`` for the focused node, otherwise ``"-1"``.

            """
            return "0" if _effective_focused() == nid else "-1"

        def _aria_expanded_value(nid: str = node_id) -> str:
            """Return the expanded state for the bound branch.

            Args:
                nid: Identifier of the tree branch being evaluated.

            Returns:
                ``"true"`` when expanded, otherwise ``"false"``.

            """
            return "true" if nid in _expanded_values() else "false"

        def _toggle_text(nid: str = node_id) -> str:
            """Return the toggle glyph for the bound branch.

            Args:
                nid: Identifier of the tree branch being evaluated.

            Returns:
                The expanded or collapsed toggle glyph.

            """
            return "▾" if nid in _expanded_values() else "▸"

        item_attrs: dict[str, Any] = {
            "id": f"{prefix}-item-{_safe_id(node_id)}",
            "role": "treeitem",
            "data-node-id": node_id,
            "aria-level": str(level),
            "aria-selected": use_computed(_aria_selected),
            "tabindex": use_computed(_tabindex_value),
            "class": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
            event("keydown"): _make_key_handler(node_id),
            event("click"): _make_click_handler(node_id, disabled),
        }
        if has_children:
            item_attrs["aria-expanded"] = use_computed(_aria_expanded_value)
        if disabled:
            item_attrs["aria-disabled"] = "true"

        row_children: list[Any] = []
        if has_children:
            row_children.append(
                create_element(
                    "button",
                    {
                        "type": "button",
                        "tabindex": "-1",
                        "class": cls_attr(_TOGGLE_CLASS, props.get("cls_toggle", None)),
                        event("click"): _make_toggle_handler(node_id, disabled),
                    },
                    use_computed(_toggle_text),
                )
            )
        if icon:
            row_children.append(create_element("span", {"aria-hidden": "true"}, icon))
        row_children.append(
            create_element(
                "span",
                {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
                label,
            )
        )
        item_children: list[Any] = [
            create_element(
                "span",
                {"class": cls_attr(_ROW_CLASS, props.get("cls_row", None))},
                *row_children,
            )
        ]
        if has_children:
            expanded_case = use_computed(lambda nid=node_id: nid in _expanded_values())

            def _make_group(kids: tuple[dict[str, Any], ...] = tuple(children), lvl: int = level) -> Any:
                """Build the child group list for the bound branch.

                Args:
                    kids: Child node mappings rendered in this group.
                    lvl: Nesting level of the parent branch node.

                Returns:
                    The rendered group element.

                """
                return create_element(
                    "ul",
                    {
                        "role": "group",
                        "class": cls_attr(_GROUP_CLASS, props.get("cls_group", None)),
                    },
                    *[_make_item(child, lvl + 1) for child in kids],
                )

            item_children.append(switch({"case": expanded_case, "generator": _make_group}))
        return create_element("li", item_attrs, *item_children)

    items_computed = use_computed(lambda: _normalize_items(props.get("items")))

    def _make_root_item(node: dict[str, Any]) -> Any:
        """Build one top-level treeitem element.

        Args:
            node: Normalized top-level node mapping.

        Returns:
            The rendered treeitem element.

        """
        return _make_item(node, 1)

    root_attrs: dict[str, Any] = {
        "id": prefix,
        "role": "tree",
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        event("keydown"): lambda event_obj: _handle_key(event_obj, None),
    }
    if aria_label is not None:
        root_attrs["aria-label"] = use_computed(lambda: _read_text(aria_label))
    return create_element("ul", root_attrs, repeat(items_computed, _make_root_item))
