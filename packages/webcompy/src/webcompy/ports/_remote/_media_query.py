"""Worker-side remote media-query port backed by live host updates."""

from __future__ import annotations

from webcompy.ports._media_query import MediaQueryPort
from webcompy.signal import Signal


class RemoteMediaQueryPort(MediaQueryPort):
    """Remote ``MediaQueryPort`` backed by snapshot state and live ``media_ev`` updates.

    Backed by reactive signals internally so calls inside computed expressions or
    reactive effects track changes automatically when the host pushes updated
    media-query preferences over the control channel.

    Args:
        dark: Initial dark-scheme preference.
        reduced_motion: Initial reduced-motion preference.

    """

    def __init__(self, *, dark: bool = False, reduced_motion: bool = False) -> None:
        self._dark = Signal(bool(dark))
        self._reduced_motion = Signal(bool(reduced_motion))

    def prefers_dark(self) -> bool:
        """Return whether the user prefers a dark color scheme."""
        return bool(self._dark.value)

    def prefers_reduced_motion(self) -> bool:
        """Return whether the user prefers reduced motion."""
        return bool(self._reduced_motion.value)

    def update(
        self,
        *,
        prefers_dark: bool | None = None,
        prefers_reduced_motion: bool | None = None,
    ) -> None:
        """Update media-query preferences from a host ``media_ev`` payload.

        Args:
            prefers_dark: Updated dark color-scheme preference, when provided.
            prefers_reduced_motion: Updated reduced-motion preference, when provided.

        """
        if prefers_dark is not None:
            self._dark.value = bool(prefers_dark)
        if prefers_reduced_motion is not None:
            self._reduced_motion.value = bool(prefers_reduced_motion)
