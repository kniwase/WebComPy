"""Worker-hosted custom-element port backed by shadow-tree connection hooks."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from webcompy.ports._custom_element import CustomElementBinding, CustomElementPort
from webcompy.ports._dom import DOMNode

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort


class _RemoteCustomElementBinding:
    def __init__(self, detach: Callable[[], None]) -> None:
        self._detach = detach
        self._disposed = False

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._detach()


class _NoopRemoteCustomElementBinding:
    def dispose(self) -> None:
        return None


_NOOP_BINDING = _NoopRemoteCustomElementBinding()


class RemoteCustomElementPort(CustomElementPort):
    """``CustomElementPort`` validating definitions and observing shadow-tree connectivity.

    Args:
        dom_port: Owning :class:`RemoteDOMPort` whose shadow tree drives
            connection and attribute notifications.

    """

    def __init__(self, dom_port: RemoteDOMPort) -> None:
        self._dom_port = dom_port
        self._defined: dict[str, tuple[str, tuple[str, ...]]] = {}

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
                with conflicting metadata.

        """
        existing = self._defined.get(name)
        if existing is not None:
            existing_key, existing_attrs = existing
            if existing_key == definition_key and existing_attrs == observed_attributes:
                return
            from webcompy.components._libs import WebComPyComponentException

            raise WebComPyComponentException(f"Custom element '{name}' is already defined with incompatible metadata")
        self._defined[name] = (definition_key, observed_attributes)

    def bind(
        self,
        node: DOMNode,
        *,
        observed_attributes: tuple[str, ...],
        on_connected: Callable[[], None],
        on_disconnected: Callable[[], None],
        on_attribute_changed: Callable[[str, str | None], None],
    ) -> CustomElementBinding:
        """Attach connection and attribute observers to a shadow ``RemoteDOMNode``.

        Args:
            node: Target shadow DOM wrapper node.
            observed_attributes: Attributes whose mutations invoke
                ``on_attribute_changed``.
            on_connected: Callback fired when the node joins the shadow document.
            on_disconnected: Callback fired when the node leaves the shadow document.
            on_attribute_changed: Callback fired on observed attribute changes.

        Returns:
            :class:`CustomElementBinding` detaching observers on ``dispose()``.

        """
        if (
            not observed_attributes
            and getattr(on_connected, "__webcompy_noop__", False)
            and getattr(on_disconnected, "__webcompy_noop__", False)
        ):
            return _NOOP_BINDING
        from webcompy.ports._remote._dom import RemoteDOMNode

        if not isinstance(node, RemoteDOMNode):
            return _NOOP_BINDING
        detach = self._dom_port._attach_node_observer(
            node,
            observed_attributes=observed_attributes,
            on_connected=on_connected,
            on_disconnected=on_disconnected,
            on_attribute_changed=on_attribute_changed,
        )
        return _RemoteCustomElementBinding(detach)

    def is_document_connected(self, node: DOMNode) -> bool:
        """Return whether ``node`` connects via ancestors to ``_head`` or ``_body``.

        Args:
            node: DOM node to inspect.

        Returns:
            ``True`` when connected to the shadow document tree, else ``False``.

        """
        from webcompy.ports._remote._dom import RemoteDOMNode

        if not isinstance(node, RemoteDOMNode):
            return False
        return self._dom_port._is_node_connected(node)
