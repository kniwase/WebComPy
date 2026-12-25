"""Teleport element relocating its children to a remote DOM target."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict, cast
from urllib.parse import quote

from webcompy import logging
from webcompy.di import inject
from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
from webcompy.elements._dom_objs import DOMNode
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types._abstract import (
    ElementAbstract,
    _is_null_dom_node,
    _is_unclaimed_prerendered,
)
from webcompy.elements.types._dynamic import DynamicElement, _position_element_nodes
from webcompy.elements.types._text import TextElement
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy.signal import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.utils._environment import is_live_client

_BLOCK_START_PREFIX = "wc-teleport-block:"
_BLOCK_END_PREFIX = "wc-teleport-block-end:"


@dataclass
class _PendingTeleportEntry:
    """Server-side pending emission entry for one Teleport instance."""

    ordinal: int
    to: str
    teleport: TeleportElement

    @property
    def children(self) -> list[ElementAbstract]:
        """Return the teleport's child elements."""
        return self.teleport._children


@dataclass
class _SlotAnchors:
    """Live DOM sibling anchors captured when claiming a server-emitted block."""

    ordinal: int
    following_anchors: list[DOMNode] = field(default_factory=list)
    preceding_anchor: DOMNode | None = field(default=None)


@dataclass
class _TargetEntry:
    """Per-target registration and anchor bookkeeping."""

    target: DOMNode
    teleports: list[TeleportElement] = field(default_factory=list)
    slot_anchors: dict[int, _SlotAnchors] = field(default_factory=dict)


def _same_dom_node(a: DOMNode | None, b: DOMNode | None) -> bool:
    if _is_null_dom_node(a) or _is_null_dom_node(b):
        return False
    return a is b or bool(a == b)


def _index_of_child(children: list[DOMNode], target_child: DOMNode) -> int | None:
    for index, candidate in enumerate(children):
        if _same_dom_node(candidate, target_child):
            return index
    return None


class _TeleportTargetRegistry:
    def __init__(self) -> None:
        self._targets: list[_TargetEntry] = []
        self._pending: list[_PendingTeleportEntry] = []
        self._next_ordinal = 0
        self._consumed: set[int] = set()
        self._reindexing_targets: list[DOMNode] = []

    def _find_entry(self, target: DOMNode) -> _TargetEntry | None:
        for entry in self._targets:
            if _same_dom_node(entry.target, target):
                return entry
        return None

    def _ensure_entry(self, target: DOMNode) -> _TargetEntry:
        entry = self._find_entry(target)
        if entry is None:
            entry = _TargetEntry(target=target)
            self._targets.append(entry)
        return entry

    def register(self, target: DOMNode, teleport: TeleportElement) -> None:
        entry = self._ensure_entry(target)
        if teleport not in entry.teleports:
            entry.teleports.append(teleport)

    def unregister(self, target: DOMNode, teleport: TeleportElement) -> None:
        entry = self._find_entry(target)
        if entry is None:
            return
        if teleport in entry.teleports:
            entry.teleports.remove(teleport)
        entry.slot_anchors.pop(id(teleport), None)
        if not entry.teleports and not entry.slot_anchors:
            self._targets.remove(entry)

    def shared_target_teleports(self, target: DOMNode) -> list[TeleportElement]:
        entry = self._find_entry(target)
        return list(entry.teleports) if entry is not None else []

    def set_slot_anchors(
        self,
        target: DOMNode,
        teleport: TeleportElement,
        anchors: _SlotAnchors,
    ) -> None:
        entry = self._ensure_entry(target)
        entry.slot_anchors[id(teleport)] = anchors

    def get_slot_anchors(
        self,
        target: DOMNode,
        teleport: TeleportElement,
    ) -> _SlotAnchors | None:
        entry = self._find_entry(target)
        if entry is None:
            return None
        return entry.slot_anchors.get(id(teleport))

    def is_reindexing(self, target: DOMNode) -> bool:
        return any(_same_dom_node(item, target) for item in self._reindexing_targets)

    def enter_reindex(self, target: DOMNode) -> None:
        self._reindexing_targets.append(target)

    def exit_reindex(self, target: DOMNode) -> None:
        for idx in range(len(self._reindexing_targets) - 1, -1, -1):
            if _same_dom_node(self._reindexing_targets[idx], target):
                self._reindexing_targets.pop(idx)
                break

    def enqueue_pending(self, to: str, teleport: TeleportElement) -> int:
        """Record a server-side emission request and return its ordinal.

        Args:
            to: The Teleport's ``to`` selector.
            teleport: The Teleport element whose children are emitted.

        Returns:
            The document-order ordinal assigned to this entry.

        """
        entry = _PendingTeleportEntry(self._next_ordinal, to, teleport)
        self._next_ordinal += 1
        self._pending.append(entry)
        return entry.ordinal

    def take_pending_entries(self) -> list[_PendingTeleportEntry]:
        """Drain and return all pending entries in ordinal order.

        Returns:
            Previously pending entries; the queue is emptied.

        """
        entries = self._pending
        self._pending = []
        return entries

    def reserve_ordinal(self) -> int:
        """Reserve the next hydration ordinal for a client Teleport.

        Returns:
            A monotonically increasing ordinal unique within the context.

        """
        ordinal = self._next_ordinal
        self._next_ordinal += 1
        return ordinal

    def is_consumed(self, ordinal: int) -> bool:
        """Return whether ``ordinal`` has already been claimed.

        Args:
            ordinal: Hydration block ordinal.

        Returns:
            ``True`` when previously claimed via :meth:`mark_consumed`.

        """
        return ordinal in self._consumed

    def mark_consumed(self, ordinal: int) -> None:
        """Mark ``ordinal`` as claimed so it cannot be consumed again.

        Args:
            ordinal: Hydration block ordinal.

        Returns:
            ``None``.

        """
        self._consumed.add(ordinal)


