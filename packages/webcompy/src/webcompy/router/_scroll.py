"""Browser scroll management across route navigations."""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING, Any

from webcompy.ports._host import HostPort
from webcompy.ports._remote._protocol import op_scroll_mode, op_scroll_to

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort
    from webcompy.router._router import Router


def _normalize_scroll_key(path: str) -> str:
    base = path.split("#", 1)[0]
    pathname, sep, query = base.partition("?")
    stripped = pathname.rstrip("/") or "/"
    return f"{stripped}?{query}" if sep else stripped


class BrowserScrollManager:
    def __init__(self, host: HostPort, window: Any, *, router: Router | None = None) -> None:
        self._host = host
        self._window = window
        self._router = router
        self._positions: dict[str, tuple[int, int]] = {}
        self._scroll_token = 0
        window.history.scrollRestoration = "manual"

    def on_push(self, from_path: str, to_path: str) -> None:
        self._save(from_path)
        self._request_scroll(0, 0)

    def on_pop(self, from_path: str, to_path: str) -> None:
        self._save(from_path)
        x, y = self._positions.get(_normalize_scroll_key(to_path), (0, 0))
        self._request_scroll(x, y)

    def _save(self, path: str) -> None:
        self._positions[_normalize_scroll_key(path)] = (int(self._window.scrollX), int(self._window.scrollY))

    def _request_scroll(self, x: int, y: int) -> None:
        self._scroll_token += 1
        token = self._scroll_token
        if self._router is not None and self._router._has_pending_view_swaps():

            def _on_settled() -> None:
                if token == self._scroll_token:
                    self._schedule(x, y, token=token)

            self._router._on_view_swaps_settled(_on_settled)
            return
        self._schedule(x, y, token=token)

    def _schedule(self, x: int, y: int, attempts: int = 3, *, token: int | None = None) -> None:
        def apply() -> None:
            if token is not None and token != self._scroll_token:
                return
            doc_height = self._window.document.documentElement.scrollHeight
            viewport_height = self._window.innerHeight
            max_y = max(0, doc_height - viewport_height)
            if y > max_y and attempts > 0:
                self._host.schedule_macro_task(lambda: self._schedule(x, y, attempts - 1, token=token))
                return
            self._window.scrollTo(x, min(y, max_y))

        self._host.schedule_macro_task(apply)


class RemoteScrollManager:
    """Worker-side scroll manager coordinating ``RouterView`` swaps and host ``scroll_to``.

    Args:
        dom_port: Worker shadow DOM port emitting ``scroll_mode`` and ``scroll_to`` ops.
        router: Optional router consulted for pending lazy view swaps before scrolling.
        initial_scroll: Initial ``(x, y)`` scroll coordinates reported at worker boot.

    """

    def __init__(
        self,
        dom_port: RemoteDOMPort,
        *,
        router: Router | None = None,
        initial_scroll: tuple[int | float, int | float] = (0, 0),
    ) -> None:
        self._dom_port = dom_port
        self._router = router
        self._positions: dict[str, tuple[int, int]] = {}
        self._current_scroll: tuple[int, int] = (int(initial_scroll[0]), int(initial_scroll[1]))
        self._nav_seq = itertools.count(1)
        self._latest_seq = 0
        self._dom_port.emit(op_scroll_mode("manual"))

    def update_scroll(self, x: int | float, y: int | float) -> None:
        """Record latest main-thread scroll offsets delivered on ``ev`` or ``popstate``.

        Args:
            x: Horizontal scroll offset in pixels.
            y: Vertical scroll offset in pixels.

        """
        self._current_scroll = (int(x), int(y))

    def on_push(self, from_path: str, to_path: str) -> None:
        """Save outgoing scroll offset and emit a post-swap top scroll instruction.

        Args:
            from_path: Full path being navigated away from.
            to_path: Destination full path.

        """
        self._save(from_path)
        self._request_scroll(0, 0)

    def on_pop(self, from_path: str, to_path: str) -> None:
        """Save outgoing scroll offset and restore saved destination coordinates.

        Args:
            from_path: Full path being navigated away from.
            to_path: Destination full path resolved from history entry.

        """
        self._save(from_path)
        x, y = self._positions.get(_normalize_scroll_key(to_path), (0, 0))
        self._request_scroll(x, y)

    def _save(self, path: str) -> None:
        self._positions[_normalize_scroll_key(path)] = self._current_scroll

    def _request_scroll(self, x: int, y: int) -> None:
        seq = next(self._nav_seq)
        self._latest_seq = seq
        if self._router is not None and self._router._has_pending_view_swaps():

            def _on_settled() -> None:
                if seq == self._latest_seq:
                    self._emit_scroll_to(x, y, seq)

            self._router._on_view_swaps_settled(_on_settled)
            return
        self._emit_scroll_to(x, y, seq)

    def _emit_scroll_to(self, x: int, y: int, seq: int) -> None:
        self._current_scroll = (int(x), int(y))
        self._dom_port.flush()
        self._dom_port.emit(op_scroll_to(x, y, 10, seq))
        self._dom_port.flush()
