"""Media query port for user-preference reads."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable


class MediaQueryPort(ABC):
    """User-preference media queries and arbitrary-query matching.

    Covers dark color scheme and reduced motion preferences plus
    arbitrary-query matching and change subscription.
    """

    @abstractmethod
    def prefers_dark(self) -> bool:
        """Return whether the user prefers a dark color scheme.

        In the browser this reads the ``(prefers-color-scheme: dark)`` media
        query. On the server it returns ``False`` by default (the framework
        cannot know the user's preference at SSG / SSR time without a cookie).
        """
        ...

    @abstractmethod
    def prefers_reduced_motion(self) -> bool:
        """Return whether the user prefers reduced motion.

        In the browser this reads the ``(prefers-reduced-motion: reduce)``
        media query. On the server it returns ``False`` by default (the
        framework cannot know the user's preference at SSG / SSR time without
        a cookie).
        """
        ...

    @abstractmethod
    def matches(self, query: str) -> bool:
        """Return whether a media query currently matches.

        Args:
            query: Media query string to evaluate.

        Returns:
            ``True`` when the query matches, otherwise ``False``.

        """
        ...

    @abstractmethod
    def subscribe(self, query: str, callback: Callable[[bool], None]) -> Callable[[], None]:
        """Subscribe to changes of a media query.

        Args:
            query: Media query string to observe.
            callback: Callable invoked with the new match state on change.

        Returns:
            A callable that removes the subscription.

        """
        ...