def _collect_mounted_direct_nodes(
    target: DOMNode,
    element: ElementAbstract,
    acc: list[DOMNode],
) -> None:
    if isinstance(element, TeleportElement):
        if element._inline:
            for child in element._children:
                _collect_mounted_direct_nodes(target, child, acc)
            return
        if not _same_dom_node(element._target_node, target):
            node = element._node_cache
            if node is not None and _same_dom_node(node.parentNode, target):
                acc.append(node)
            return
        for child in element._children:
            _collect_mounted_direct_nodes(target, child, acc)
        return
    if isinstance(element, DynamicElement):
        for child in element._children:
            _collect_mounted_direct_nodes(target, child, acc)
        return
    node = element._node_cache
    if node is not None and _same_dom_node(node.parentNode, target):
        acc.append(node)


def _mounted_direct_count(target: DOMNode, element: ElementAbstract) -> int:
    nodes: list[DOMNode] = []
    _collect_mounted_direct_nodes(target, element, nodes)
    return len(nodes)


class _TeleportPropsOptional(TypedDict, total=False):
    ssr: bool


class TeleportProps(_TeleportPropsOptional):
    to: str


def _encode_selector(to: str) -> str:
    """Encode ``to`` selector for safe inclusion in HTML comment data.

    Uses percent-encoding and additionally escapes ``-`` to avoid ``--``
    or trailing ``-`` inside comment data, which would break HTML
    serialization.

    Args:
        to: The ``to`` selector of the teleport.

    Returns:
        Comment-safe percent-encoded selector string.

    """
    return quote(to, safe="").replace("-", "%2D")


def block_start_data(ordinal: int, to: str) -> str:
    """Build the start marker comment data for an emitted block.

    Args:
        ordinal: Document-order ordinal of the teleport.
        to: The ``to`` selector of the teleport.

    Returns:
        Comment data string.

    """
    return f"{_BLOCK_START_PREFIX}{ordinal}:{_encode_selector(to)}"


def block_end_data(ordinal: int) -> str:
    """Build the end marker comment data for an emitted block.

    Args:
        ordinal: Document-order ordinal of the teleport.

    Returns:
        Comment data string.

    """
    return f"{_BLOCK_END_PREFIX}{ordinal}"


