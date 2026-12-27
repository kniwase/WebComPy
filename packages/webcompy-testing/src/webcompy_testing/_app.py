"""Context manager for mocking ``WebComPyApp.run`` in tests."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, cast

from webcompy.app._app import WebComPyApp

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


@contextmanager
def mock_app_run() -> Generator[None]:
    """Suppress ``WebComPyApp.run`` inside the context.

    Yields:
        None: Control to the caller while ``WebComPyApp.run`` is replaced
            with a no-op; the original method is restored on exit.

    """
    original: Callable[..., Any] = WebComPyApp.run

    def _noop(self: object, selector: str | None = None) -> None:
        pass

    app_cls = cast("Any", WebComPyApp)
    app_cls.run = _noop
    try:
        yield
    finally:
        app_cls.run = original
