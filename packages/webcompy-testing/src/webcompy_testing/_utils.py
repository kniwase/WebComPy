"""Async execution helpers for synchronous test contexts."""

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar, cast

T = TypeVar("T")


def run_sync(coro: Coroutine[Any, Any, T]) -> T:
    """Run a coroutine, handling nested event loops from pytest-asyncio.

    Args:
        coro: Coroutine to execute.

    Returns:
        The coroutine's result.

    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    else:
        import nest_asyncio2

        if not getattr(loop, "_nest_asyncio_patched", False):
            nest_asyncio2.apply(loop)
            cast("Any", loop)._nest_asyncio_patched = True
        return loop.run_until_complete(coro)
