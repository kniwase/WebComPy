"""Browser local file port wrapping native and structured-cloned JS ``File`` handles."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.files._local_file import LocalFile
from webcompy.ports._dom import DOMEvent
from webcompy.ports._file import FilePort
from webcompy.ports._remote._dom import RemoteDOMEvent
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER, is_live_client


def _array_buffer_to_bytes(buf: Any) -> bytes:
    if isinstance(buf, (bytes, bytearray, memoryview)):
        return bytes(buf)
    js_mod = import_module("js")
    return bytes(js_mod.Uint8Array.new(buf).to_bytes())


def _is_js_nullish(value: Any) -> bool:
    if value is None:
        return True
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


class _BrowserLocalFile(LocalFile):
    def __init__(self, js_file: Any) -> None:
        self._js_file = js_file

    @property
    def name(self) -> str:
        raw = getattr(self._js_file, "name", "")
        return "" if _is_js_nullish(raw) else str(raw)

    @property
    def size(self) -> int:
        raw = getattr(self._js_file, "size", 0)
        return 0 if _is_js_nullish(raw) else int(raw)

    @property
    def mime_type(self) -> str:
        raw = getattr(self._js_file, "type", "")
        return "" if _is_js_nullish(raw) else str(raw)

    @property
    def last_modified(self) -> int:
        raw = getattr(self._js_file, "lastModified", 0)
        return 0 if _is_js_nullish(raw) else int(raw)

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


def _wrap_file_collection(raw_files: Any) -> list[LocalFile]:
    if _is_js_nullish(raw_files) or isinstance(raw_files, (str, bytes)):
        return []
    result: list[LocalFile] = []
    length = getattr(raw_files, "length", None)
    if isinstance(length, int):
        item_fn = getattr(raw_files, "item", None)
        for idx in range(length):
            entry = item_fn(idx) if callable(item_fn) else raw_files[idx]
            if not _is_js_nullish(entry):
                result.append(entry if isinstance(entry, LocalFile) else _BrowserLocalFile(entry))
        return result
    try:
        for entry in raw_files:
            if not _is_js_nullish(entry):
                result.append(entry if isinstance(entry, LocalFile) else _BrowserLocalFile(entry))
    except TypeError:
        return []
    return result


def _collection_has_files(raw_files: Any) -> bool:
    if _is_js_nullish(raw_files) or isinstance(raw_files, (str, bytes)):
        return False
    length = getattr(raw_files, "length", None)
    if isinstance(length, int):
        return length > 0
    try:
        return len(raw_files) > 0
    except TypeError:
        return False


def _types_contains_files(raw_types: Any) -> bool:
    if _is_js_nullish(raw_types) or isinstance(raw_types, (str, bytes)):
        return False
    length = getattr(raw_types, "length", None)
    if isinstance(length, int):
        return any(str(raw_types[idx]) == "Files" for idx in range(length))
    try:
        return any(str(item) == "Files" for item in raw_types)
    except TypeError:
        return False


class BrowserFilePort(FilePort):
    """Browser ``FilePort`` supporting both main-thread DOM events and ``RemoteDOMEvent``."""

    def __init__(self) -> None:
        if not (IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)):
            raise WebComPyException("BrowserFilePort is only available in browser or worker environment")

    def extract_files(self, event: DOMEvent) -> list[LocalFile]:
        """Extract ``LocalFile`` handles from ``RemoteDOMEvent`` or native DOM events.

        Args:
            event: DOM ``change`` or ``drop`` event.

        Returns:
            List of wrapped :class:`LocalFile` instances.

        """
        if isinstance(event, RemoteDOMEvent):
            remote_files = _wrap_file_collection(event.files)
            if remote_files:
                return remote_files

        dt = getattr(event, "dataTransfer", None)
        if not _is_js_nullish(dt):
            dt_files = _wrap_file_collection(getattr(dt, "files", None))
            if dt_files:
                return dt_files

        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if not _is_js_nullish(node):
                node_files = _wrap_file_collection(getattr(node, "files", None))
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
        if not _is_js_nullish(dt):
            if _types_contains_files(getattr(dt, "types", None)):
                return True
            if _collection_has_files(getattr(dt, "files", None)):
                return True

        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if not _is_js_nullish(node) and _collection_has_files(getattr(node, "files", None)):
                return True

        return False
