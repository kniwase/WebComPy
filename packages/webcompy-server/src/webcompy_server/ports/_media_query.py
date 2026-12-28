"""Server-side media query port."""

from __future__ import annotations

from collections.abc import Callable

from webcompy.ports._media_query import MediaQueryPort


class ServerMediaQueryPort(MediaQueryPort):
    """Server-side media query port returning defaults."""

    def prefers_dark(self) -> bool:
        """Return whether the user prefers a dark theme.

        Returns:
            ``False`` on the server.

        """
        return False

    def prefers_reduced_motion(self) -> bool:
        """Return whether the user prefers reduced motion.

        Returns:
            ``False`` on the server.

        """
        return False

    def matches(self, query: str) -> bool:
        """Return whether a media query currently matches.

        Args:
            query: Media query string to evaluate.

        Returns:
            ``False`` on the server.

        """
        return False

    def subscribe(self, query: str, callback: Callable[[bool], None]) -> Callable[[], None]:
        """Subscribe to changes of a media query.

        Args:
            query: Media query string to observe.
            callback: Callable invoked with the new match state on change.

        Returns:
            A no-op callable that removes the subscription.

        """
        return lambda: None
