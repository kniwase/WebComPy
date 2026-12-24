"""Singleton reactive_view protocol and scoped ReactiveViewSlot node."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._fragment import FragmentElement

if TYPE_CHECKING:
    from webcompy.elements.types._base import ElementWithChildren

_F = TypeVar("_F", bound=Callable[..., Any])

_UNTRANSFORMED_RETURN_MSG = (
    "'with reactive_view:' must be used inside a function decorated with @define_component() or @reactive_view."
)
_UNTRANSFORMED_HANDLE_MSG = (
    "'with reactive_view() as handle:' must be used inside a function decorated with "
    "@define_component() or @reactive_view."
)


class ReactiveViewSlot(FragmentElement):
    """Embeddable slot node returned by ``with reactive_view() as handle:``.

    Args:
        children: Optional child elements placed inline inside the parent DOM node.

    """

    def __init__(self, children: list[ElementAbstract] | None = None) -> None:
        self._embedded = False
        super().__init__(children)

    @property
    def _parent(self) -> ElementWithChildren:
        return FragmentElement._parent.fget(self)  # type: ignore[misc]

    @_parent.setter
    def _parent(self, parent: ElementWithChildren) -> None:
        from webcompy.components._libs import WebComPyComponentException

        if self._embedded:
            raise WebComPyComponentException("ReactiveViewSlot cannot be embedded more than once.")
        self._embedded = True
        FragmentElement._parent.fset(self, parent)  # type: ignore[misc]

    def __enter__(self) -> ReactiveViewSlot:
        """Reject untransformed ``with reactive_view() as handle:`` execution.

        Returns:
            Never returns.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        from webcompy.components._libs import WebComPyComponentException

        raise WebComPyComponentException(_UNTRANSFORMED_HANDLE_MSG)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Exit a scoped handle block."""
        return None

    def set(self, value: Any) -> None:
        """Assign the rendered value for this slot inside a transformed block.

        Args:
            value: Single child value, sequence of children, signal, or ``None``.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        from webcompy.components._libs import WebComPyComponentException

        raise WebComPyComponentException(_UNTRANSFORMED_HANDLE_MSG)


class _ReactiveView:
    """Stateless context manager, handle factory, and standalone view decorator."""

    def __enter__(self) -> None:
        """Reject untransformed ``with reactive_view:`` execution.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        from webcompy.components._libs import WebComPyComponentException

        raise WebComPyComponentException(_UNTRANSFORMED_RETURN_MSG)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Exit a reactive view block."""
        return None

    @overload
    def __call__(self) -> ReactiveViewSlot: ...

    @overload
    def __call__(self, fn: _F) -> _F: ...

    def __call__(self, fn: Callable[..., Any] | None = None) -> Any:
        """Return a scoped slot handle or transform a standalone view helper.

        Args:
            fn: Optional view helper callable to transform. When omitted, a new
                ``ReactiveViewSlot`` context manager is returned.

        Returns:
            A ``ReactiveViewSlot`` when ``fn`` is ``None``, otherwise the
            transformed callable.

        Raises:
            TypeError: If ``fn`` is neither ``None`` nor callable.

        """
        if fn is None:
            return ReactiveViewSlot()
        if not callable(fn):
            raise TypeError(f"reactive_view expects a callable or no arguments, got {type(fn).__name__}")
        from webcompy.reactive_view._transform import transform_function_ast

        return transform_function_ast(fn, allow_blockless=True)


reactive_view: _ReactiveView = _ReactiveView()
"""Stateless singleton for ``with reactive_view:``, ``with reactive_view() as h:``, and ``@reactive_view``."""
