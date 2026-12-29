"""Headless JsonViewer component rendering a collapsible JSON tree."""

from __future__ import annotations

import contextlib
import json
import math
from collections.abc import Mapping
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.elements.types._text import TextElement
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["JsonViewer", "JsonViewerProps"]


class JsonViewerProps(TypedDict, total=False):
    """Props accepted by the headless ``JsonViewer`` component."""

    data: Any
    expand_depth: int
    copyable: bool
    root_name: str | None
    cls: ClassValue
    cls_node: ClassValue
    cls_key: ClassValue
    cls_value: ClassValue
    cls_toggle: ClassValue
    cls_copy: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-json-viewer"
_NODE_CLASS = "webcompy-headless-json-viewer-node"
_KEY_CLASS = "webcompy-headless-json-viewer-key"
_VALUE_CLASS = "webcompy-headless-json-viewer-value"
_TOGGLE_CLASS = "webcompy-headless-json-viewer-toggle"
_COPY_CLASS = "webcompy-headless-json-viewer-copy"
_MAX_JSON_DEPTH = 64


def _safe_type_name(value: Any) -> str:
    """Return a safe type name for a value.

    Args:
        value: Value whose type name is needed.

    Returns:
        The type name, or ``"object"`` when it cannot be read safely.

    """
    try:
        name = type(value).__name__
    except Exception:
        return "object"
    return name if isinstance(name, str) and name else "object"


def _safe_text(value: Any) -> str:
    """Convert a value to text without raising.

    Args:
        value: Value to convert.

    Returns:
        The string or repr of the value, or deterministic fallback
        text when both raise.

    """
    try:
        return str(value)
    except Exception:
        pass
    try:
        return repr(value)
    except Exception:
        return f"[Non-JSON {_safe_type_name(value)}]"


def _fallback_text(value: Any) -> str:
    """Return deterministic fallback text for a non-JSON value.

    Args:
        value: Non-JSON value to describe.

    Returns:
        Deterministic fallback text that never raises.

    """
    value_type = type(value)
    try:
        uses_default_str = getattr(value_type, "__str__", None) is object.__str__
        uses_default_repr = getattr(value_type, "__repr__", None) is object.__repr__
    except Exception:
        uses_default_str = False
        uses_default_repr = False
    if uses_default_str and uses_default_repr:
        return f"[Non-JSON {_safe_type_name(value)}]"
    return _safe_text(value)


def _scalar_text(value: Any) -> str:
    """Return display text for a scalar or non-JSON value.

    Args:
        value: Scalar or fallback value.

    Returns:
        The JSON-style display text for the value.

    """
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return _safe_text(value)
    return _fallback_text(value)


def _key_text(key: Any) -> str:
    """Return display text for a mapping key.

    Args:
        key: Mapping key to display.

    Returns:
        The key rendered as text.

    """
    if isinstance(key, str):
        return key
    if key is None:
        return "null"
    if isinstance(key, bool):
        return "true" if key else "false"
    if isinstance(key, (int, float)):
        return _safe_text(key)
    return _fallback_text(key)


def _safe_default(value: Any) -> str:
    """Return a safe JSON fallback string for a non-JSON value.

    Args:
        value: Non-JSON value passed to the JSON encoder.

    Returns:
        A string describing the value without raising.

    """
    return _fallback_text(value)


def _convert_for_copy(value: Any, ancestors: frozenset[int], depth: int) -> Any:
    """Convert a value into a JSON-serializable structure safely.

    Args:
        value: Value to convert.
        ancestors: Identifiers of container ancestors on the current path.
        depth: Current nesting depth.

    Returns:
        A JSON-serializable value with cycles and non-JSON values
        replaced by deterministic fallback strings.

    """
    if depth >= _MAX_JSON_DEPTH:
        return "[Max depth exceeded]"
    value = _read_value(value)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Mapping):
        if id(value) in ancestors:
            return "[Circular]"
        child_ancestors = ancestors | {id(value)}
        converted: dict[Any, Any] = {}
        try:
            items = list(value.items())
        except Exception:
            return _fallback_text(value)
        for key, item_value in items:
            if isinstance(key, float) and not math.isfinite(key):
                converted_key: Any = _key_text(key)
            elif key is None or isinstance(key, (str, int, float, bool)):
                converted_key = key
            else:
                converted_key = _key_text(key)
            converted[converted_key] = _convert_for_copy(item_value, child_ancestors, depth + 1)
        return converted
    if isinstance(value, (list, tuple)):
        if id(value) in ancestors:
            return "[Circular]"
        child_ancestors = ancestors | {id(value)}
        try:
            items_list = list(value)
        except Exception:
            return _fallback_text(value)
        return [_convert_for_copy(item_value, child_ancestors, depth + 1) for item_value in items_list]
    return _safe_default(value)


