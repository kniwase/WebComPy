"""Singleton reactive_view protocol and scoped ReactiveViewSlot node."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, overload

from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._fragment import FragmentElement

_F = TypeVar("_F", bound=Callable[..., Any])


class ReactiveViewSlot(FragmentElement):
    """Embeddable slot node returned by ``with reactive_view() as handle:``.

    Args:
        children: Optional child elements placed inline inside the parent DOM node.

    """

    def __init__(self, children: list[ElementAbstract] | None = None) -> None:
        super().__init__(children)
        raise NotImplementedError("ReactiveViewSlot is not implemented yet.")

    def __enter__(self) -> ReactiveViewSlot:
        """Enter a scoped handle block when transformed by a view decorator.

        Returns:
            This slot handle instance.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        raise NotImplementedError("ReactiveViewSlot.__enter__ is not implemented yet.")

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Exit a scoped handle block."""
        raise NotImplementedError("ReactiveViewSlot.__exit__ is not implemented yet.")

    def set(self, value: Any) -> None:
        """Assign the rendered value for this slot inside a transformed block.

        Args:
            value: Single child value, sequence of children, signal, or ``None``.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        raise NotImplementedError("ReactiveViewSlot.set is not implemented yet.")


class _ReactiveView:
    """Stateless context manager, handle factory, and standalone view decorator."""

    def __enter__(self) -> None:
        """Reject untransformed ``with reactive_view:`` execution.

        Raises:
            WebComPyComponentException: Always raised when executed untransformed.

        """
        raise NotImplementedError("_ReactiveView.__enter__ is not implemented yet.")

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Exit a reactive view block."""
        raise NotImplementedError("_ReactiveView.__exit__ is not implemented yet.")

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

        """
        raise NotImplementedError("_ReactiveView.__call__ is not implemented yet.")


reactive_view: _ReactiveView = _ReactiveView()
"""Stateless singleton for ``with reactive_view:``, ``with reactive_view() as h:``, and ``@reactive_view``."""
