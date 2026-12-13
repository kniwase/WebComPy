"""UI IR / JSONL v1 protocol constants, opcode codecs, and structured errors."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

PROTOCOL_VERSION: Final[int] = 1
"""Wire version number of the remote UI IR / JSONL protocol."""

TARGET_HEAD: Final[str] = "__head__"
"""Reserved node identifier addressing ``document.head``."""

TARGET_BODY: Final[str] = "__body__"
"""Reserved node identifier addressing ``document.body``."""

TARGET_DOCUMENT: Final[str] = "__doc__"
"""Reserved target identifier addressing ``document``."""

TARGET_WINDOW: Final[str] = "__win__"
"""Reserved target identifier addressing ``window``."""

RESERVED_TARGET_IDS: Final[frozenset[str]] = frozenset({TARGET_HEAD, TARGET_BODY, TARGET_DOCUMENT, TARGET_WINDOW})
"""Frozen set of reserved remote target identifiers."""

EVENT_FLAG_PREVENT_DEFAULT: Final[int] = 1
"""Listener bitflag requesting synchronous ``event.preventDefault()`` on the host."""

EVENT_FLAG_STOP_PROPAGATION: Final[int] = 2
"""Listener bitflag requesting synchronous ``event.stopPropagation()`` on the host."""

EVENT_FLAG_CAPTURE: Final[int] = 4
"""Listener bitflag requesting capture-phase DOM event registration."""

EVENT_FLAG_AT_TARGET_ONLY: Final[int] = 8
"""Listener bitflag ignoring bubbled events where ``event.target !== currentTarget``."""

VALID_OPCODES: Final[frozenset[str]] = frozenset(
    {
        "cr",
        "ct",
        "cc",
        "sp",
        "ins",
        "rm",
        "clr",
        "at",
        "pr",
        "tx",
        "on",
        "off",
        "call",
        "title",
        "nav",
        "ck",
        "st_set",
        "st_rm",
        "scroll_mode",
        "scroll_to",
        "ce_def",
        "ce_bind",
        "ce_unbind",
    }
)
"""Closed set of allowed UI IR JSONL opcodes (intentionally excluding ``innerHTML``)."""

REFLECTED_PROPS: Final[frozenset[str]] = frozenset(
    {
        "value",
        "checked",
        "disabled",
        "selected",
        "indeterminate",
        "selectedIndex",
    }
)
"""DOM property names synchronized via ``pr`` opcodes and input event captures."""

IMPERATIVE_METHODS: Final[frozenset[str]] = frozenset({"focus", "blur", "click", "scrollIntoView"})
"""Allowed imperative DOM element method names dispatched via ``call`` opcodes."""


@dataclass(frozen=True)
class RemoteDOMError:
    """Structured error report emitted by the main-thread DOM patch applier.

    Attributes:
        batch_id: Monotonic identifier of the patch batch that failed.
        op_index: Zero-based index of the failing JSONL line within the batch.
        op: Opcode name that caused the failure.
        name: Short error category or exception class name (e.g. ``SecurityError``).
        message: Human-readable failure description from the host runtime.

    """

    batch_id: int
    op_index: int
    op: str
    name: str
    message: str


def op_create_element(node_id: str, tag: str, namespace: str | None = None) -> list[Any]:
    """Build a ``cr`` opcode creating a DOM element.

    Args:
        node_id: Worker-allocated node identifier.
        tag: HTML, SVG, or MathML element tag name.
        namespace: Optional foreign element namespace key (``"svg"`` or
            ``"math"``), or ``None`` for standard HTML elements.

    Returns:
        Encoded ``cr`` opcode list.

    """
    if namespace is not None:
        return ["cr", node_id, tag, namespace]
    return ["cr", node_id, tag]


def op_create_text(node_id: str, text: str) -> list[Any]:
    """Build a ``ct`` opcode creating a DOM text node.

    Args:
        node_id: Worker-allocated node identifier.
        text: Initial text content.

    Returns:
        Encoded ``ct`` opcode list.

    """
    return ["ct", node_id, text]


def op_create_comment(node_id: str, data: str) -> list[Any]:
    """Build a ``cc`` opcode creating a DOM comment node.

    Args:
        node_id: Worker-allocated node identifier.
        data: Comment node data.

    Returns:
        Encoded ``cc`` opcode list.

    """
    return ["cc", node_id, data]


def op_split_text(node_id: str, new_node_id: str, utf16_offset: int) -> list[Any]:
    """Build an ``sp`` opcode splitting a text node at a UTF-16 code-unit offset.

    Args:
        node_id: Identifier of the text node being split.
        new_node_id: Identifier allocated for the trailing split text node.
        utf16_offset: UTF-16 code-unit offset at which to split.

    Returns:
        Encoded ``sp`` opcode list.

    """
    return ["sp", node_id, new_node_id, utf16_offset]


def op_insert(parent_id: str, node_id: str, before_id: str | None = None) -> list[Any]:
    """Build an ``ins`` opcode inserting or appending ``node_id`` under ``parent_id``.

    Args:
        parent_id: Identifier of the destination parent node.
        node_id: Identifier of the child node to insert or move.
        before_id: Optional sibling identifier to insert before, or ``None`` to append.

    Returns:
        Encoded ``ins`` opcode list.

    """
    return ["ins", parent_id, node_id, before_id]


def op_remove(node_id: str) -> list[Any]:
    """Build an ``rm`` opcode removing ``node_id`` from the DOM tree.

    Args:
        node_id: Identifier of the node to remove.

    Returns:
        Encoded ``rm`` opcode list.

    """
    return ["rm", node_id]


def op_clear(node_id: str) -> list[Any]:
    """Build a ``clr`` opcode clearing all children of ``node_id``.

    Args:
        node_id: Identifier of the element whose children are cleared.

    Returns:
        Encoded ``clr`` opcode list.

    """
    return ["clr", node_id]


def op_set_attr(node_id: str, name: str, value: str | None) -> list[Any]:
    """Build an ``at`` opcode setting or removing an attribute.

    Args:
        node_id: Target element identifier.
        name: Attribute name.
        value: Attribute value string, or ``None`` to remove the attribute.

    Returns:
        Encoded ``at`` opcode list.

    """
    return ["at", node_id, name, value]


def op_set_prop(node_id: str, prop: str, value: Any, input_seq: int | None = None) -> list[Any]:
    """Build a ``pr`` opcode assigning a reflected DOM property.

    Args:
        node_id: Target element identifier.
        prop: Reflected property name in :data:`REFLECTED_PROPS`.
        value: Property value to assign.
        input_seq: Optional latest host input sequence acknowledged by the
            worker when emitting a ``value`` property update.

    Returns:
        Encoded ``pr`` opcode list.

    Raises:
        ValueError: If ``prop`` is not in :data:`REFLECTED_PROPS`.

    """
    if prop not in REFLECTED_PROPS:
        raise ValueError(f"Unsupported reflected property: {prop!r}")
    if prop == "value" and input_seq is not None:
        return ["pr", node_id, prop, value, int(input_seq)]
    return ["pr", node_id, prop, value]


def op_set_text(node_id: str, text: str) -> list[Any]:
    """Build a ``tx`` opcode setting plain text or comment content.

    Args:
        node_id: Target node identifier.
        text: New plain-text string value.

    Returns:
        Encoded ``tx`` opcode list.

    """
    return ["tx", node_id, text]


def op_add_listener(
    target_id: str,
    event_type: str,
    flags: int,
    handler_id: str,
    capture_props: Sequence[str] = (),
    prevent_keys: Sequence[Mapping[str, Any]] | None = None,
) -> list[Any]:
    """Build an ``on`` opcode registering a DOM, document, or window event listener.

    Args:
        target_id: Node identifier or reserved target (``"__doc__"`` / ``"__win__"``).
        event_type: DOM event name (e.g. ``"click"``, ``"input"``).
        flags: Bitmask of :data:`EVENT_FLAG_PREVENT_DEFAULT`,
            :data:`EVENT_FLAG_STOP_PROPAGATION`, and :data:`EVENT_FLAG_CAPTURE`.
        handler_id: Unique worker handler correlation identifier.
        capture_props: Target node property names captured on the host before dispatch.
        prevent_keys: Optional sequence of key-conditional synchronous
            ``preventDefault`` rule dictionaries evaluated on the host thread.

    Returns:
        Encoded ``on`` opcode list.

    """
    if prevent_keys:
        return [
            "on",
            target_id,
            event_type,
            flags,
            handler_id,
            list(capture_props),
            [dict(rule) for rule in prevent_keys],
        ]
    return ["on", target_id, event_type, flags, handler_id, list(capture_props)]


def op_remove_listener(target_id: str, event_type: str, handler_id: str) -> list[Any]:
    """Build an ``off`` opcode removing a previously registered listener.

    Args:
        target_id: Node identifier or reserved target.
        event_type: Registered DOM event name.
        handler_id: Handler correlation identifier passed to :func:`op_add_listener`.

    Returns:
        Encoded ``off`` opcode list.

    """
    return ["off", target_id, event_type, handler_id]


def op_call(node_id: str, method: str, args: Sequence[Any] = ()) -> list[Any]:
    """Build a ``call`` opcode invoking an allowed imperative method on a node.

    Args:
        node_id: Target node identifier.
        method: Allowed method name in :data:`IMPERATIVE_METHODS`.
        args: Positional arguments forwarded to the host method.

    Returns:
        Encoded ``call`` opcode list.

    Raises:
        ValueError: If ``method`` is not in :data:`IMPERATIVE_METHODS`.

    """
    if method not in IMPERATIVE_METHODS:
        raise ValueError(f"Unsupported imperative method: {method!r}")
    return ["call", node_id, method, list(args)]


def op_title(title: str) -> list[Any]:
    """Build a ``title`` opcode updating ``document.title``.

    Args:
        title: Document title string.

    Returns:
        Encoded ``title`` opcode list.

    """
    return ["title", title]


def op_nav(action: str, url: str, state: dict[str, Any] | None = None) -> list[Any]:
    """Build a ``nav`` opcode driving browser history navigation.

    Args:
        action: Either ``"push"`` or ``"replace"``.
        url: Target URL string formatted for the router mode.
        state: Optional JSON-serializable history state mapping.

    Returns:
        Encoded ``nav`` opcode list.

    Raises:
        ValueError: If ``action`` is neither ``"push"`` nor ``"replace"``.

    """
    if action not in ("push", "replace"):
        raise ValueError(f"Unsupported navigation action: {action!r}")
    return ["nav", action, url, state]


def op_cookie_set(cookie_string: str) -> list[Any]:
    """Build a ``ck`` opcode assigning a serialized cookie string on ``document.cookie``.

    Args:
        cookie_string: Formatted ``name=value; ...`` cookie assignment string.

    Returns:
        Encoded ``ck`` opcode list.

    """
    return ["ck", cookie_string]


def op_storage_set(area: str, key: str, value: str) -> list[Any]:
    """Build an ``st_set`` opcode persisting a key/value pair in Web Storage.

    Args:
        area: Storage area (``"local"`` or ``"session"``).
        key: Storage key name.
        value: Serialized string value.

    Returns:
        Encoded ``st_set`` opcode list.

    Raises:
        ValueError: If ``area`` is neither ``"local"`` nor ``"session"``.

    """
    if area not in ("local", "session"):
        raise ValueError(f"Unsupported storage area: {area!r}")
    return ["st_set", area, key, value]


def op_storage_remove(area: str, key: str) -> list[Any]:
    """Build an ``st_rm`` opcode deleting a key from Web Storage.

    Args:
        area: Storage area (``"local"`` or ``"session"``).
        key: Storage key name.

    Returns:
        Encoded ``st_rm`` opcode list.

    Raises:
        ValueError: If ``area`` is neither ``"local"`` nor ``"session"``.

    """
    if area not in ("local", "session"):
        raise ValueError(f"Unsupported storage area: {area!r}")
    return ["st_rm", area, key]


def make_storage_listen_message(enabled: bool) -> dict[str, Any]:
    """Build a ``storage_listen`` control message toggling cross-tab storage forwarding.

    Args:
        enabled: ``True`` to attach the host ``storage`` listener, ``False``
            to detach it when no worker subscribers remain.

    Returns:
        Dictionary representing the outbound ``storage_listen`` envelope.

    """
    return {"type": "storage_listen", "enabled": bool(enabled)}


def make_clipboard_write_message(req_id: int, text: str) -> dict[str, Any]:
    """Build a ``clipboard_write`` control message requesting ``navigator.clipboard.writeText``.

    Args:
        req_id: Worker-allocated integer correlation identifier matched in ``clipboard_ack``.
        text: Text string to copy to the system clipboard.

    Returns:
        Dictionary representing the outbound ``clipboard_write`` envelope.

    """
    return {"type": "clipboard_write", "req_id": int(req_id), "text": text}


def make_download_message(filename: str, mime_type: str, buffer: Any) -> dict[str, Any]:
    """Build a ``download`` control message triggering a file download on the host.

    Args:
        filename: Suggested download filename passed to ``<a download>``.
        mime_type: MIME type for the constructed ``Blob``.
        buffer: Binary payload or transferable ``ArrayBuffer`` backing the download.

    Returns:
        Dictionary representing the outbound ``download`` envelope.

    """
    return {
        "type": "download",
        "filename": filename,
        "mime_type": mime_type,
        "buffer": buffer,
    }


def op_scroll_mode(mode: str) -> list[Any]:
    """Build a ``scroll_mode`` opcode setting ``history.scrollRestoration``.

    Args:
        mode: Scroll restoration mode (only ``"manual"`` is supported).

    Returns:
        Encoded ``scroll_mode`` opcode list.

    Raises:
        ValueError: If ``mode`` is not ``"manual"``.

    """
    if mode != "manual":
        raise ValueError(f"Unsupported scroll mode: {mode!r}")
    return ["scroll_mode", mode]


def op_scroll_to(x: int, y: int, max_attempts: int, nav_seq: int) -> list[Any]:
    """Build a ``scroll_to`` opcode scheduling bounded macro-task window scrolling.

    Args:
        x: Horizontal target scroll offset in pixels.
        y: Vertical target scroll offset in pixels.
        max_attempts: Maximum bounded retry attempts when document height is growing.
        nav_seq: Monotonic navigation sequence counter superseding stale retries.

    Returns:
        Encoded ``scroll_to`` opcode list.

    """
    return ["scroll_to", int(x), int(y), int(max_attempts), int(nav_seq)]


def op_ce_define(name: str, observed_attributes: Sequence[str] = ()) -> list[Any]:
    """Build a ``ce_def`` opcode defining a Light DOM custom element without ``eval()``.

    Args:
        name: Hyphenated custom element tag name.
        observed_attributes: Attribute names observed on instances.

    Returns:
        Encoded ``ce_def`` opcode list.

    """
    return ["ce_def", name, list(observed_attributes)]


def op_ce_bind(node_id: str, binding_id: int, observed_attributes: Sequence[str] = ()) -> list[Any]:
    """Build a ``ce_bind`` opcode attaching lifecycle/attribute observers to a host element.

    Args:
        node_id: Target shadow element identifier.
        binding_id: Worker-allocated integer binding correlation identifier.
        observed_attributes: Observed HTML attribute names for ``ce_ev`` filtering.

    Returns:
        Encoded ``ce_bind`` opcode list.

    """
    return ["ce_bind", node_id, int(binding_id), list(observed_attributes)]


def op_ce_unbind(node_id: str, binding_id: int) -> list[Any]:
    """Build a ``ce_unbind`` opcode detaching lifecycle observers for ``binding_id``.

    Args:
        node_id: Target shadow element identifier.
        binding_id: Binding correlation identifier passed to :func:`op_ce_bind`.

    Returns:
        Encoded ``ce_unbind`` opcode list.

    """
    return ["ce_unbind", node_id, int(binding_id)]


def make_raf2_message(req_id: int) -> dict[str, Any]:
    """Build a ``raf2`` control message requesting a main-thread double-rAF tick.

    Args:
        req_id: Worker-allocated integer request identifier echoed in ``raf2_done``.

    Returns:
        Dictionary representing the outbound ``raf2`` envelope.

    """
    return {"type": "raf2", "req_id": int(req_id)}


def make_q_style_message(req_id: int, nid: str) -> dict[str, Any]:
    """Build a ``q_style`` control message inspecting host computed transition styles.

    Args:
        req_id: Worker-allocated integer request identifier echoed in ``q_style_res``.
        nid: Target DOM node identifier on the host renderer.

    Returns:
        Dictionary representing the outbound ``q_style`` envelope.

    """
    return {"type": "q_style", "req_id": int(req_id), "nid": nid}


def make_q_rect_message(req_id: int, nid: str) -> dict[str, Any]:
    """Build a ``q_rect`` control message querying host ``getBoundingClientRect()``.

    Args:
        req_id: Worker-allocated integer request identifier echoed in ``q_rect_res``.
        nid: Target DOM node identifier on the host renderer.

    Returns:
        Dictionary representing the outbound ``q_rect`` envelope.

    """
    return {"type": "q_rect", "req_id": int(req_id), "nid": nid}


def encode_patch_jsonl(ops: Sequence[Sequence[Any]]) -> str:
    """Serialize a sequence of UI IR operations into validated JSONL lines.

    Args:
        ops: Sequence of instruction lists beginning with a valid opcode.

    Returns:
        Newline-delimited JSON string of validated instructions.

    Raises:
        ValueError: If an operation is empty or carries an opcode outside
            :data:`VALID_OPCODES`.

    """
    lines: list[str] = []
    for op in ops:
        if not op:
            raise ValueError("UI IR operation cannot be empty")
        opcode = op[0]
        if not isinstance(opcode, str) or opcode not in VALID_OPCODES:
            raise ValueError(f"Unsupported UI IR opcode: {opcode!r}")
        lines.append(json.dumps(list(op), separators=(",", ":"), ensure_ascii=False))
    return "\n".join(lines)


def decode_patch_jsonl(jsonl: str) -> list[list[Any]]:
    """Parse and validate a JSONL patch payload into UI IR instruction lists.

    Args:
        jsonl: Newline-delimited JSON string produced by :func:`encode_patch_jsonl`.

    Returns:
        Decoded list of validated instruction lists.

    Raises:
        ValueError: If any line is invalid JSON, not a non-empty list, or
            uses an opcode outside :data:`VALID_OPCODES`.

    """
    ops: list[list[Any]] = []
    for raw_line in jsonl.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed UI IR JSONL line: {exc}") from exc
        if not isinstance(parsed, list) or not parsed:
            raise ValueError("UI IR JSONL line must decode to a non-empty list")
        opcode = parsed[0]
        if not isinstance(opcode, str) or opcode not in VALID_OPCODES:
            raise ValueError(f"Unsupported UI IR opcode: {opcode!r}")
        ops.append(parsed)
    return ops


def make_patch_message(batch_id: int, ops: Sequence[Sequence[Any]]) -> dict[str, Any]:
    """Wrap encoded UI IR operations in a ``patch`` control envelope.

    Args:
        batch_id: Monotonically increasing batch identifier.
        ops: Sequence of UI IR instruction lists to encode.

    Returns:
        Dictionary representing the outbound ``patch`` envelope.

    """
    return {
        "type": "patch",
        "batch_id": batch_id,
        "jsonl": encode_patch_jsonl(ops),
    }


def parse_dom_error(payload: Mapping[str, Any]) -> RemoteDOMError:
    """Convert an inbound ``dom_err`` control payload into :class:`RemoteDOMError`.

    Args:
        payload: Inbound ``dom_err`` mapping delivered by the host transport.

    Returns:
        Parsed :class:`RemoteDOMError` instance.

    """
    raw_batch = payload.get("batch_id", 0)
    raw_index = payload.get("op_index", 0)
    batch_id = int(raw_batch) if isinstance(raw_batch, (int, float)) and not isinstance(raw_batch, bool) else 0
    op_index = int(raw_index) if isinstance(raw_index, (int, float)) and not isinstance(raw_index, bool) else 0
    return RemoteDOMError(
        batch_id=batch_id,
        op_index=op_index,
        op=str(payload.get("op", "")),
        name=str(payload.get("name", "Error")),
        message=str(payload.get("message", "")),
    )
