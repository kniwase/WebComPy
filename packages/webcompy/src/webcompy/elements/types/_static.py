"""Internal static-subtree descriptors for batched DOM creation and lazy child expansion."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.elements.typealias._element_property import ElementChildren

_SPEC_ID_COUNTER = itertools.count(1)
_SCOPED_HTML_CACHE_MAX_SIZE = 8


def next_static_spec_id() -> int:
    """Return a strictly monotonic descriptor identifier."""
    return next(_SPEC_ID_COUNTER)


@dataclass(slots=True)
class _StaticChildrenSpec:
    """Immutable compile-time descriptor for an element's pure-static descendants."""

    spec_id: int
    html_unscoped: str
    html_scoped_factory: Callable[[str], str] | None
    single_text: str | None
    plain_text: str
    subtree_tags: frozenset[str]
    materialize_children: Callable[[], list[ElementChildren]]
    fenced_code: tuple[str, str] | None = None
    _scoped_cache: dict[str, str] = field(default_factory=dict, repr=False, compare=False)

    def render_inner_html(self, belonging_component: str = "") -> str:
        """Return serialized inner HTML with optional scoped CSS attributes.

        Args:
            belonging_component: Owning scoped component identifier, or ``""``.

        Returns:
            Serialized inner HTML string.

        """
        if not belonging_component or self.html_scoped_factory is None:
            return self.html_unscoped
        cached = self._scoped_cache.get(belonging_component)
        if cached is not None:
            return cached
        rendered = self.html_scoped_factory(belonging_component)
        if len(self._scoped_cache) >= _SCOPED_HTML_CACHE_MAX_SIZE:
            self._scoped_cache.clear()
        self._scoped_cache[belonging_component] = rendered
        return rendered


def has_unmaterialized_static_children(element: Any) -> bool:
    """Return whether ``element`` carries an unmaterialized ``_StaticChildrenSpec``.

    Args:
        element: Candidate element instance.

    Returns:
        ``True`` if ``element._static_children`` is a ``_StaticChildrenSpec``.

    """
    return isinstance(getattr(element, "_static_children", None), _StaticChildrenSpec)
