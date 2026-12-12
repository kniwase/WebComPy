"""Web Worker communication port abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class PeerChannelRequest:
    """Transport-level descriptor for a peer-to-peer worker channel request.

    Emitted by a worker control bridge when requesting a direct peer channel
    to another worker so port layers remain decoupled from worker declarations.

    Attributes:
        req_id: Correlation identifier assigned by the requesting worker.
        target: Logical unique name of the destination worker.
        shared: Whether to share a pooled target instance (``True``) or
            allocate an isolated dedicated target instance (``False``).
        script: Optional explicit target worker script URL.
        entrypoint: Optional dotted entrypoint specification for the target.
        config: Optional PyScript worker configuration mapping.
        inherit_config: Whether inherited host/metadata configuration applies
            when spawning the target worker.

    """

    req_id: int
    target: str
    shared: bool = True
    script: str | None = None
    entrypoint: str = ""
    config: Mapping[str, Any] | None = None
    inherit_config: bool = True


class WorkerDescriptor(Protocol):
    """Minimal structural description of a Web Worker target.

    Allows port implementations to spawn workers without importing concrete
    worker definition classes from the worker runtime subpackage. Custom
    implementations may optionally expose a boolean ``inherit_config`` attribute
    (defaulting to ``True`` when omitted).

    Attributes:
        name: Logical unique name identifying the worker.
        script: Worker entry script URL or path, if configured.
        entrypoint: Dotted import specification of the worker handler module.
        config: Optional PyScript worker configuration mapping.

    """

    @property
    def name(self) -> str:
        """Return the logical unique name of the worker."""
        ...

    @property
    def script(self) -> str | None:
        """Return the worker entry script URL or ``None`` if unset."""
        ...

    @property
    def entrypoint(self) -> str:
        """Return the worker entrypoint module specification."""
        ...

    @property
    def config(self) -> Mapping[str, Any] | None:
        """Return the optional PyScript configuration mapping."""
        ...


class WorkerConnection(ABC):
    """Active bidirectional messaging handle to a spawned Web Worker.

    Frames consist of a serialized control string paired with an ordered tuple
    of detached binary buffers transferred alongside the frame.

    Attributes:
        noop: Whether this connection is an SSR no-op placeholder.
        ready: Whether the connection is ready to exchange messages.

    """

    @property
    def noop(self) -> bool:
        """Whether this connection is an SSR no-op placeholder.

        Returns:
            ``True`` for server no-op connections, ``False`` otherwise.

        """
        return False

    @property
    @abstractmethod
    def ready(self) -> bool:
        """Whether the worker connection is ready to exchange messages.

        Returns:
            ``True`` while connected and open, ``False`` once closed.

        """
        ...

    @abstractmethod
    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Send an encoded frame paired with optional transferable buffers.

        Args:
            payload: Serialized JSON frame payload string.
            buffers: Ordered binary buffers referenced by the payload.

        """
        ...

    @abstractmethod
    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        """Register the callback invoked for each inbound worker frame.

        Args:
            callback: Callable receiving ``(payload, buffers)`` tuples.

        """
        ...

    @abstractmethod
    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Register the callback invoked when the worker reports a fatal error.

        Args:
            callback: Callable receiving the error instance.

        """
        ...

    @abstractmethod
    async def close(self) -> None:
        """Terminate or detach the connection and release its listeners."""
        ...

    def _close_sync(self) -> None:  # noqa: B027
        """Synchronously release listeners and handles during scope disposal."""

    def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None:  # noqa: B027
        """Register a handler invoked for inbound peer channel requests.

        Args:
            handler: Callback receiving each :class:`PeerChannelRequest` from
                the connected worker.

        """

    def on_peer_release(self, handler: Callable[[str], None]) -> None:  # noqa: B027
        """Register a handler invoked when a worker releases a peer lease.

        Args:
            handler: Callback receiving the released ``lease_id`` string.

        """

    def reject_peer_request(self, req_id: int, error: str) -> None:  # noqa: B027
        """Notify the connected worker that a peer channel request failed.

        Args:
            req_id: Request correlation identifier from the originating
                :class:`PeerChannelRequest`.
            error: Failure message reported to the requesting worker.

        """


class WorkerPort(ABC):
    """Port interface for spawning Web Worker connections.

    Attributes:
        noop: Whether this port operates as an SSR no-op placeholder.

    """

    noop: bool = False

    @abstractmethod
    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Spawn or connect to a worker described by ``worker``.

        Args:
            worker: Descriptor specifying worker identity, script, and config.

        Returns:
            An open :class:`WorkerConnection` ready for messaging.

        """
        ...

    def bridge_peer(
        self,
        caller: WorkerConnection,
        target: WorkerConnection,
        *,
        req_id: int,
        lease_id: str | None = None,
    ) -> None:
        """Bridge a direct peer channel between ``caller`` and ``target``.

        Args:
            caller: Connected handle to the worker requesting peer access.
            target: Connected handle to the destination target worker.
            req_id: Correlation identifier originating on ``caller``.
            lease_id: Optional broker lease identifier for dedicated channels.

        Raises:
            NotImplementedError: When a concrete port does not support
                peer-to-peer channel bridging.

        """
        raise NotImplementedError("WorkerPort.bridge_peer is not implemented by this port")
