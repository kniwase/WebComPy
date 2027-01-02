"""Build configuration for WebComPy projects."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Literal

from webcompy_cli.config._pwa_config import PWAConfig
from webcompy_cli.config._server_config import LockfileSyncConfig, WebComPyServerConfig
from webcompy_server._static_route import StaticRoute


class _Sentinel:
    pass


_UNSET: _Sentinel = _Sentinel()


@dataclass
class WorkerBuildConfig:
    """Build-time configuration for a single registered Web Worker.

    Allows isolating worker-specific code and third-party packages from the
    main-thread bundle so main startup can remain free of worker-only imports
    and unused dependencies.

    Args:
        dependencies: Explicit package names required by the worker, or
            ``None`` to resolve from ``dependencies_from``, the worker's own
            ``pyproject.toml`` (when ``package_path`` is set), or an empty
            list. Mutually exclusive with ``dependencies_from``.
        dependencies_from: Optional dependency group name in
            ``pyproject.toml`` (``[project.optional-dependencies.<group>]``) to
            resolve worker packages from. When ``package_path`` is set, reads
            from the external worker's ``pyproject.toml``; otherwise reads from
            the main project's ``pyproject.toml``. Mutually exclusive with
            ``dependencies``.
        package_path: Path to an external pure-Python worker package directory
            or project root (containing ``__init__.py``, ``src/<pkg>/``, or a
            flat ``<pkg>/`` layout). Relative paths resolve against
            ``WebComPyBuildConfig.app_package_path``. Native extensions
            (``.so``, ``.pyd``, ``.dylib``), overlaps with
            ``app_package_path``, and package names matching ``webcompy`` or
            the main application package are rejected.

    Attributes:
        dependencies: Explicit worker package names, or ``None``.
        dependencies_from: Optional ``pyproject.toml`` group name, or ``None``.
        package_path: External worker package path, or ``None``.

    """

    dependencies: list[str] | None = None
    dependencies_from: str | None = None
    package_path: str | Path | None = None


@dataclass
class WebComPyBuildConfig:
    """Build configuration for a WebComPy application package.

    Collects all options controlling dependency resolution, wheel
    building, resource handling, and serving. ``app_package_path`` and
    ``app`` are derived from ``app_module``/``app_var`` in
    ``__post_init__``.

    Args:
        app_module: Python module containing the application instance.
        app_var: Attribute name of the application inside ``app_module``.
        dependencies: Explicit browser dependency names, or ``None`` to
            discover from ``pyproject.toml``.
        dependencies_from: Optional dependency group name in
            ``pyproject.toml`` to resolve ``dependencies`` from.
        workers: Optional mapping of registered worker names to per-worker
            ``WorkerBuildConfig`` dependency and external package declarations.
        resources: Glob patterns selecting resource files, or ``None`` for
            the default includes. An empty list disables resources.
        resource_exclude: Glob patterns excluding resource files.
        version: Application version string, or ``None`` for ``"0.0.0"``.
        serve_all_deps: Whether to bundle all pure-Python dependencies
            into the app wheel.
        wasm_serving: How WASM packages are served, or ``None`` to
            resolve from ``standalone``.
        runtime_serving: How the Pyodide runtime is served, or
            ``None`` to resolve from ``standalone``.
        standalone: Whether to serve all assets locally.
        single_file: Whether ``webcompy generate`` emits a self-contained
            single ``index.html`` with inline assets.
        wheel_mode: Wheel bundling mode.
        resource_transfer: How resource files are transferred to the
            browser.
        dist: Output directory for the static site.
        static_files_dir: Directory housing static files relative to the
            app package path.
        prebuild_dir: Default directory for materialized prebuild outputs,
            resolved relative to ``app_package_path`` when relative.
        prerender: Build-time prerender depth policy (``"none"``,
            ``"static"``, or ``"all"``).
        lockfile_sync_config: Configuration for lock file synchronization.
        server: Server configuration.
        pwa: Progressive Web App build configuration.
        static_routes: Optional zero-argument callable returning virtual
            ``StaticRoute`` endpoints to serve and export during SSG.
        allow_secret_like_files: Pinpoint POSIX relative paths or glob patterns
            explicitly permitted by the CLI secret file guard. Must be a
            sequence of strings (bare ``str`` values are rejected).

    Attributes:
        app_module: Python module containing the application instance.
        app_var: Attribute name of the application inside ``app_module``.
        app: The application instance resolved from ``app_module``/
            ``app_var``.
        app_package_path: Directory containing the application package,
            derived from ``app_module``.
        dependencies: Explicit browser dependency names, or ``None`` to
            discover from ``pyproject.toml``.
        dependencies_from: Optional dependency group name in
            ``pyproject.toml`` to resolve ``dependencies`` from.
        workers: Optional mapping of worker names to ``WorkerBuildConfig``
            declarations.
        resources: Glob patterns selecting resource files, or ``None`` for
            the default includes.
        resource_exclude: Glob patterns excluding resource files.
        version: Application version string, or ``None`` for ``"0.0.0"``.
        serve_all_deps: Whether to bundle all pure-Python dependencies
            into the app wheel.
        wasm_serving: How WASM packages are served.
        runtime_serving: How the Pyodide runtime is served.
        standalone: Whether to serve all assets locally.
        single_file: Whether ``webcompy generate`` emits a self-contained
            single ``index.html`` with inline assets.
        wheel_mode: Wheel bundling mode.
        resource_transfer: How resource files are transferred.
        dist: Output directory for the static site.
        static_files_dir: Directory housing static files.
        prebuild_dir: Default output directory for prebuilt artifacts.
        prerender: Build-time prerender depth policy.
        lockfile_sync_config: Configuration for lock file synchronization.
        server: Server configuration.
        pwa: Progressive Web App build configuration.
        static_routes: Optional zero-argument callable returning virtual
            ``StaticRoute`` endpoints.
        allow_secret_like_files: Normalized tuple of explicitly allowed
            secret-like relative paths or glob patterns.

    """

    app_module: ModuleType
    app_var: str = "app"
    dependencies: list[str] | None = None
    dependencies_from: str | None = None
    workers: dict[str, WorkerBuildConfig] | None = None
    resources: list[str] | None = None
    resource_exclude: list[str] | None = None
    version: str | None = None
    serve_all_deps: bool = True
    wasm_serving: Literal["cdn", "local"] | None = None
    runtime_serving: Literal["cdn", "local"] | None = None
    standalone: bool = False
    single_file: bool = False
    wheel_mode: Literal["bundled", "split"] = "bundled"
    resource_transfer: Literal["used", "all-text"] = "used"
    dist: str = "dist"
    static_files_dir: str = "static"
    prebuild_dir: str = ".webcompy-build"
    prerender: Literal["none", "static", "all"] = "none"
    lockfile_sync_config: LockfileSyncConfig | None = None
    server: WebComPyServerConfig = field(default_factory=WebComPyServerConfig)
    pwa: PWAConfig = field(default_factory=PWAConfig)
    static_routes: Callable[[], Sequence[StaticRoute]] | None = None
    allow_secret_like_files: Sequence[str] = ()
    _modules_dir: Path | None = field(default=None, init=False, repr=False)
    _lockfile_path: Path | None = field(default=None, init=False, repr=False)

    def __post_init__(self):
        if self.resource_transfer not in ("used", "all-text"):
            from webcompy.exception import WebComPyException

            raise WebComPyException(
                f"Invalid resource_transfer: {self.resource_transfer!r}. Valid values: 'used', 'all-text'"
            )
        if self.prerender not in ("none", "static", "all"):
            from webcompy.exception import WebComPyException

            raise WebComPyException(f"Invalid prerender: {self.prerender!r}. Valid values: 'none', 'static', 'all'")
        if not isinstance(self.prebuild_dir, str) or not self.prebuild_dir.strip():
            from webcompy.exception import WebComPyException

            raise WebComPyException("Invalid prebuild_dir: must be a non-empty path string")
        if isinstance(self.allow_secret_like_files, (str, bytes)) or not isinstance(
            self.allow_secret_like_files, Sequence
        ):
            from webcompy.exception import WebComPyException

            raise WebComPyException(
                "Invalid allow_secret_like_files: expected a sequence of relative path strings or glob patterns, "
                f"got {type(self.allow_secret_like_files).__name__}"
            )
        normalized_allow: list[str] = []
        for item in self.allow_secret_like_files:
            if not isinstance(item, str) or not item.strip():
                from webcompy.exception import WebComPyException

                raise WebComPyException("Invalid allow_secret_like_files entry: each pattern must be a non-empty str")
            normalized_allow.append(item)
        self.allow_secret_like_files = tuple(normalized_allow)
        module_file = self.app_module.__file__
        if module_file is None:
            from webcompy.exception import WebComPyException

            raise WebComPyException(f"App module {self.app_module.__name__!r} has no __file__ attribute")
        self.app_package_path = Path(module_file).parent
        self.app = getattr(self.app_module, self.app_var)
        self._explicit_wasm_serving: Literal["cdn", "local"] | _Sentinel = (
            self.wasm_serving if self.wasm_serving is not None else _UNSET
        )
        self._explicit_runtime_serving: Literal["cdn", "local"] | _Sentinel = (
            self.runtime_serving if self.runtime_serving is not None else _UNSET
        )
        self.resolve_standalone()
        self.validate_single_file()

    def validate_single_file(self) -> None:
        """Validate ``single_file`` against mutually exclusive build options.

        Raises:
            WebComPyException: If ``single_file`` is not a boolean, or if
                ``single_file=True`` is combined with ``standalone=True``,
                resolved ``wasm_serving="local"``, resolved
                ``runtime_serving="local"``, ``pwa.enabled=True``, or a
                configured ``"history"`` router.

        """
        if not isinstance(self.single_file, bool):
            from webcompy.exception import WebComPyException

            raise WebComPyException(f"Invalid single_file: expected bool, got {type(self.single_file).__name__}")
        if not self.single_file:
            return
        self._validate_single_file_constraints()

    def _validate_single_file_constraints(self, *, app: Any | None = None) -> None:
        from webcompy.exception import WebComPyException

        if self.standalone:
            raise WebComPyException(
                "Cannot enable single_file=True with standalone=True: "
                "single_file requires CDN Pyodide and cannot bundle local standalone assets."
            )
        if self.wasm_serving == "local":
            raise WebComPyException(
                "Cannot enable single_file=True with wasm_serving='local': "
                "single_file requires CDN Pyodide WASM packages."
            )
        if self.runtime_serving == "local":
            raise WebComPyException(
                "Cannot enable single_file=True with runtime_serving='local': single_file requires CDN Pyodide runtime."
            )
        if self.pwa.enabled:
            raise WebComPyException(
                "Cannot enable single_file=True with pwa.enabled=True: "
                "PWA manifest and service worker files are incompatible with single-file HTML output."
            )
        target_app = self.app if app is None else app
        if (
            target_app is not None
            and getattr(target_app, "router", None) is not None
            and getattr(target_app, "router_mode", None) != "hash"
        ):
            raise WebComPyException(
                "Cannot enable single_file=True with router_mode='history': "
                "single_file requires router=None or router_mode='hash'."
            )

    def resolve_standalone(self):
        """Resolve implicit serving modes from the ``standalone`` flag."""

        if self.standalone:
            import sys

            if self.serve_all_deps is False:
                print("Warning: standalone=True forces serve_all_deps=True", file=sys.stderr, flush=True)
            self.serve_all_deps = True
            self.wasm_serving = (
                "local" if isinstance(self._explicit_wasm_serving, _Sentinel) else self._explicit_wasm_serving
            )
            self.runtime_serving = (
                "local" if isinstance(self._explicit_runtime_serving, _Sentinel) else self._explicit_runtime_serving
            )
        else:
            self.wasm_serving = (
                "cdn" if isinstance(self._explicit_wasm_serving, _Sentinel) else self._explicit_wasm_serving
            )
            self.runtime_serving = (
                "cdn" if isinstance(self._explicit_runtime_serving, _Sentinel) else self._explicit_runtime_serving
            )
