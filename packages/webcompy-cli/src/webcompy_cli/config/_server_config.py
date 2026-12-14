"""Server configuration dataclasses."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlette.types import ASGIApp

    from webcompy_server._plugin import ServerPlugin


@dataclass
class WebComPyServerConfig:
    """Configuration for the development server, ASGI mounts, and server plugins.

    Args:
        port: TCP port the server listens on.
        dev: Whether to run in development mode with live reload.
        mounts: Callable returning additional ``{prefix: app}`` ASGI mounts.
        plugins: Sequence of server-only :class:`ServerPlugin` instances, or a
            zero-argument factory returning them. Never bundled into browser
            wheels.

    Attributes:
        port: TCP port the server listens on.
        dev: Whether to run in development mode with live reload.
        mounts: Callable returning additional ``{prefix: app}`` ASGI mounts.
        plugins: Configured server-only plugins or factory callable.

    """

    port: int = 8080
    dev: bool = False
    mounts: Callable[[], dict[str, ASGIApp]] | None = None
    plugins: Sequence[ServerPlugin] | Callable[[], Sequence[ServerPlugin]] = ()


@dataclass
class LockfileSyncConfig:
    """Configuration for syncing the lock file with project manifests.

    Args:
        requirements_path: Path to the ``requirements.txt`` file used for
            ``sync`` and ``export``, or ``None`` to auto-discover.
        sync_group: Optional dependency group name in ``pyproject.toml``
            to compare against the lock file.

    Attributes:
        requirements_path: Path to the ``requirements.txt`` file used for
            ``sync`` and ``export``, or ``None`` to auto-discover.
        sync_group: Optional dependency group name in ``pyproject.toml``
            to compare against the lock file.

    """

    requirements_path: str | None = None
    sync_group: str | None = None