def _safe_json_text(data: Any) -> str:
    """Serialize a value to JSON text without raising.

    Args:
        data: Value to serialize.

    Returns:
        JSON text with cycles and non-JSON values replaced by
        deterministic fallback strings.

    """
    converted = _convert_for_copy(data, frozenset(), 0)
    try:
        return json.dumps(converted, ensure_ascii=False, allow_nan=False, default=_safe_default)
    except Exception:
        return _safe_text(converted)


def _read_value(raw: Any) -> Any:
    """Return the current value of a plain value or signal.

    Args:
        raw: Plain value or ``SignalBase``.

    Returns:
        The unwrapped current value.

    """
    return raw.value if isinstance(raw, SignalBase) else raw


def _read_bool(raw: Any, default: bool = False) -> bool:
    """Read a boolean prop as a boolean.

    Args:
        raw: Plain boolean or signal holding a boolean.
        default: Value used when the prop is ``None``.

    Returns:
        The boolean value.

    """
    value = _read_value(raw)
    if value is None:
        return default
    return bool(value)


@define_component(custom_element_name="headless-json-viewer")
def JsonViewer(context: ComponentContext[JsonViewerProps]) -> Any:
    """Render a collapsible JSON tree from the ``data`` prop.

    Mapping and sequence values render as a ``role="tree"`` viewer
    whose nodes start expanded when their depth is below
    ``expand_depth`` and can be toggled individually afterwards.
    Keys and string values render strictly as text, circular
    references and excessively deep or non-JSON values render
    deterministic fallback text without raising, and the copy
    action writes a safely serialized JSON text through the
    clipboard port. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the JSON viewer props.

    Returns:
        The rendered headless JSON viewer element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    data_raw: Any = props.get("data", None)
    expand_depth_raw: Any = props.get("expand_depth", 1)
    copyable_raw: Any = props.get("copyable", True)
    root_name_raw: Any = props.get("root_name", None)

    overrides_state: Signal[dict[str, bool]] = Signal({})
    version_state: Signal[int] = Signal(0)
    version_counter = [0]
    copy_state: Signal[str] = Signal("idle")
    status_message: Signal[str] = Signal("")

    consumers: list[Any] = []
    computeds: list[Any] = []
    generation = [0]
    destroyed = [False]

    def _bump_version() -> None:
        """Advance the monotonic render version."""
        version_counter[0] += 1
        version_state.value = version_counter[0]

    def _on_data_change(_value: Any = None) -> None:
        """Rebuild the tree for new data and reset viewer state.

        Args:
            _value: New data value reported by the observed signal.

        """
        del _value
        generation[0] += 1
        overrides_state.value = {}
        copy_state.value = "idle"
        status_message.value = ""
        _bump_version()

    def _on_prop_change(_value: Any = None) -> None:
        """Rebuild the tree for a changed viewer prop.

        Args:
            _value: New prop value reported by the observed signal.

        """
        del _value
        _bump_version()

    if isinstance(data_raw, SignalBase):
        consumers.append(data_raw.on_after_updating(_on_data_change))
    if isinstance(expand_depth_raw, SignalBase):
        consumers.append(expand_depth_raw.on_after_updating(_on_prop_change))
    if isinstance(root_name_raw, SignalBase):
        consumers.append(root_name_raw.on_after_updating(_on_prop_change))
    if isinstance(copyable_raw, SignalBase):
        consumers.append(copyable_raw.on_after_updating(_on_prop_change))

    def _read_expand_depth() -> int:
        """Read the effective expand depth.

        Returns:
            The expand depth as an integer, defaulting to ``1``.

        """
        raw_value = _read_value(expand_depth_raw)
        if raw_value is None:
            return 1
        try:
            return int(raw_value)
        except Exception:
            return 1

    def _read_root_name() -> str | None:
        """Read the effective root name.

        Returns:
            The root name text, or ``None`` when unset or empty.

        """
        raw_value = _read_value(root_name_raw)
        if raw_value is None:
            return None
        text_value = raw_value if isinstance(raw_value, str) else _safe_text(raw_value)
        return text_value if text_value else None

    def _is_expanded(path_str: str, depth: int) -> bool:
        """Report whether a container node starts or stays expanded.

        Args:
            path_str: Stable path key for the node.
            depth: Depth of the node in the tree.

        Returns:
            Whether the node is expanded.

        """
        overrides = overrides_state.value
        if isinstance(overrides, Mapping) and path_str in overrides:
            return bool(overrides[path_str])
        return depth < _read_expand_depth()

    versions = use_computed(lambda: [version_state.value])
    computeds.append(versions)
    copy_state_value = use_computed(lambda: copy_state.value)
    computeds.append(copy_state_value)
    status_text_value = use_computed(lambda: status_message.value)
    computeds.append(status_text_value)
    copyable_value = use_computed(lambda: _read_bool(copyable_raw, True))
    computeds.append(copyable_value)

    def _on_destroy() -> None:
        """Destroy signal observers and computeds owned by this component."""
        destroyed[0] = True
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        for computed in computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)

    _register_before_destroy_chained(_on_destroy)

    def _make_toggle_handler(path_str: str, expanded: bool) -> Any:
        """Build a toggle handler for one container node.

        Args:
            path_str: Stable path key for the node.
            expanded: Expanded state captured at build time.

        Returns:
            A click handler flipping the node override and rebuilding.

        """

        def _on_toggle(_event_obj: Any = None) -> None:
            """Toggle the captured node and schedule a rebuild.

            Args:
                _event_obj: DOM event passed by the click handler.

            """
            del _event_obj
            new_overrides = dict(overrides_state.value)
            new_overrides[path_str] = not expanded
            overrides_state.value = new_overrides
            _bump_version()

        return _on_toggle

    def _key_element(label: str) -> Any:
        """Build the key element for one node.

        Args:
            label: Key text for the node.

        Returns:
            The rendered key element.

        """
        return create_element(
            "span",
            {"class": cls_attr(_KEY_CLASS, props.get("cls_key", None))},
            TextElement(f'"{label}": '),
        )

    def _value_element(text_value: str) -> Any:
        """Build the value element for one node.

        Args:
            text_value: Display text for the value.

        Returns:
            The rendered value element.

        """
        return create_element(
            "span",
            {"class": cls_attr(_VALUE_CLASS, props.get("cls_value", None))},
            TextElement(text_value),
        )

    def _toggle_element(label: str | None, path_str: str, expanded: bool) -> Any:
        """Build the toggle button for one container node.

        Args:
            label: Key text for the node, or ``None`` for the root.
            path_str: Stable path key for the node.
            expanded: Current expanded state of the node.

        Returns:
            The rendered toggle button element.

        """
        toggle_label = f"Toggle {label}" if label else "Toggle root"
        return create_element(
            "button",
            {
                "type": "button",
                "aria-expanded": "true" if expanded else "false",
                "aria-label": toggle_label,
                "title": toggle_label,
                "class": cls_attr(_TOGGLE_CLASS, props.get("cls_toggle", None)),
                event("click"): _make_toggle_handler(path_str, expanded),
            },
            TextElement("-" if expanded else "+"),
        )

    def _build_node(
        value: Any,
        label: str | None,
        path: tuple[Any, ...],
        depth: int,
        ancestors: frozenset[int],
    ) -> Any:
        """Build one node of the JSON tree.

        Args:
            value: Value rendered by this node.
            label: Key text for this node, or ``None`` for an unnamed root.
            path: Path of this node from the root.
            depth: Depth of this node in the tree.
            ancestors: Identifiers of container ancestors on the current path.

        Returns:
            The rendered node element.

        """
        path_str = repr(path)
        node_class = cls_attr(_NODE_CLASS, props.get("cls_node", None))
        value = _read_value(value)
        is_mapping = isinstance(value, Mapping)
        is_sequence = isinstance(value, (list, tuple))
        is_container = is_mapping or is_sequence
        children: list[Any] = []
        if is_container and id(value) in ancestors:
            if label is not None:
                children.append(_key_element(label))
            children.append(_value_element("[Circular]"))
            return create_element("div", {"class": node_class, "role": "treeitem"}, *children)
        if is_container and depth >= _MAX_JSON_DEPTH:
            if label is not None:
                children.append(_key_element(label))
            children.append(_value_element("[Max depth exceeded]"))
            return create_element("div", {"class": node_class, "role": "treeitem"}, *children)
        if is_container:
            if is_mapping:
                try:
                    entries: list[tuple[Any, Any]] = list(value.items())
                except Exception:
                    fallback_children: list[Any] = []
                    if label is not None:
                        fallback_children.append(_key_element(label))
                    fallback_children.append(_value_element(_fallback_text(value)))
                    return create_element(
                        "div",
                        {"class": node_class, "role": "treeitem"},
                        *fallback_children,
                    )
                opening = "{"
                closing = "}"
            else:
                try:
                    entries = list(enumerate(value))
                except Exception:
                    fallback_children = []
                    if label is not None:
                        fallback_children.append(_key_element(label))
                    fallback_children.append(_value_element(_fallback_text(value)))
                    return create_element(
                        "div",
                        {"class": node_class, "role": "treeitem"},
                        *fallback_children,
                    )
                opening = "["
                closing = "]"
            expanded = _is_expanded(path_str, depth) if entries else False
            if entries:
                children.append(_toggle_element(label, path_str, expanded))
            if label is not None:
                children.append(_key_element(label))
            if not entries:
                children.append(_value_element(opening + closing))
                return create_element("div", {"class": node_class, "role": "treeitem"}, *children)
            children.append(_value_element(opening + " "))
            if expanded:
                child_ancestors = ancestors | {id(value)}
                child_elements: list[Any] = []
                for child_key, child_value in entries:
                    if is_mapping:
                        child_label: str | None = _key_text(child_key)
                        child_path = (*path, f"{type(child_key).__name__}:{child_key!r}")
                    else:
                        child_label = str(child_key)
                        child_path = (*path, child_key)
                    child_elements.append(_build_node(child_value, child_label, child_path, depth + 1, child_ancestors))
                children.append(create_element("div", {"role": "group"}, *child_elements))
            children.append(TextElement(closing))
            return create_element("div", {"class": node_class, "role": "treeitem"}, *children)
        if label is not None:
            children.append(_key_element(label))
        children.append(_value_element(_scalar_text(value)))
        return create_element("div", {"class": node_class, "role": "treeitem"}, *children)

    def _handle_copy(_event_obj: Any = None) -> None:
        """Copy the current data through the clipboard port.

        Args:
            _event_obj: DOM event passed by the click handler.

        """
        del _event_obj
        try:
            port = inject(CLIPBOARD_PORT_KEY, default=None)
        except Exception:
            copy_state.value = "error"
            status_message.value = "Copy failed"
            return
        if port is None or getattr(port, "noop", False):
            return
        text_value = _safe_json_text(_read_value(data_raw))
        click_generation = generation[0]

        async def _write() -> None:
            try:
                await port.write_text(text_value)
            except Exception:
                if not destroyed[0] and generation[0] == click_generation:
                    copy_state.value = "error"
                    status_message.value = "Copy failed"
            else:
                if not destroyed[0] and generation[0] == click_generation:
                    copy_state.value = "copied"
                    status_message.value = "Copied"

        coro = _write()
        try:
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()
            if not destroyed[0] and generation[0] == click_generation:
                copy_state.value = "error"
                status_message.value = "Copy failed"
            return
        if scheduler is not None:
            try:
                scheduler.schedule(coro)
            except Exception:
                with contextlib.suppress(Exception):
                    coro.close()
                if not destroyed[0] and generation[0] == click_generation:
                    copy_state.value = "error"
                    status_message.value = "Copy failed"
            return
        try:
            from webcompy.aio._aio import aio_run

            aio_run(coro)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()
            if not destroyed[0] and generation[0] == click_generation:
                copy_state.value = "error"
                status_message.value = "Copy failed"

    def _make_copy_section() -> Any:
        """Build the copy button and its live status announcement.

        Returns:
            A wrapper holding the copy button and status element.

        """
        button = create_element(
            "button",
            {
                "type": "button",
                "aria-label": "Copy JSON",
                "title": "Copy JSON",
                "data-copy-state": copy_state_value,
                "class": cls_attr(_COPY_CLASS, props.get("cls_copy", None)),
                event("click"): _handle_copy,
            },
            TextElement("Copy"),
        )
        status = create_element(
            "span",
            {
                "role": "status",
                "aria-live": "polite",
                "class": "webcompy-headless-json-viewer-status",
            },
            status_text_value,
        )
        return create_element("span", {}, button, status)

    def _make_root(_version: Any = None, _key: Any = None) -> Any:
        """Build the root node for one render version.

        Args:
            _version: Render version supplied by ``repeat``.
            _key: Repeat key supplied alongside the version.

        Returns:
            The rendered root node for the current data.

        """
        del _version, _key
        return _build_node(_read_value(data_raw), _read_root_name(), (), 0, frozenset())

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-copy-state": copy_state_value,
    }
    tree_el = create_element(
        "div",
        {"role": "tree"},
        repeat(versions, _make_root, key=lambda version: version),
    )
    return create_element(
        "div",
        root_attrs,
        tree_el,
        switch({"case": copyable_value, "generator": _make_copy_section}),
    )