def _parse_marker_ordinal(data: str) -> int:
    """Extract the ordinal from a block start marker comment data.

    Args:
        data: Start marker comment data (``wc-teleport-block:<n>:...``).

    Returns:
        The parsed ordinal, or ``-1`` when the data is malformed.

    """
    rest = data[len(_BLOCK_START_PREFIX) :]
    head = rest.split(":", 1)[0]
    try:
        return int(head)
    except ValueError:
        return -1


class TeleportElement(DynamicElement):
    """Element rendering its children inside a remote DOM target.

    The children are mounted into the first element matching the ``to`` CSS
    selector, while an anchor comment node marks the position in the source
    tree (or the children render inline when no target matches). Multiple
    teleports sharing a target render contiguous per-teleport blocks in
    registration order without interleaving, preserving non-teleport target
    siblings via live DOM node anchoring.

    Args:
        props: Mapping holding the ``to`` CSS selector and the optional
            ``ssr`` flag (default ``True``) controlling server-side
            emission of the children into the resolved target.
        *children: Child elements, strings, or reactive values moved to the
            target container.

    Raises:
        ValueError: When the ``to`` selector is not a non-empty static string.

    """

    _ANCHOR_DATA = "webcompy-teleport-anchor"

    def __init__(self, props: TeleportProps, *children: ElementChildren) -> None:
        to: object = props.get("to") if isinstance(props, dict) else None
        if not isinstance(to, str) or not to:
            raise ValueError("Teleport requires 'to' to be a non-empty static string selector.")
        self._to = to
        self._ssr_emit = props.get("ssr", True) is not False
        self._ssr_ordinal = -1
        self._enqueued = False
        self._claimed_slot: int | None = None
        self._target_node: DOMNode | None = None
        self._inline = False
        self._resolved = False
        self._children_rendered = False
        normalized: list[ElementAbstract] = []
        for child in children:
            if child is None:
                continue
            if isinstance(child, (str, SignalBase)):
                normalized.append(TextElement(child))
            else:
                normalized.append(child)
        self._pending_children = normalized
        super().__init__()

    @property
    def _node_count(self) -> int:
        if self._inline:
            return sum(child._node_count for child in self._children)
        return 1

    @property
    def _is_remote_teleport_target(self) -> bool:
        return not self._inline and self._target_node is not None

    def _sync_remote_teleport_target(self) -> None:
        if self._is_remote_teleport_target:
            self._re_index_shared_target()

    def _on_set_parent(self) -> None:
        if self._pending_children:
            for child in self._pending_children:
                child._parent = self
            self._children = self._pending_children
            self._pending_children = []
        else:
            for child in self._children:
                child._parent = self

    def _get_node(self) -> DOMNode:
        if self._target_node is not None:
            return self._target_node
        return self._parent._get_node()

    def _get_anchor_node(self) -> DOMNode:
        if self._node_cache is None:
            self._node_cache = self._init_node()
        return self._node_cache

    def _try_adopt_prerendered_anchor(self) -> DOMNode | None:
        if not is_live_client():
            return None
        existing = self._get_existing_node()
        if existing and _is_unclaimed_prerendered(existing) and self._node_matches_existing(existing):
            self._adopt_node(existing)
            return existing
        return None

    def _init_node(self) -> DOMNode:
        adopted = self._try_adopt_prerendered_anchor()
        if adopted is not None:
            return adopted
        return self._create_node()

    def _create_node(self) -> DOMNode:
        node = inject(DOM_PORT_KEY).create_comment(self._ANCHOR_DATA)
        self._init_new_node(node)
        return node

    def _mount_node(self) -> None:
        node = self._get_anchor_node()
        if not self._mounted:
            parent_node = self._parent._get_node()
            if self._mounted is None:
                if parent_node.childNodes.length <= self._node_idx:
                    parent_node.appendChild(node)
                else:
                    parent_node.insertBefore(node, parent_node.childNodes[self._node_idx])
            elif self._remount_to:
                parent_node.replaceChild(node, self._remount_to)
                self._remount_to = None
            self._mounted = True
        elif _is_null_dom_node(node.parentNode):
            parent_node = self._parent._get_node()
            if parent_node.childNodes.length <= self._node_idx:
                parent_node.appendChild(node)
            else:
                parent_node.insertBefore(node, parent_node.childNodes[self._node_idx])

    def _resolve_target(self) -> None:
        self._resolved = True
        target = inject(DOM_PORT_KEY).query_selector(self._to)
        if target is None:
            logging.warning(f"Teleport target '{self._to}' not found; rendering children inline.")
            self._inline = True
        else:
            self._target_node = target
            registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
            if registry is not None:
                registry.register(target, self)
                if self._ssr_emit and self._ssr_ordinal < 0:
                    self._ssr_ordinal = registry.reserve_ordinal()

    async def _render(self) -> None:
        if not is_live_client():
            self._mount_node()
            if self._ssr_emit and not self._enqueued:
                registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
                if registry is not None:
                    self._enqueued = True
                    registry.enqueue_pending(self._to, self)
            return
        if not self._resolved:
            if self._node_cache is None and self._try_adopt_prerendered_anchor() is not None:
                self._early_claim_ssr_block()
            if not self._resolved:
                self._resolve_target()
        if self._inline:
            if self._node_cache is not None and not _is_null_dom_node(self._node_cache.parentNode):
                self._node_cache.remove()
            if not self._children_rendered:
                self._children_rendered = True
                idx = self._node_idx
                for child in self._children:
                    child._node_idx = idx
                    if child._mounted is None:
                        await child._render()
                    idx += child._node_count
            parent_node = self._parent._get_node()
            idx = self._node_idx
            for child in self._children:
                idx = _position_element_nodes(child, parent_node, idx)
            self._mounted = True
        else:
            self._mount_node()
            if not self._children_rendered:
                target = self._target_node
                if target is None:
                    return
                self._children_rendered = True
                for child in self._children:
                    self._re_index_shared_target()
                    if child._mounted is None:
                        await child._render()
            self._re_index_shared_target()
        self._parent._re_index_children(False)

    def _early_claim_ssr_block(self) -> None:
        if not self._ssr_emit or self._claimed_slot is not None:
            return
        try:
            target = inject(DOM_PORT_KEY).query_selector(self._to)
        except ValueError:
            return
        if target is None:
            return
        self._target_node = target
        registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
        if registry is None:
            return
        registry.register(target, self)
        self._resolved = True
        if self._ssr_ordinal < 0:
            self._ssr_ordinal = registry.reserve_ordinal()
        slot = self._claim_ssr_block(target, registry)
        if slot is None:
            logging.warning(
                f"Teleport SSR block {self._ssr_ordinal} for '{self._to}' not found; mounting via client render."
            )
            return
        registry.mark_consumed(self._ssr_ordinal)
        self._claimed_slot = slot
        following_anchors = self._collect_following_anchors(target, slot)
        preceding_anchor = self._find_preceding_anchor(target, slot)
        registry.set_slot_anchors(
            target,
            self,
            _SlotAnchors(self._ssr_ordinal, following_anchors, preceding_anchor),
        )

    @staticmethod
    def _is_marker_comment(node: DOMNode) -> bool:
        if getattr(node, "nodeType", 0) != 8:
            return False
        data = str(node.textContent or "")
        return data.startswith((_BLOCK_START_PREFIX, _BLOCK_END_PREFIX))

    def _collect_following_anchors(self, target: DOMNode, slot: int) -> list[DOMNode]:
        children = target.childNodes
        anchors: list[DOMNode] = []
        depth = 0
        for index in range(slot, children.length):
            node = children[index]
            if getattr(node, "nodeType", 0) == 8:
                data = str(node.textContent or "")
                if data.startswith(_BLOCK_START_PREFIX):
                    depth += 1
                    continue
                if data.startswith(_BLOCK_END_PREFIX):
                    depth = max(0, depth - 1)
                    continue
            if depth > 0:
                continue
            anchors.append(node)
        return anchors

    def _find_preceding_anchor(self, target: DOMNode, slot: int) -> DOMNode | None:
        children = target.childNodes
        for index in range(min(slot, children.length) - 1, -1, -1):
            node = children[index]
            if self._is_marker_comment(node):
                continue
            return node
        return None

    def _block_start_marker_data(self) -> str:
        return f"{_BLOCK_START_PREFIX}{self._ssr_ordinal}:{_encode_selector(self._to)}"

    def _find_ssr_block_range(self, target: DOMNode, registry: _TeleportTargetRegistry) -> tuple[int, int] | None:
        children = target.childNodes
        start_index: int | None = None
        for index in range(children.length):
            node = children[index]
            if getattr(node, "nodeType", 0) != 8:
                continue
            data = str(node.textContent or "")
            if (
                start_index is None
                and data == self._block_start_marker_data()
                and not registry.is_consumed(self._ssr_ordinal)
            ):
                start_index = index
                continue
            if data == f"{_BLOCK_END_PREFIX}{self._ssr_ordinal}" and start_index is not None:
                return start_index, index
        return None

    def _claim_ssr_block(self, target: DOMNode, registry: _TeleportTargetRegistry) -> int | None:
        found = self._find_ssr_block_range(target, registry)
        if found is None:
            return None
        slot, end = found
        for index in range(end, slot - 1, -1):
            target.removeChild(target.childNodes[index])
        return slot

    def _hydrate_node(self) -> None:
        existing = self._get_existing_node()
        if existing and _is_unclaimed_prerendered(existing) and self._node_matches_existing(existing):
            self._adopt_node(existing)
        else:
            if existing and not getattr(existing, "__webcompy_node__", False):
                existing.remove()
            self._node_cache = self._create_node()
        if not self._children_rendered:
            # The adopted anchor schedules its own render; the post-hydration
            # pass re-renders the tree again, but that second run is a no-op
            # thanks to the _children_rendered/_mounted guards below.
            # Scheduling unconditionally also makes the fresh-anchor path
            # (parser-merged anchors) self-contained instead of relying on the
            # app-level post-hydration render pass.
            self._early_claim_ssr_block()
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
            task = scheduler.schedule(self._render(), render=True)
            self._pending_render_tasks.append((self, task))
            task.add_done_callback(self._on_hydrate_render_done)

    def _node_matches_existing(self, existing: DOMNode) -> bool:
        return existing.nodeName.lower() == "#comment" and (existing.textContent or "") == self._ANCHOR_DATA

    def _adopt_node(self, node: DOMNode) -> None:
        self._node_cache = node
        self._mounted = True
        node.__webcompy_node__ = True

    def _re_index_children(self, recursive: bool = False) -> None:
        if self._inline:
            super()._re_index_children(recursive)
            self._parent._re_index_children(False)
            return
        if self._target_node is None:
            super()._re_index_children(recursive)
            return
        self._re_index_shared_target()

    def _resolve_anchor_index(
        self,
        target: DOMNode,
        teleport: TeleportElement,
        child_nodes: list[DOMNode],
        registry: _TeleportTargetRegistry,
    ) -> int | None:
        anchors = registry.get_slot_anchors(target, teleport)
        if anchors is None:
            return None
        for anchor in anchors.following_anchors:
            idx = _index_of_child(child_nodes, anchor)
            if idx is not None:
                return idx
        if anchors.preceding_anchor is not None:
            prev_idx = _index_of_child(child_nodes, anchors.preceding_anchor)
            if prev_idx is not None:
                return prev_idx + 1
        return None

    def _re_index_shared_target(self) -> None:
        target = self._target_node
        if target is None:
            return
        registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
        if registry is None:
            return
        if registry.is_reindexing(target):
            return
        teleports = registry.shared_target_teleports(target)
        if not teleports:
            return
        registry.enter_reindex(target)
        try:
            child_nodes = [target.childNodes[i] for i in range(target.childNodes.length)]
            first_indices: list[int | None] = []
            end_indices: list[int | None] = []
            for tp in teleports:
                owned: list[DOMNode] = []
                _collect_mounted_direct_nodes(target, tp, owned)
                indices: list[int] = []
                for node in owned:
                    node_idx = _index_of_child(child_nodes, node)
                    if node_idx is not None:
                        indices.append(node_idx)
                if indices:
                    first_indices.append(min(indices))
                    end_indices.append(max(indices) + 1)
                else:
                    first_indices.append(None)
                    end_indices.append(None)

            for i, tp in enumerate(teleports):
                first_idx = first_indices[i]
                if first_idx is not None:
                    base = first_idx
                else:
                    preceding_end: int | None = None
                    for k in range(i - 1, -1, -1):
                        if end_indices[k] is not None:
                            preceding_end = end_indices[k]
                            break
                    following_start: int | None = None
                    for j in range(i + 1, len(teleports)):
                        if first_indices[j] is not None:
                            following_start = first_indices[j]
                            break
                    anchor_idx = self._resolve_anchor_index(target, tp, child_nodes, registry)
                    if anchor_idx is not None:
                        base = anchor_idx
                        if preceding_end is not None:
                            base = max(base, preceding_end)
                        if following_start is not None:
                            base = min(base, following_start)
                    elif preceding_end is not None:
                        base = preceding_end
                    elif following_start is not None:
                        base = following_start
                    else:
                        base = len(child_nodes)

                idx = base
                for child in tp._children:
                    child._node_idx = idx
                    idx += _mounted_direct_count(target, child)
                for child in tp._children:
                    if isinstance(child, DynamicElement) and (not isinstance(child, TeleportElement) or child._inline):
                        child._re_index_children(True)
        finally:
            registry.exit_reindex(target)

    def _remove_element(self, recursive: bool = True, remove_node: bool = True) -> None:
        self._cancel_pending_render_tasks()
        for callback_node in self._callback_nodes:
            consumer_destroy(callback_node)
        if remove_node and self._node_cache is not None:
            self._node_cache.remove()
        self._clear_node_cache(False)
        self.__purge_signal_members__()
        if recursive:
            for child in self._children:
                child._remove_element(True, True)
        if self._ssr_emit:
            registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
            if registry is not None:
                self._sweep_unconsumed_block(registry)
        target = self._target_node
        if target is not None:
            registry = cast("_TeleportTargetRegistry", inject(_TELEPORT_REGISTRY_KEY, default=None))
            if registry is not None:
                registry.unregister(target, self)
            self._re_index_shared_target()

    def _sweep_unconsumed_block(self, registry: _TeleportTargetRegistry) -> None:
        if not self._ssr_emit:
            return
        try:
            target = inject(DOM_PORT_KEY).query_selector(self._to)
        except ValueError:
            return
        if target is None:
            target = self._target_node
        if target is None:
            return
        if self._ssr_ordinal >= 0:
            if registry.is_consumed(self._ssr_ordinal):
                return
            found = self._find_ssr_block_range(target, registry)
            if found is not None:
                slot, end = found
                for index in range(end, slot - 1, -1):
                    target.removeChild(target.childNodes[index])
                registry.mark_consumed(self._ssr_ordinal)
            return
        expected_suffix = f":{_encode_selector(self._to)}"
        children = target.childNodes
        candidates: list[tuple[int, int, int]] = []
        start_index: int | None = None
        start_ordinal: int | None = None
        for index in range(children.length):
            node = children[index]
            if getattr(node, "nodeType", 0) != 8:
                continue
            data = str(node.textContent or "")
            if (
                start_index is None
                and data.startswith(_BLOCK_START_PREFIX)
                and data.endswith(expected_suffix)
                and not registry.is_consumed(_parse_marker_ordinal(data))
            ):
                start_index = index
                start_ordinal = _parse_marker_ordinal(data)
                continue
            if start_index is not None and start_ordinal is not None and data == f"{_BLOCK_END_PREFIX}{start_ordinal}":
                candidates.append((start_index, index, start_ordinal))
                start_index = None
                start_ordinal = None
        if len(candidates) != 1:
            return
        start_index, end_index, start_ordinal = candidates[0]
        for remove_index in range(end_index, start_index - 1, -1):
            target.removeChild(children[remove_index])
        registry.mark_consumed(start_ordinal)


Teleport = TeleportElement
