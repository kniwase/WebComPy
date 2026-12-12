"""Server-side no-op Web Worker port."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort


class ServerWorkerConnection(WorkerConnection):
    """Server-side no-op ``WorkerConnection``.

    Attributes:
        noop: Always ``True`` during server rendering.
        ready: Always ``False`` because no worker is running.

    """

    @property
    def noop(self) -> bool:
        """Whether this connection is an SSR no-op placeholder."""
        return True

    @property
    def ready(self) -> bool:
        """Whether the connection is ready (always ``False`` during SSR)."""
        return False

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Ignore outbound sends during SSR.

        Args:
            payload: Serialized frame payload string.
            buffers: Transferable binary buffers.

        """

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        """Ignore message listener registration during SSR.

        Args:
            callback: Message handler callback.

        """

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Ignore error listener registration during SSR.

        Args:
            callback: Error handler callback.

        """

    async def close(self) -> None:
        """Close the no-op SSR connection."""

    def _close_sync(self) -> None:
        """Synchronously release the no-op SSR connection."""


class ServerWorkerPort(WorkerPort):
    """Server-side no-op ``WorkerPort``.

    Attributes:
        noop: Always ``True`` for SSR no-op ports.

    """

    noop: bool = True

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Return a closed no-op connection without spawning a worker.

        Args:
            worker: Worker descriptor.

        Returns:
            No-op :class:`ServerWorkerConnection`.

        """
        return ServerWorkerConnection()

    def bridge_peer(
        self,
        caller: WorkerConnection,
        target: WorkerConnection,
        *,
        req_id: int,
        lease_id: str | None = None,
    ) -> None:
        """Perform no operation for peer bridging during SSR.

        Args:
            caller: Connected handle to the requesting worker.
            target: Connected handle to the target worker.
            req_id: Request correlation identifier originating on ``caller``.
            lease_id: Optional broker lease identifier.

        """
