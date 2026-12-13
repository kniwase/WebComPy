"""Declarative Web Worker definitions and per-application worker registries."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.rpc._registry import ProcedureRegistry

EXECUTOR_WORKER_NAME = "__webcompy_executor__"
"""Reserved logical worker name for the built-in executor worker pool."""


class WebWorker:
    """Declaration and local RPC contract registry for a dedicated Web Worker.

    A ``WebWorker`` identifies a logical background worker by unique ``name``,
    tracks optional worker entry configuration (``script``, ``entrypoint``,
    ``config``, ``inherit_config``), and owns a dedicated
    :class:`ProcedureRegistry` where :class:`Procedure` and
    :class:`StreamingProcedure` contracts are bound.

    Args:
        name: Logical non-empty unique identifier for this worker.
        script: Worker entry script URL or path loaded in browser runtimes.
        entrypoint: Dotted import specification of the worker handler module.
        config: Optional PyScript configuration mapping passed to ``PyWorker``.
        inherit_config: Whether to merge inherited base runtime configuration
            and page worker config metadata underneath ``config`` (``True``),
            or replace inherited configuration completely (``False``).

    Attributes:
        name: Logical unique identifier of the worker.
        script: Configured worker script URL or ``None``.
        entrypoint: Dotted import specification of the worker handler module.
        config: Optional PyScript worker configuration mapping or ``None``.
        inherit_config: Whether inherited runtime and metadata configuration is
            merged underneath ``config``.
        rpc: Dedicated :class:`ProcedureRegistry` holding bound contracts.

    Raises:
        ValueError: If ``name`` is not a non-empty string.
        TypeError: If ``inherit_config`` is not a ``bool``.

    """

    def __init__(
        self,
        name: str,
        *,
        script: str | None = None,
        entrypoint: str = "",
        config: Mapping[str, Any] | None = None,
        inherit_config: bool = True,
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("WebWorker name must be a non-empty string")
        if not isinstance(inherit_config, bool):
            raise TypeError("WebWorker inherit_config must be a bool")
        self._name = name
        self._script = script
        self._entrypoint = entrypoint
        self._config: dict[str, Any] | None = dict(config) if config is not None else None
        self._inherit_config = inherit_config
        self._rpc = ProcedureRegistry()

    @property
    def name(self) -> str:
        """Return the logical unique name of this worker."""
        return self._name

    @property
    def script(self) -> str | None:
        """Return the configured worker script URL or ``None``."""
        return self._script

    @property
    def entrypoint(self) -> str:
        """Return the dotted worker handler entrypoint specification."""
        return self._entrypoint

    @property
    def config(self) -> Mapping[str, Any] | None:
        """Return a copy of the optional PyScript configuration mapping, or ``None``."""
        return dict(self._config) if self._config is not None else None

    @property
    def inherit_config(self) -> bool:
        """Return whether inherited runtime and metadata configuration is merged."""
        return self._inherit_config

    @property
    def rpc(self) -> ProcedureRegistry:
        """Return the :class:`ProcedureRegistry` scoped to this worker."""
        return self._rpc

    def bind(self, contract: Any, impl: Callable[..., Any] | None = None) -> Any:
        """Bind an RPC implementation to a contract on this worker.

        Supports :class:`Procedure` and :class:`StreamingProcedure` contracts in
        either two-argument or decorator form. ``Subscription`` contracts are
        rejected because Web Worker channels do not expose push subscriptions.

        Args:
            contract: RPC contract declaration to bind.
            impl: Implementation function or generator, or ``None`` to act as
                a decorator factory.

        Returns:
            ``None`` when bound directly, or a decorator when ``impl`` is
            omitted.

        Raises:
            TypeError: If ``contract`` is not a valid RPC contract type.
            WebComPyException: If ``contract`` is a ``Subscription`` or fails
                contract signature validation.

        """
        from webcompy.rpc._contracts import Subscription

        if isinstance(contract, Subscription):
            raise WebComPyException("Subscriptions are not supported on WebWorker")
        try:
            return self._rpc.bind(contract, impl)
        except TypeError:
            raise


class WorkerRegistry:
    """Registry storing unique :class:`WebWorker` declarations per application."""

    def __init__(self) -> None:
        self._workers: dict[str, WebWorker] = {}

    def register(self, worker: WebWorker) -> WebWorker:
        """Register a :class:`WebWorker` instance under its unique name.

        Args:
            worker: Worker declaration to register.

        Returns:
            The registered :class:`WebWorker`.

        Raises:
            ValueError: If the worker name is empty, reserved, or already
                registered.

        """
        if not isinstance(worker.name, str) or not worker.name.strip():
            raise ValueError("Worker name must be a non-empty string")
        if worker.name == EXECUTOR_WORKER_NAME:
            raise ValueError(f"WebWorker name {EXECUTOR_WORKER_NAME!r} is reserved for the built-in executor")
        if worker.name in self._workers:
            raise ValueError(f"WebWorker {worker.name!r} is already registered")
        self._workers[worker.name] = worker
        return worker

    def get(self, name: str) -> WebWorker | None:
        """Return the registered worker for ``name``, or ``None`` if absent.

        Args:
            name: Logical name of the worker to resolve.

        Returns:
            The matching :class:`WebWorker`, or ``None``.

        """
        return self._workers.get(name)

    def names(self) -> tuple[str, ...]:
        """Return registered worker names in registration order.

        Returns:
            Tuple of registered worker names.

        """
        return tuple(self._workers.keys())

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._workers

    def __iter__(self) -> Iterator[WebWorker]:
        return iter(self._workers.values())

    def __len__(self) -> int:
        return len(self._workers)
