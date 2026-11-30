"""Server-side resource ports for app-package and embedded resources."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from types import MappingProxyType

from webcompy.ports._resource import ResourceNotFoundError, ResourcePort


def _validate_resource_path(path: str, allow_list: frozenset[str]) -> None:
    if not path:
        raise ResourceNotFoundError(path or "<empty>", "server", reason="empty path")
    if path.startswith("/"):
        raise ResourceNotFoundError(path, "server", reason="path must be relative")
    if "\\" in path:
        raise ResourceNotFoundError(path, "server", reason="path must use POSIX separators")
    segments = path.split("/")
    if ".." in segments:
        raise ResourceNotFoundError(path, "server", reason="path contains '..' segments")
    if path not in allow_list:
        raise ResourceNotFoundError(path, "server", reason="not in allow-list")


class ServerResourcePort(ResourcePort):
    """Server-side resource loader that reads files from an app or public directory.

    Args:
        app_package_path: Filesystem root for relative resource resolution.
        allow_list: Set of allowed package-relative POSIX paths.
        cache: Whether to share loaded byte payloads across ``.fresh()`` clones.
            When ``False`` (default), every load reads directly from disk.
        _shared_cache: Internal shared cache passed across ``.fresh()`` clones.

    Attributes:
        cache: Whether cross-request byte caching is enabled.

    """

    def __init__(
        self,
        app_package_path: Path,
        allow_list: frozenset[str],
        *,
        cache: bool = False,
        _shared_cache: dict[str, bytes] | None = None,
    ) -> None:
        self._app_package_path = app_package_path
        self._allow_list = allow_list
        self.cache = cache
        self._shared_cache: dict[str, bytes] | None = (
            _shared_cache if _shared_cache is not None else ({} if cache else None)
        )
        self._recorded: dict[str, bytes] = {}

    def _validate(self, path: str) -> None:
        _validate_resource_path(path, self._allow_list)

    def _resolve(self, path: str) -> Path:
        self._validate(path)
        resolved = (self._app_package_path / path).resolve()
        root_resolved = self._app_package_path.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise ResourceNotFoundError(path, "server", reason="path escapes app package") from exc
        return resolved

    async def load_text(self, path: str) -> str:
        """Load a UTF-8 text resource.

        Args:
            path: Relative POSIX resource path.

        Returns:
            Decoded UTF-8 text content of the resource.

        Raises:
            ResourceNotFoundError: If the resource is missing, unreadable,
                invalid UTF-8, or outside the allow-list.

        """
        if self._shared_cache is not None:
            self._validate(path)
            if path in self._shared_cache:
                raw = self._shared_cache[path]
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ResourceNotFoundError(path, "server", reason=str(exc)) from exc
                self._recorded[path] = raw
                return text

        resolved = self._resolve(path)
        try:
            if self._shared_cache is not None:
                raw = resolved.read_bytes()
                text = raw.decode("utf-8")
                self._shared_cache[path] = raw
                encoded = raw
            else:
                text = resolved.read_text(encoding="utf-8")
                encoded = text.encode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ResourceNotFoundError(path, "server", reason=str(exc)) from exc
        self._recorded[path] = encoded
        return text

    async def load_bytes(self, path: str) -> bytes:
        """Load a binary resource.

        Args:
            path: Relative POSIX resource path.

        Returns:
            Binary content of the resource.

        Raises:
            ResourceNotFoundError: If the resource is missing, unreadable,
                or outside the allow-list.

        """
        if self._shared_cache is not None:
            self._validate(path)
            if path in self._shared_cache:
                content = self._shared_cache[path]
                self._recorded[path] = content
                return content

        resolved = self._resolve(path)
        try:
            content = resolved.read_bytes()
        except OSError as exc:
            raise ResourceNotFoundError(path, "server", reason=str(exc)) from exc
        if self._shared_cache is not None:
            self._shared_cache[path] = content
        self._recorded[path] = content
        return content

    def get_recorded_resources(self) -> dict[str, bytes]:
        """Return recorded resource contents for the current request context.

        Returns:
            Mapping of loaded relative paths to raw byte contents.

        """
        return dict(self._recorded)

    def fresh(self) -> ServerResourcePort:
        """Create a per-request clone with an empty recorded-resource buffer.

        Preserves configuration and shares the byte cache only when ``cache=True``.

        Returns:
            New ``ServerResourcePort`` with isolated per-request recording state.

        """
        return ServerResourcePort(
            app_package_path=self._app_package_path,
            allow_list=self._allow_list,
            cache=self.cache,
            _shared_cache=self._shared_cache,
        )


class InMemoryServerResourcePort(ResourcePort):
    """In-memory server resource port backed by embedded prebuild bytes.

    Serves allow-listed resources with zero filesystem I/O while keeping
    recorded hydration resources strictly isolated per ``.fresh()`` clone.

    Args:
        resources: Mapping from package-relative POSIX paths to raw bytes.
        allow_list: Set of allowed package-relative POSIX paths.

    """

    def __init__(
        self,
        resources: Mapping[str, bytes],
        allow_list: frozenset[str],
    ) -> None:
        self._resources: Mapping[str, bytes] = (
            resources if isinstance(resources, MappingProxyType) else MappingProxyType(dict(resources))
        )
        self._allow_list = allow_list
        self._recorded: dict[str, bytes] = {}

    async def load_text(self, path: str) -> str:
        """Load an embedded UTF-8 text resource from memory.

        Args:
            path: Relative POSIX resource path.

        Returns:
            Decoded UTF-8 text content of the resource.

        Raises:
            ResourceNotFoundError: If the resource is missing, not UTF-8,
                or outside the allow-list.

        """
        _validate_resource_path(path, self._allow_list)
        content = self._resources.get(path)
        if content is None:
            raise ResourceNotFoundError(path, "server", reason="missing embedded resource")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ResourceNotFoundError(path, "server", reason=str(exc)) from exc
        self._recorded[path] = content
        return text

    async def load_bytes(self, path: str) -> bytes:
        """Load an embedded binary resource from memory.

        Args:
            path: Relative POSIX resource path.

        Returns:
            Binary content of the resource.

        Raises:
            ResourceNotFoundError: If the resource is missing or outside
                the allow-list.

        """
        _validate_resource_path(path, self._allow_list)
        content = self._resources.get(path)
        if content is None:
            raise ResourceNotFoundError(path, "server", reason="missing embedded resource")
        self._recorded[path] = content
        return content

    def get_recorded_resources(self) -> dict[str, bytes]:
        """Return recorded resource contents for the current request context.

        Returns:
            Mapping of loaded relative paths to raw byte contents.

        """
        return dict(self._recorded)

    def fresh(self) -> InMemoryServerResourcePort:
        """Create a per-request clone sharing the immutable embedded bytes map.

        Returns:
            New ``InMemoryServerResourcePort`` with empty per-request recordings.

        """
        return InMemoryServerResourcePort(
            resources=self._resources,
            allow_list=self._allow_list,
        )


class _RecordingResourcePortAdapter(ResourcePort):
    def __init__(self, inner: ResourcePort) -> None:
        self._inner = inner
        self._recorded: dict[str, bytes] = {}

    async def load_text(self, path: str) -> str:
        text = await self._inner.load_text(path)
        self._recorded[path] = text.encode("utf-8")
        return text

    async def load_bytes(self, path: str) -> bytes:
        content = await self._inner.load_bytes(path)
        self._recorded[path] = content
        return content

    async def preload(self, paths: Iterable[str]) -> None:
        await self._inner.preload(paths)

    def get_recorded_resources(self) -> dict[str, bytes]:
        return dict(self._recorded)

    def fresh(self) -> _RecordingResourcePortAdapter:
        return _RecordingResourcePortAdapter(self._inner)
