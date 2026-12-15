"""Browser local file port wrapping native and structured-cloned JS ``File`` handles."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator, Callable
from importlib import import_module
from typing import Any

from webcompy.files._local_file import LocalFile
from webcompy.ports._browser._globals import _resolve_web_globals
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._dom import DOMEvent
from webcompy.ports._file import FilePort
from webcompy.ports._remote._dom import RemoteDOMEvent
from webcompy.utils._environment import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER


def _array_buffer_to_bytes(buf: Any) -> bytes:
    if isinstance(buf, (bytes, bytearray, memoryview)):
        return bytes(buf)
    js_mod = import_module("js")
    return bytes(js_mod.Uint8Array.new(buf).to_bytes())


def _default_is_nullish(value: Any) -> bool:
    if value is None:
        return True
    pyscript_mod = sys.modules.get("pyscript")
    if pyscript_mod is not None:
        ps_ffi = getattr(pyscript_mod, "ffi", None)
        is_none_fn = getattr(ps_ffi, "is_none", None)
        if callable(is_none_fn):
            return bool(is_none_fn(value))
    pyodide_ffi = sys.modules.get("pyodide.ffi")
    if pyodide_ffi is not None:
        jsnull = getattr(pyodide_ffi, "jsnull", None)
        if jsnull is not None and value is jsnull:
            return True
    js_mod = sys.modules.get("js")
    if js_mod is not None:
        undef = getattr(js_mod, "undefined", None)
        if undef is not None and value is undef:
            return True
    return False


def _coerce_js_length(collection: Any, is_none: Callable[[Any], bool]) -> int | None:
    raw_len = getattr(collection, "length", None)
    if raw_len is None or is_none(raw_len) or isinstance(raw_len, bool):
        return None
    try:
        return int(raw_len)
    except (TypeError, ValueError):
        return None


class _BrowserLocalFile(LocalFile):
    def __init__(
        self,
        js_file: Any,
        *,
        is_none: Callable[[Any], bool] | None = None,
    ) -> None:
        self._js_file = js_file
        self._is_none = is_none or _default_is_nullish

    @property
    def name(self) -> str:
        raw = getattr(self._js_file, "name", "")
        return "" if self._is_none(raw) else str(raw)

    @property
    def size(self) -> int:
        raw = getattr(self._js_file, "size", 0)
        return 0 if self._is_none(raw) else int(raw)

    @property
    def mime_type(self) -> str:
        raw = getattr(self._js_file, "type", "")
        return "" if self._is_none(raw) else str(raw)

    @property
    def last_modified(self) -> int:
        raw = getattr(self._js_file, "lastModified", 0)
        return 0 if self._is_none(raw) else int(raw)

    async def read_bytes(self) -> bytes:
        buf = await self._js_file.arrayBuffer()
        return _array_buffer_to_bytes(buf)

    def read_chunks(self, chunk_size: int = 1024 * 1024) -> AsyncIterator[bytes]:
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {chunk_size}")

        async def _iter() -> AsyncIterator[bytes]:
            total = self.size
            offset = 0
            while offset < total:
                end = min(offset + chunk_size, total)
                buf = await self._js_file.slice(offset, end).arrayBuffer()
                yield _array_buffer_to_bytes(buf)
                offset = end

        return _iter()


def _wrap_file_collection(raw_files: Any, is_none: Callable[[Any], bool]) -> list[LocalFile]:
    if is_none(raw_files) or isinstance(raw_files, (str, bytes)):
        return []
    result: list[LocalFile] = []
    length = _coerce_js_length(raw_files, is_none)
    if length is not None:
        item_fn = getattr(raw_files, "item", None)
        for idx in range(length):
            entry = item_fn(idx) if callable(item_fn) else raw_files[idx]
            if not is_none(entry):
                result.append(entry if isinstance(entry, LocalFile) else _BrowserLocalFile(entry, is_none=is_none))
        return result
    try:
        for entry in raw_files:
            if not is_none(entry):
                result.append(entry if isinstance(entry, LocalFile) else _BrowserLocalFile(entry, is_none=is_none))
    except TypeError:
        return []
    return result


def _collection_has_files(raw_files: Any, is_none: Callable[[Any], bool]) -> bool:
    if is_none(raw_files) or isinstance(raw_files, (str, bytes)):
        return False
    length = _coerce_js_length(raw_files, is_none)
    if length is not None:
        return length > 0
    try:
        return len(raw_files) > 0
    except TypeError:
        return False


def _types_contains_files(raw_types: Any, is_none: Callable[[Any], bool]) -> bool:
    if is_none(raw_types) or isinstance(raw_types, (str, bytes)):
        return False
    length = _coerce_js_length(raw_types, is_none)
    if length is not None:
        return any(str(raw_types[idx]) == "Files" for idx in range(length))
    try:
        return any(str(item) == "Files" for item in raw_types)
    except TypeError:
        return False


class BrowserFilePort(FilePort):
    """Browser ``FilePort`` supporting both main-thread DOM events and ``RemoteDOMEvent``."""

    def __init__(self) -> None:
        self._browser = _resolve_web_globals(
            "BrowserFilePort",
            environment=ENVIRONMENT,
            is_emscripten=IS_EMSCRIPTEN,
            is_worker=IS_WORKER,
            raw_browser=_raw_browser,
        )
        raw_is_none = getattr(getattr(self._browser, "pyscript", None), "ffi", None)
        is_none_fn = getattr(raw_is_none, "is_none", None)
        self._is_none: Callable[[Any], bool] = (
            (lambda v: bool(is_none_fn(v))) if callable(is_none_fn) else _default_is_nullish
        )

    def extract_files(self, event: DOMEvent) -> list[LocalFile]:
        """Extract ``LocalFile`` handles from ``RemoteDOMEvent`` or native DOM events.

        Args:
            event: DOM ``change`` or ``drop`` event.

        Returns:
            List of wrapped :class:`LocalFile` instances.

        """
        if isinstance(event, RemoteDOMEvent):
            remote_files = _wrap_file_collection(event.files, self._is_none)
            if remote_files:
                return remote_files

        dt = getattr(event, "dataTransfer", None)
        if not self._is_none(dt):
            dt_files = _wrap_file_collection(getattr(dt, "files", None), self._is_none)
            if dt_files:
                return dt_files

        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if not self._is_none(node):
                node_files = _wrap_file_collection(getattr(node, "files", None), self._is_none)
                if node_files:
                    return node_files

        return []

    def has_file_payload(self, event: DOMEvent) -> bool:
        """Detect whether ``event`` carries or advertises filesystem files.

        Args:
            event: DOM drag or input event.

        Returns:
            ``True`` if files are present or advertised via ``dataTransfer.types``.

        """
        if isinstance(event, RemoteDOMEvent) and event.has_files:
            return True

        dt = getattr(event, "dataTransfer", None)
        if not self._is_none(dt):
            if _types_contains_files(getattr(dt, "types", None), self._is_none):
                return True
            if _collection_has_files(getattr(dt, "files", None), self._is_none):
                return True

        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if not self._is_none(node) and _collection_has_files(getattr(node, "files", None), self._is_none):
                return True

        return False
