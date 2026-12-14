"""Worker-hosted history port emitting ``nav`` opcodes and applying ``popstate``."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

from webcompy.ports._history import HistoryPort
from webcompy.ports._remote._protocol import op_nav
from webcompy.signal import SignalBase
from webcompy.utils._serialize import is_json_seriarizable

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort


class RemoteHistoryPort(HistoryPort):
    """``HistoryPort`` driving host navigation via ``nav`` opcodes over ``RemoteDOMPort``.

    Args:
        dom_port: Owning :class:`RemoteDOMPort` receiving ``nav`` commands.
        mode: Routing mode (``"hash"`` or ``"history"``).
        base_url: Optional application URL base prefix.
        location: Optional initial location mapping (``pathname``, ``search``,
            ``hash``, ``state``).

    """

    def __init__(
        self,
        dom_port: RemoteDOMPort,
        *,
        mode: Literal["hash", "history"],
        base_url: str = "",
        location: Mapping[str, Any] | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._base_url = base_url.strip().strip("/")
        self._mode = mode
        loc = dict(location) if location is not None else {}
        self._pathname = str(loc.get("pathname", "/") or "/")
        self._search = str(loc.get("search", "") or "")
        self._hash = str(loc.get("hash", "") or "")
        initial_path = self._normalize_path(self._raw_location_path())
        super().__init__(initial_path, mode=mode)
        raw_state = loc.get("state")
        self._state = dict(raw_state) if isinstance(raw_state, Mapping) else None

    def _raw_location_path(self) -> str:
        if self._mode == "history":
            return self._pathname + self._search
        return self._hash[1:] if self._hash.startswith("#") else self._hash

    def _build_url(self, path: str) -> str:
        pathname, sep, query = path.partition("?")
        stripped = pathname.strip("/")
        url = f"/{stripped}/" if stripped else "/"
        if sep:
            url += "?" + query
        if self._mode == "hash":
            return "#" + url
        if self._base_url:
            return f"/{self._base_url}{url}"
        return url

    def _normalize_path(self, path: str) -> str:
        if self._mode == "hash" and path.startswith("#"):
            path = path[1:]
        if self._mode == "history" and self._base_url:
            prefix = f"/{self._base_url}"
            if path.startswith(prefix + "/") or path == prefix:
                path = path[len(prefix) :] or "/"
        pathname, sep, query = path.partition("?")
        if pathname and not pathname.endswith("/"):
            pathname += "/"
        return pathname + sep + query

    def _serialize_state(self, state: dict[str, Any] | None) -> dict[str, Any] | None:
        if state is not None and not is_json_seriarizable(state):
            logging.warning("History state must be a json-serializable dict; passing None to the remote history entry.")
            return None
        return state

    def current_search(self) -> str:
        """Return the last known query string including leading ``?``."""
        return self._search

    def history_state(self) -> object | None:
        """Return the current history state mapping, or ``None``."""
        return self._state

    def _sync_location_state(self, path: str, serialized_state: dict[str, Any] | None) -> None:
        pathname, sep, query = path.partition("?")
        stripped = pathname.strip("/")
        app_path = f"/{stripped}/" if stripped else "/"
        search = f"?{query}" if sep else ""
        if self._mode == "hash":
            self._hash = "#" + app_path + search
        else:
            self._pathname = f"/{self._base_url}{app_path}" if self._base_url else app_path
            self._search = search
            self._hash = ""
        self._state = serialized_state

    def push_url(self, path: str, state: dict[str, Any] | None = None) -> None:
        """Emit a ``["nav", "push", url, state]`` instruction through :attr:`_dom_port`.

        Args:
            path: App-internal destination path.
            state: Optional history state mapping.

        """
        serialized = self._serialize_state(state)
        self._sync_location_state(path, serialized)
        self._dom_port.emit(op_nav("push", self._build_url(path), serialized))

    def replace_url(self, path: str, state: dict[str, Any] | None = None) -> None:
        """Emit a ``["nav", "replace", url, state]`` instruction through :attr:`_dom_port`.

        Args:
            path: App-internal destination path.
            state: Optional history state mapping.

        """
        serialized = self._serialize_state(state)
        self._sync_location_state(path, serialized)
        self._dom_port.emit(op_nav("replace", self._build_url(path), serialized))

    def apply_popstate(
        self,
        *,
        pathname: str = "/",
        search: str = "",
        hash_str: str = "",
        state: Mapping[str, Any] | None = None,
    ) -> None:
        """Apply a host ``popstate`` notification under ``_is_pop_dispatch = True``.

        Args:
            pathname: Updated host pathname.
            search: Updated host query string.
            hash_str: Updated host URL hash fragment.
            state: Restored history state mapping, or ``None``.

        """
        self._pathname = pathname or "/"
        self._search = search or ""
        self._hash = hash_str or ""
        norm_path = self._normalize_path(self._raw_location_path())
        clean_state = dict(state) if isinstance(state, Mapping) else None
        self._state = clean_state
        old_value = self._value
        self._is_pop_dispatch = True
        try:
            if self._navigation_callback is not None:
                self._navigation_callback(norm_path, clean_state)
            else:
                self._do_navigate(norm_path, clean_state)
        finally:
            self._is_pop_dispatch = False
        manager = self._scroll_manager
        if manager is not None:
            old_key = old_value.split("#", 1)[0].rstrip("/") or "/"
            new_key = norm_path.split("#", 1)[0].rstrip("/") or "/"
            if old_key != new_key:
                manager.on_pop(old_value, norm_path)

    @SignalBase._change_event
    def refresh_from_window(self) -> None:
        """Refresh the reactive path signal from the latest stored host location."""
        self._value = self._normalize_path(self._raw_location_path())
