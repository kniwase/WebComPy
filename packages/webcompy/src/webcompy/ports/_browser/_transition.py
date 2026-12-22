"""Browser transition port (animation frames, timeouts, computed style)."""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._dom import DOMNode
from webcompy.ports._transition import TransitionPort, TransitionStyle
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserTransitionStyle:
    def __init__(self, style: Any) -> None:
        self._style = style

    def get_property_value(self, name: str) -> str:
        value = self._style.getPropertyValue(name)
        return str(value) if value is not None else ""


class BrowserTransitionPort(TransitionPort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserTransitionPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser
        self._ffi = import_module("pyodide.ffi")

    @property
    def enabled(self) -> bool:
        return True

    def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]:
        window = self._browser.window
        ffi = self._ffi
        first_id: Any = None
        second_id: Any = None
        first_proxy: Any = None
        second_proxy: Any = None
        cancelled = False

        def _destroy_first() -> None:
            nonlocal first_proxy
            proxy = first_proxy
            first_proxy = None
            if proxy is not None and hasattr(proxy, "destroy"):
                proxy.destroy()

        def _destroy_second() -> None:
            nonlocal second_proxy
            proxy = second_proxy
            second_proxy = None
            if proxy is not None and hasattr(proxy, "destroy"):
                proxy.destroy()

        def _second(*_args: Any) -> None:
            try:
                if not cancelled:
                    callback()
            finally:
                _destroy_second()

        def _first(*_args: Any) -> None:
            nonlocal second_id, second_proxy
            try:
                if not cancelled:
                    second_proxy = ffi.create_proxy(_second)
                    second_id = window.requestAnimationFrame(second_proxy)
            finally:
                _destroy_first()

        first_proxy = ffi.create_proxy(_first)
        first_id = window.requestAnimationFrame(first_proxy)

        def _cancel() -> None:
            nonlocal cancelled
            cancelled = True
            if first_id is not None:
                window.cancelAnimationFrame(first_id)
            if second_id is not None:
                window.cancelAnimationFrame(second_id)
            _destroy_first()
            _destroy_second()

        return _cancel

    def schedule_timeout(
        self,
        callback: Callable[[], Any],
        delay_ms: float,
    ) -> Callable[[], None]:
        window = self._browser.window
        proxy: Any = None
        cancelled = False

        def _destroy() -> None:
            nonlocal proxy
            current = proxy
            proxy = None
            if current is not None and hasattr(current, "destroy"):
                current.destroy()

        def _run(*_args: Any) -> None:
            try:
                if not cancelled:
                    callback()
            finally:
                _destroy()

        proxy = self._ffi.create_proxy(_run)
        timer_id = window.setTimeout(proxy, delay_ms)

        def _cancel() -> None:
            nonlocal cancelled
            cancelled = True
            window.clearTimeout(timer_id)
            _destroy()

        return _cancel

    def get_computed_style(self, node: DOMNode) -> TransitionStyle:
        style = self._browser.window.getComputedStyle(node)
        return BrowserTransitionStyle(style)
