"""Browser-only rendering element with a server-side fallback."""

from __future__ import annotations

from collections.abc import Callable

from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._dynamic import DynamicElement
from webcompy.elements.types._text import TextElement
from webcompy.utils._environment import is_live_client


class ClientOnlyElement(DynamicElement):
    """Element whose children render only in a live-client context.

    During server rendering and static generation the fallback generator
    (or an empty text node) is rendered instead; the children generator is
    evaluated only when client-side rendering or hydration runs in an
    active live-client context.

    Args:
        children: Zero-argument callable producing the live-client children.
        fallback: Zero-argument callable producing server-side placeholder
            children.

    """

    def __init__(
        self,
        children: Callable[[], ElementChildren],
        fallback: Callable[[], ElementChildren] | None = None,
    ) -> None:
        self._children_generator = children
        self._fallback_generator = fallback
        self._is_client = is_live_client()
        super().__init__()

    def _on_set_parent(self):
        pass

    def _generate_children(self, generator: Callable[[], ElementChildren]) -> list[ElementAbstract]:
        ele = self._create_child_element(self._parent, None, generator())
        return [ele] if ele is not None else []

    def _generate_fallback(self) -> list[ElementAbstract]:
        if self._fallback_generator is not None:
            return self._generate_children(self._fallback_generator)
        ele = self._create_child_element(self._parent, None, TextElement(""))
        return [ele] if ele is not None else []

    async def _render(self):
        if not self._children:
            children = (
                self._generate_children(self._children_generator) if self._is_client else self._generate_fallback()
            )
            self._children = children
        await super()._render()

    def _hydrate_node(self):
        children = self._generate_children(self._children_generator) if self._is_client else self._generate_fallback()
        self._children = children
        super()._hydrate_node()
