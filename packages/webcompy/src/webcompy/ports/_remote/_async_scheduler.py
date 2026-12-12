"""Async scheduler port for App Workers preserving render-task scoping."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from logging import getLogger
from typing import Any

from webcompy.ports._async_scheduler import AsyncSchedulerPort

_logger = getLogger(__name__)

_MAX_DRAIN_ITERATIONS = 1000


class WorkerAsyncSchedulerPort(AsyncSchedulerPort):
    """``AsyncSchedulerPort`` scheduling tasks on the active asyncio loop.

    Honors ``render=True`` versus ``render=False`` scoping so initial hydration
    only awaits render tasks without blocking on background event-stream or
    WebSocket pumps.
    """

    def __init__(self) -> None:
        self._registry: list[tuple[asyncio.Task[Any], bool]] = []

    def schedule(
        self,
        coro: Coroutine[Any, Any, Any],
        *,
        render: bool = False,
    ) -> asyncio.Task[Any]:
        """Schedule ``coro`` as an ``asyncio.Task`` and track its render flag.

        Args:
            coro: Coroutine to schedule on the active event loop.
            render: Whether this task participates in ``await_pending(only_render=True)``.

        Returns:
            Created ``asyncio.Task`` handle.

        """
        task = asyncio.ensure_future(coro)
        self._registry.append((task, render))
        task.add_done_callback(self._on_done)
        return task

    def _on_done(self, task: asyncio.Task[Any]) -> None:
        for entry in self._registry:
            if entry[0] is task:
                self._registry.remove(entry)
                break

    async def await_pending(self, *, only_render: bool = False) -> None:
        """Drain currently tracked tasks, optionally filtering to ``render=True`` tasks.

        Args:
            only_render: When ``True``, await only tasks scheduled with
                ``render=True`` and return without waiting on non-render tasks.

        """
        iteration = 0
        while True:
            current = asyncio.current_task()
            pending = [
                task
                for task, render in self._registry
                if task is not current and not task.done() and (render if only_render else True)
            ]
            if not pending:
                break
            await asyncio.gather(*pending, return_exceptions=True)
            iteration += 1
            if iteration > _MAX_DRAIN_ITERATIONS:
                _logger.warning(
                    "WorkerAsyncSchedulerPort.await_pending exceeded %d drain iterations (%d tasks still registered)",
                    _MAX_DRAIN_ITERATIONS,
                    len(self._registry),
                )
                break
