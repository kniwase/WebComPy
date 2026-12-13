"""Worker-hosted custom-element port backed by shadow-tree connection hooks."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Collection, Mapping
from typing import TYPE_CHECKING, Any

from webcompy.ports._custom_element import CustomElementBinding, CustomElementPort
from webcompy.ports._dom import DOMNode
from webcompy.ports._remote._protocol import op_ce_bind, op_ce_define, op_ce_unbind

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMNode, RemoteDOMPort


class _RemoteBindingEntry:
    __slots__ = (
        "binding_id",
        "detach_shadow",
        "disposed",
        "host_connected",
        "node",
        "observed_attributes",
        "on_attribute_changed",
        "on_connected",
        "on_disconnected",
    )

    def __init__(
        self,
        *,
        binding_id: int,
        node: RemoteDOMNode,
        observed_attributes: tuple[str, ...],
        on_connected: Callable[[], None],
        on_disconnected: Callable[[], None],
        on_attribute_changed: Callable[[str, str | None], None],
    ) -> None:
        self.binding_id = binding_id
        self.node = node
        self.observed_attributes = observed_attributes
        self.on_connected = on_connected
        self.on_disconnected = on_disconnected
        self.on_attribute_changed = on_attribute_changed
        self.host_connected: bool | None = None
        self.disposed = False
        self.detach_shadow: Callable[[], None] = lambda: None


class _RemoteCustomElementBinding:
    def __init__(self, port: RemoteCustomElementPort, binding_id: int) -> None:
        self._port = port
        self._binding_id = binding_id
        self._disposed = False

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._port._unbind(self._binding_id)


class _NoopRemoteCustomElementBinding:
    def dispose(self) -> None:
        return None


_NOOP_BINDING = _NoopRemoteCustomElementBinding()


class RemoteCustomElementPort(CustomElementPort):
    """``CustomElementPort`` bridging custom-element definitions and host lifecycles.

    Args:
        dom_port: Owning :class:`RemoteDOMPort` whose shadow tree and main-thread
            channel carry custom-element operations and host events.
        predefined: Custom element tag names or ``{tag: observed_attrs | None}``
            mapping reported in ``boot_app["defined_custom_elements"]``.

    """

    def __init__(
        self,
        dom_port: RemoteDOMPort,
        *,
        predefined: Mapping[str, Any] | Collection[str] | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._predefined: dict[str, tuple[str, ...] | None] = {}
        self._defined: dict[str, tuple[str, tuple[str, ...]]] = {}
        if isinstance(predefined, Mapping):
            for raw_name, meta in predefined.items():
                key = str(raw_name).lower()
                if isinstance(meta, list | tuple):
                    self._predefined[key] = tuple(str(attr) for attr in meta)
                else:
                    self._predefined[key] = None
        elif predefined is not None:
            for raw_name in predefined:
                self._predefined[str(raw_name).lower()] = None
        self._binding_counter = itertools.count(1)
        self._bindings: dict[int, _RemoteBindingEntry] = {}
        self._bindings_by_node_id: dict[str, _RemoteBindingEntry] = {}
        self._disposed = False

    def ensure_defined(
        self,
        name: str,
        observed_attributes: tuple[str, ...],
        definition_key: str,
    ) -> None:
        """Ensure ``name`` is compatibly registered within this context.

        Args:
            name: Custom element tag name.
            observed_attributes: Tuple of observed HTML attribute names.
            definition_key: Unique digest identifying the component definition.

        Raises:
            WebComPyComponentException: If ``name`` was previously registered
                with incompatible metadata or already exists incompatibly in main DOM.

        """
        key = name.lower()
        existing = self._defined.get(key)
        if existing is not None:
            existing_key, existing_attrs = existing
            if existing_key == definition_key and existing_attrs == observed_attributes:
                return
            from webcompy.components._libs import WebComPyComponentException

            raise WebComPyComponentException(f"Custom element '{name}' is already defined with incompatible metadata")
        if key in self._predefined:
            pre_attrs = self._predefined[key]
            if pre_attrs is None or pre_attrs != observed_attributes:
                from webcompy.components._libs import WebComPyComponentException

                raise WebComPyComponentException(
                    f"Custom element '{name}' is already defined with incompatible metadata"
                )
            self._defined[key] = (definition_key, observed_attributes)
            return
        self._defined[key] = (definition_key, observed_attributes)
        self._dom_port.emit_front(op_ce_define(key, list(observed_attributes)))

    def bind(
        self,
        node: DOMNode,
        *,
        observed_attributes: tuple[str, ...],
        on_connected: Callable[[], None],
        on_disconnected: Callable[[], None],
        on_attribute_changed: Callable[[str, str | None], None],
    ) -> CustomElementBinding:
        """Attach host lifecycle and attribute observers via ``ce_bind`` and shadow hooks.

        Args:
            node: Target shadow DOM wrapper node.
            observed_attributes: Attributes whose mutations invoke
                ``on_attribute_changed``.
            on_connected: Callback fired when the host joins the live document.
            on_disconnected: Callback fired when the host leaves the live document.
            on_attribute_changed: Callback fired on observed attribute changes.

        Returns:
            :class:`CustomElementBinding` detaching observers on ``dispose()``.

        """
        if self._disposed:
            return _NOOP_BINDING
        if (
            not observed_attributes
            and getattr(on_connected, "__webcompy_noop__", False)
            and getattr(on_disconnected, "__webcompy_noop__", False)
        ):
            return _NOOP_BINDING
        from webcompy.ports._remote._dom import RemoteDOMNode

        if not isinstance(node, RemoteDOMNode):
            return _NOOP_BINDING
        binding_id = next(self._binding_counter)
        entry = _RemoteBindingEntry(
            binding_id=binding_id,
            node=node,
            observed_attributes=observed_attributes,
            on_connected=on_connected,
            on_disconnected=on_disconnected,
            on_attribute_changed=on_attribute_changed,
        )

        def _on_shadow_connected() -> None:
            entry.host_connected = None
            on_connected()

        def _on_shadow_disconnected() -> None:
            entry.host_connected = False
            on_disconnected()

        def _on_shadow_attr(attr_name: str, attr_val: str | None) -> None:
            on_attribute_changed(attr_name, attr_val)

        entry.detach_shadow = self._dom_port._attach_node_observer(
            node,
            observed_attributes=observed_attributes,
            on_connected=_on_shadow_connected,
            on_disconnected=_on_shadow_disconnected,
            on_attribute_changed=_on_shadow_attr,
        )
        self._bindings[binding_id] = entry
        self._bindings_by_node_id[node._id] = entry
        if not node._synthetic:
            self._dom_port.emit(op_ce_bind(node._id, binding_id, list(observed_attributes)))
        return _RemoteCustomElementBinding(self, binding_id)

    def _unbind(self, binding_id: int) -> None:
        entry = self._bindings.pop(binding_id, None)
        if entry is None:
            return
        entry.disposed = True
        entry.detach_shadow()
        if self._bindings_by_node_id.get(entry.node._id) is entry:
            self._bindings_by_node_id.pop(entry.node._id, None)
        if not self._disposed and not entry.node._synthetic:
            self._dom_port.emit(op_ce_unbind(entry.node._id, binding_id))

    def dispatch_event(
        self,
        binding_id: int,
        kind: str,
        name: str | None = None,
        value: str | None = None,
    ) -> None:
        """Dispatch a main-thread custom-element lifecycle event to the bound host.

        Args:
            binding_id: Binding identifier assigned by :meth:`bind`.
            kind: Event kind (``"mount"`` / ``"connected"`` / ``"c"``,
                ``"unmount"`` / ``"disconnected"`` / ``"d"``, or
                ``"attr"`` / ``"a"``).
            name: Changed attribute name when ``kind`` is ``"attr"``.
            value: New attribute value (or ``None`` if removed) when ``kind``
                is ``"attr"``.

        """
        if self._disposed:
            return
        entry = self._bindings.get(binding_id)
        if entry is None or entry.disposed:
            return
        if kind in ("mount", "connected", "c"):
            entry.host_connected = True
            entry.on_connected()
        elif kind in ("unmount", "disconnected", "d"):
            entry.host_connected = False
            entry.on_disconnected()
        elif kind in ("attr", "a") and name is not None:
            prev = entry.node.getAttribute(name)
            if not entry.node._inert:
                entry.node._set_attr_silent(name, value)
            if prev != value:
                entry.on_attribute_changed(name, value)

    def is_document_connected(self, node: DOMNode) -> bool:
        """Return whether ``node`` is connected to the live or shadow document.

        Args:
            node: DOM node to inspect.

        Returns:
            ``True`` when connected in both shadow ancestry and settled host state.

        """
        from webcompy.ports._remote._dom import RemoteDOMNode

        if not isinstance(node, RemoteDOMNode):
            return False
        if not self._dom_port._is_node_connected(node):
            return False
        entry = self._bindings_by_node_id.get(node._id)
        return not (entry is not None and entry.host_connected is False)

    def dispose(self) -> None:
        """Mark the port disposed and release all active custom-element bindings."""
        if self._disposed:
            return
        self._disposed = True
        for entry in list(self._bindings.values()):
            entry.disposed = True
            entry.detach_shadow()
        self._bindings.clear()
        self._bindings_by_node_id.clear()
