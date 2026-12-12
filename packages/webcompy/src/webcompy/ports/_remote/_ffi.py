"""Pure-Python FFI port pass-through for worker-hosted app contexts."""

from __future__ import annotations

from typing import Any

from webcompy.ports._ffi import FFIPort


class WorkerFFIPort(FFIPort):
    """Pure-Python ``FFIPort`` pass-through used inside worker render contexts."""

    def create_proxy(self, obj: Any) -> Any:
        """Return ``obj`` unchanged because worker shadow DOM stores Python callables directly.

        Args:
            obj: Python callable or object.

        Returns:
            ``obj`` unchanged.

        """
        return obj

    def destroy_proxy(self, proxy: Any) -> None:
        """No-op because worker shadow DOM does not allocate FFI event proxies.

        Args:
            proxy: Previously returned callable or proxy object.

        """
        return None

    def is_none(self, obj: Any) -> bool:
        """Return whether ``obj`` is ``None``.

        Args:
            obj: Value to inspect.

        Returns:
            ``True`` when ``obj is None``.

        """
        return obj is None

    def to_js(self, obj: Any) -> Any:
        """Return ``obj`` unchanged inside the worker FFI port.

        Args:
            obj: Python object.

        Returns:
            ``obj`` unchanged.

        """
        return obj

    def assign(self, target: Any, source: Any) -> None:
        """Update ``target`` mapping with entries from ``source``.

        Args:
            target: Destination mapping.
            source: Source mapping.

        """
        target.update(source)
