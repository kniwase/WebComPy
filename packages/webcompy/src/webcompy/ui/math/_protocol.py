"""Renderer protocol and dependency-injection key for mathematical expressions."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from webcompy.di import InjectKey
from webcompy.elements.types import ElementAbstract

__all__ = ["MATH_RENDERER_KEY", "MathRenderer"]


@runtime_checkable
class MathRenderer(Protocol):
    """Protocol for renderers converting LaTeX source to elements.

    Implementations receive the source expression and a display flag
    and return the element to mount in place of the expression.
    """

    def render(self, latex: str, *, display: bool) -> ElementAbstract:
        """Render a LaTeX expression to an element.

        Args:
            latex: LaTeX source to render.
            display: Whether to render as block-level display math.

        Returns:
            The element representing the rendered expression.

        """
        ...


MATH_RENDERER_KEY: InjectKey[MathRenderer] = InjectKey("webcompy.ui.math.renderer")
"""Dependency-injection key for the ``MathRenderer`` consulted by ``Math``."""
