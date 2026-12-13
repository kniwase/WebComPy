"""Reference handle granting access to a mounted DOM node."""

from __future__ import annotations

from typing import Any

from webcompy.di import inject
from webcompy.elements._dom_objs import BoundingClientRect, DOMNode
from webcompy.exception import WebComPyException
from webcompy.ports._keys import DOM_PORT_KEY

_DOM_NODE_REF_ATTRS = frozenset({"element", "get_bounding_client_rect", "__init_node__", "__reset_node__"})


class DomNodeRef:
    """Handle to the DOM node mounted for an element created with ``noderef``.

    Attribute access and assignment transparently proxy to the underlying
    DOM node, so most DOM APIs can be used on the handle directly.

    Attributes:
        element: The captured DOM node; raises
            :class:`WebComPyException` when the referenced element is not
            mounted yet.

    """

    _node: DOMNode | None

    def __init__(self) -> None:
        self._node = None

    @property
    def element(self) -> DOMNode:
        """Return the captured DOM node.

        Raises:
            WebComPyException: When the referenced element is not mounted.

        Returns:
            The captured DOM node.

        """
        if self._node is None:
            raise WebComPyException("DomNodeRef is not initialized yet.")
        return self._node

    async def get_bounding_client_rect(self) -> BoundingClientRect:
        """Measure the live bounding rectangle of the referenced element asynchronously.

        Raises:
            WebComPyException: When the referenced element is not mounted yet.

        Returns:
            Viewport-relative :class:`BoundingClientRect` coordinates in pixels.

        """
        if self._node is None:
            raise WebComPyException("DomNodeRef is not initialized yet.")
        return await inject(DOM_PORT_KEY).query_bounding_client_rect(self._node)

    def __init_node__(self, node: DOMNode):
        self._node = node

    def __reset_node__(self):
        self._node = None

    def __getattr__(self, name: str) -> Any:
        if name in _DOM_NODE_REF_ATTRS:
            return super().__getattribute__(name)
        else:
            return getattr(self._node, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_node":
            super().__setattr__(name, value)
        elif name in _DOM_NODE_REF_ATTRS:
            raise AttributeError(f"'{name}' is readonly attribute.")
        else:
            setattr(self._node, name, value)

    def __dir__(self):
        if self._node is None:
            return super().__dir__()
        else:
            return {
                *dir(self._node),
                *_DOM_NODE_REF_ATTRS,
            }
