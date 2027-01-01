"""Prebuild manifest serialization, loading, and fast startup validation."""

from __future__ import annotations

import importlib.metadata
import json
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final, Literal, cast

from webcompy.exception import WebComPyException
from webcompy_server._html import PYODIDE_VERSION, _validate_loading_template

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp

_logger = logging.getLogger(__name__)

PREBUILD_SCHEMA_VERSION: Final[int] = 3
"""Current JSON schema version for serialized ``prebuild.json`` manifests."""

PREBUILD_MANIFEST_FILENAME: Final[str] = "prebuild.json"
"""Filename of the serialized prebuild manifest in a prebuilt directory."""

_VALID_WHEEL_MODES: Final[tuple[str, ...]] = ("bundled", "split")
_VALID_SERVING_MODES: Final[tuple[str, ...]] = ("cdn", "local")
_VALID_PRERENDER_MODES: Final[tuple[str, ...]] = ("none", "static", "all")


def _require_str(data: Mapping[str, Any], key: str) -> str:
    if key not in data or not isinstance(data[key], str):
        raise WebComPyException(f"Invalid prebuild manifest: {key!r} must be a string")
    return data[key]


def _optional_str(data: Mapping[str, Any], key: str, default: str | None = None) -> str | None:
    if key not in data:
        return default
    val = data[key]
    if val is not None and not isinstance(val, str):
        raise WebComPyException(f"Invalid prebuild manifest: {key!r} must be a string or null")
    return val


def _require_bool(data: Mapping[str, Any], key: str) -> bool:
    if key not in data or not isinstance(data[key], bool):
        raise WebComPyException(f"Invalid prebuild manifest: {key!r} must be a boolean")
    return data[key]


def _require_str_tuple(data: Mapping[str, Any], key: str) -> tuple[str, ...]:
    if key not in data:
        raise WebComPyException(f"Invalid prebuild manifest: missing required key {key!r}")
    raw = data[key]
    if isinstance(raw, (str, bytes)) or not isinstance(raw, (list, tuple)) or not all(isinstance(x, str) for x in raw):
        raise WebComPyException(f"Invalid prebuild manifest: {key!r} must be a list of strings")
    return tuple(raw)


def _optional_str_tuple(data: Mapping[str, Any], key: str) -> tuple[str, ...] | None:
    if key not in data or data[key] is None:
        return None
    return _require_str_tuple(data, key)


def _require_str_dict(data: Mapping[str, Any], key: str) -> dict[str, str]:
    if key not in data:
        raise WebComPyException(f"Invalid prebuild manifest: missing required key {key!r}")
    raw = data[key]
    if not isinstance(raw, Mapping) or not all(isinstance(k, str) and isinstance(v, str) for k, v in raw.items()):
        raise WebComPyException(f"Invalid prebuild manifest: {key!r} must be a string-to-string mapping")
    return dict(raw)


def _is_safe_worker_filename(filename: str) -> bool:
    return (
        bool(filename)
        and bool(filename.strip())
        and "/" not in filename
        and "\\" not in filename
        and ".." not in filename
        and not filename.startswith(".")
        and filename.endswith(".py")
    )


def _optional_worker_scripts(data: Mapping[str, Any]) -> dict[str, str]:
    if "worker_scripts" not in data or data["worker_scripts"] is None:
        return {}
    raw = data["worker_scripts"]
    if not isinstance(raw, Mapping):
        raise WebComPyException("Invalid prebuild manifest: 'worker_scripts' must be a mapping")
    validated: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            raise WebComPyException("Invalid prebuild manifest: 'worker_scripts' keys must be non-empty strings")
        if not isinstance(value, str) or not _is_safe_worker_filename(value):
            raise WebComPyException(
                f"Invalid prebuild manifest: worker script filename {value!r} for {key!r} must be a safe '.py' filename"
            )
        validated[key] = value
    return validated


def _is_safe_worker_archive_filename(filename: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*\.zip", filename)) and ".." not in filename


def _optional_worker_packages(data: Mapping[str, Any]) -> dict[str, tuple[str, ...]]:
    if "worker_packages" not in data or data["worker_packages"] is None:
        return {}
    raw = data["worker_packages"]
    if not isinstance(raw, Mapping):
        raise WebComPyException("Invalid prebuild manifest: 'worker_packages' must be a mapping")
    validated: dict[str, tuple[str, ...]] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            raise WebComPyException("Invalid prebuild manifest: 'worker_packages' keys must be non-empty strings")
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise WebComPyException(
                f"Invalid prebuild manifest: 'worker_packages[{key!r}]' must be a sequence of package strings"
            )
        entries: list[str] = []
        for item in value:
            if not isinstance(item, str) or not item.strip():
                raise WebComPyException(
                    f"Invalid prebuild manifest: worker package entries for {key!r} must be non-empty strings"
                )
            entries.append(item)
        validated[key] = tuple(entries)
    return validated


def _optional_worker_dep_archives(data: Mapping[str, Any]) -> dict[str, str]:
    if "worker_dep_archives" not in data or data["worker_dep_archives"] is None:
        return {}
    raw = data["worker_dep_archives"]
    if not isinstance(raw, Mapping):
        raise WebComPyException("Invalid prebuild manifest: 'worker_dep_archives' must be a mapping")
    validated: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            raise WebComPyException("Invalid prebuild manifest: 'worker_dep_archives' keys must be non-empty strings")
        if not isinstance(value, str) or not _is_safe_worker_archive_filename(value):
            raise WebComPyException(
                f"Invalid prebuild manifest: worker archive filename {value!r} for {key!r} must be a safe '.zip' filename"
            )
        validated[key] = value
    return validated


def _optional_worker_fw_archives(data: Mapping[str, Any]) -> dict[str, str]:
    if "worker_fw_archives" not in data or data["worker_fw_archives"] is None:
        return {}
    raw = data["worker_fw_archives"]
    if not isinstance(raw, Mapping):
        raise WebComPyException("Invalid prebuild manifest: 'worker_fw_archives' must be a mapping")
    validated: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            raise WebComPyException("Invalid prebuild manifest: 'worker_fw_archives' keys must be non-empty strings")
        if not isinstance(value, str) or not _is_safe_worker_archive_filename(value):
            raise WebComPyException(
                f"Invalid prebuild manifest: worker framework archive filename {value!r} for {key!r} "
                "must be a safe '.zip' filename"
            )
        validated[key] = value
    return validated


def _is_safe_js_runtime_filename(filename: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.js", filename)) and ".." not in filename


def _is_safe_ui_css_filename(filename: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.css", filename)) and ".." not in filename


def _is_safe_static_css_rel(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path or not path.lower().endswith(".css"):
        return False
    parts = path.split("/")
    return parts[0] == "_webcompy-static" and len(parts) >= 2 and all(seg not in ("", ".", "..") for seg in parts)


def _require_ui_css_files(data: Mapping[str, Any]) -> dict[str, str]:
    raw = _require_str_dict(data, "ui_css_files")
    for logical, hashed in raw.items():
        if not _is_safe_ui_css_filename(logical) or not _is_safe_ui_css_filename(hashed):
            raise WebComPyException(
                f"Invalid prebuild manifest: UI CSS filename {hashed!r} for {logical!r} must be a safe '.css' filename"
            )
    return raw


def _require_static_css_files(data: Mapping[str, Any]) -> dict[str, str]:
    raw = _require_str_dict(data, "static_css_files")
    for logical, hashed_rel in raw.items():
        if not logical or logical.startswith("/") or "\\" in logical or ".." in logical.split("/"):
            raise WebComPyException(f"Invalid prebuild manifest: invalid static CSS logical path {logical!r}")
        if not _is_safe_static_css_rel(hashed_rel):
            raise WebComPyException(
                f"Invalid prebuild manifest: static CSS path {hashed_rel!r} for {logical!r} "
                "must be a safe path under '_webcompy-static/'"
            )
    return raw


def _optional_js_runtime_files(data: Mapping[str, Any]) -> dict[str, str]:
    if "js_runtime_files" not in data or data["js_runtime_files"] is None:
        return {}
    raw = data["js_runtime_files"]
    if not isinstance(raw, Mapping):
        raise WebComPyException("Invalid prebuild manifest: 'js_runtime_files' must be a mapping")
    validated: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not _is_safe_js_runtime_filename(key):
            raise WebComPyException(f"Invalid prebuild manifest: JS runtime key {key!r} must be a safe '.js' filename")
        if not isinstance(value, str) or not _is_safe_js_runtime_filename(value):
            raise WebComPyException(
                f"Invalid prebuild manifest: JS runtime filename {value!r} for {key!r} must be a safe '.js' filename"
            )
        validated[key] = value
    return validated


@dataclass(frozen=True)
class PrebuildStaticRouteMeta:
    """Serialized metadata for a materialized virtual static route.

    Args:
        path: Normalized relative URL path (no leading slash).
        media_type: Resolved MIME content type.
        cache_control: Resolved ``Cache-Control`` response header value.

    Attributes:
        path: Normalized relative URL path.
        media_type: Resolved MIME content type.
        cache_control: Resolved ``Cache-Control`` header value.

    """

    path: str
    media_type: str
    cache_control: str

    def to_dict(self) -> dict[str, str]:
        """Serialize route metadata to a JSON-compatible dictionary.

        Returns:
            Dictionary containing ``path``, ``media_type``, and ``cache_control``.

        """
        return {
            "path": self.path,
            "media_type": self.media_type,
            "cache_control": self.cache_control,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PrebuildStaticRouteMeta:
        """Deserialize route metadata from a dictionary.

        Args:
            data: Mapping containing ``path``, ``media_type``, and
                ``cache_control`` string entries.

        Returns:
            Parsed ``PrebuildStaticRouteMeta`` instance.

        Raises:
            WebComPyException: If any required field is missing or invalid.

        """
        if not isinstance(data, Mapping):
            raise WebComPyException("Invalid prebuild manifest: static_routes entries must be objects")
        return cls(
            path=_require_str(data, "path"),
            media_type=_require_str(data, "media_type"),
            cache_control=_require_str(data, "cache_control"),
        )


@dataclass(frozen=True)
class PrebuildManifest:
    """Immutable metadata describing prebuilt WebComPy deployment artifacts.

    Produced by build-time prebuild tooling and consumed by the runtime ASGI
    loader to start without rebuilding wheels, hashing assets, or writing
    to the filesystem.

    Args:
        schema_version: Prebuild manifest schema version.
        webcompy_version: Version of ``webcompy`` used when prebuilding.
        pyodide_version: Target Pyodide runtime version.
        app_package_name: Importable name of the application package.
        app_version: Application version used for wheel/cache keys.
        base_url: Normalized application base URL (e.g. ``"/"`` or ``"/app/"``).
        wheel_mode: Browser package bundling mode (``"bundled"`` or ``"split"``).
        wheel_filename: Filename of the generated application wheel or zip archive.
        fw_wheel_filename: Filename of the framework archive in split mode, else ``""``.
        extra_wheel_filenames: Additional archive filenames in split mode, or ``None``.
        pyodide_package_names: Additional Pyodide/WASM package names.
        wasm_serving: WASM package serving mode (``"cdn"`` or ``"local"``).
        wasm_asset_files: Mapping from package name to local wheel filename.
        runtime_serving: Pyodide runtime serving mode (``"cdn"`` or ``"local"``).
        runtime_asset_files: Relative runtime asset paths stored under ``_webcompy-assets``.
        lockfile_url: Explicit Pyodide lockfile URL when applicable, else ``None``.
        resource_allow_list: Allow-listed package-relative resource paths.
        resource_version: Aggregate resource hash digest for ``<meta>``, or ``None``.
        static_files: Relative non-CSS paths copied from the static files directory.
        static_routes: Materialized virtual static route descriptors.
        ui_css_files: Mapping from logical UI CSS bundle names to hashed
            filenames under ``public/_webcompy-ui/``.
        static_css_files: Mapping from ``static/``-relative CSS paths to
            hashed serving paths under ``public/_webcompy-static/``.
        pwa_enabled: Whether PWA manifest and Service Worker outputs were enabled.
        loading_template_html: Pre-resolved custom loading template markup, or ``None``.
        prerender_mode: Configured prerender depth (``"none"``, ``"static"``, or ``"all"``).
        prerendered_routes: Mapping from normalized route path to HTML path under ``public/``.
        has_404_html: Whether ``public/404.html`` was emitted.
        ssr_enabled: Whether dynamic per-request SSR remains active at runtime.
        worker_scripts: Optional mapping from registered worker name to generated
            script filename under ``public/_webcompy-worker/``.
        worker_packages: Optional mapping from registered worker name to
            worker-scoped Pyodide/CDN package names.
        worker_dep_archives: Optional mapping from registered worker name to
            worker dependency archive filename under
            ``public/_webcompy-app-package/``.
        worker_fw_archives: Optional mapping from registered worker name to
            UI-pruned framework archive filename under
            ``public/_webcompy-app-package/``.
        js_runtime_files: Optional mapping from logical TypeScript runtime bundle
            filename to its content-hashed filename under
            ``public/_webcompy-runtime/``.
        prebuilt_dir: Optional directory on disk containing ``prebuild.json`` and ``public/``.
        embedded_resources: Optional in-memory resource bytes for zero-FS deployments.

    Attributes:
        schema_version: Manifest schema version integer.
        webcompy_version: Framework version string recorded at build time.
        pyodide_version: Pyodide version string required at runtime.
        app_package_name: Importable application package name.
        app_version: Resolved application version string.
        base_url: Normalized application base URL.
        wheel_mode: Browser package bundling mode (``"bundled"`` or ``"split"``).
        wheel_filename: Application wheel or zip archive filename.
        fw_wheel_filename: Framework archive filename in split mode, else empty string.
        extra_wheel_filenames: Extra preloaded archive filenames, or ``None``.
        pyodide_package_names: Extra Pyodide/WASM packages loaded by the runtime.
        wasm_serving: Local or CDN WASM serving mode.
        wasm_asset_files: Immutable mapping of package names to wheel filenames.
        runtime_serving: Local or CDN Pyodide runtime serving mode.
        runtime_asset_files: Relative asset paths under the Pyodide runtime prefix.
        lockfile_url: Lockfile URL override or ``None``.
        resource_allow_list: Tuple of allow-listed relative resource paths.
        resource_version: Deterministic aggregate resource version digest or ``None``.
        static_files: Relative non-CSS static file paths present in ``public/``.
        static_routes: Materialized virtual static route descriptors.
        ui_css_files: Immutable mapping from logical UI CSS bundle names to
            hashed filenames under ``public/_webcompy-ui/``.
        static_css_files: Immutable mapping from ``static/``-relative CSS paths
            to hashed serving paths under ``public/_webcompy-static/``.
        pwa_enabled: Whether PWA outputs were generated.
        loading_template_html: Pre-resolved custom loading template HTML or ``None``.
        prerender_mode: Build-time prerender depth setting.
        prerendered_routes: Immutable mapping from normalized route paths to ``public/`` HTML files.
        has_404_html: Whether ``public/404.html`` exists.
        ssr_enabled: Whether dynamic SSR fallback is enabled at runtime.
        worker_scripts: Immutable mapping from worker name to generated script
            filename under ``public/_webcompy-worker/``.
        worker_packages: Immutable mapping from worker name to worker package names.
        worker_dep_archives: Immutable mapping from worker name to dependency archive
            filename under ``public/_webcompy-app-package/``.
        worker_fw_archives: Immutable mapping from worker name to UI-pruned
            framework archive filename under ``public/_webcompy-app-package/``.
        js_runtime_files: Immutable mapping from logical TypeScript runtime bundle
            filename to its content-hashed serving filename under
            ``public/_webcompy-runtime/``.
        prebuilt_dir: Resolved root prebuild directory when loaded from disk, or ``None``.
        embedded_resources: Immutable mapping of embedded resource bytes, or ``None``.

    """

    schema_version: int
    webcompy_version: str
    pyodide_version: str
    app_package_name: str
    app_version: str
    base_url: str
    wheel_mode: Literal["bundled", "split"]
    wheel_filename: str
    fw_wheel_filename: str
    extra_wheel_filenames: tuple[str, ...] | None
    pyodide_package_names: tuple[str, ...]
    wasm_serving: Literal["cdn", "local"]
    wasm_asset_files: Mapping[str, str]
    runtime_serving: Literal["cdn", "local"]
    runtime_asset_files: tuple[str, ...]
    lockfile_url: str | None
    resource_allow_list: tuple[str, ...]
    resource_version: str | None
    static_files: tuple[str, ...]
    static_routes: tuple[PrebuildStaticRouteMeta, ...]
    ui_css_files: Mapping[str, str]
    static_css_files: Mapping[str, str]
    pwa_enabled: bool
    loading_template_html: str | None
    prerender_mode: Literal["none", "static", "all"]
    prerendered_routes: Mapping[str, str]
    has_404_html: bool
    ssr_enabled: bool
    worker_scripts: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    worker_packages: Mapping[str, tuple[str, ...]] = field(default_factory=lambda: MappingProxyType({}))
    worker_dep_archives: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    worker_fw_archives: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    js_runtime_files: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    prebuilt_dir: Path | None = field(default=None, compare=False, repr=False)
    embedded_resources: Mapping[str, bytes] | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "extra_wheel_filenames",
            tuple(self.extra_wheel_filenames) if self.extra_wheel_filenames is not None else None,
        )
        object.__setattr__(self, "pyodide_package_names", tuple(self.pyodide_package_names))
        object.__setattr__(self, "wasm_asset_files", MappingProxyType(dict(self.wasm_asset_files)))
        object.__setattr__(self, "runtime_asset_files", tuple(self.runtime_asset_files))
        object.__setattr__(self, "resource_allow_list", tuple(self.resource_allow_list))
        object.__setattr__(self, "static_files", tuple(self.static_files))
        object.__setattr__(self, "static_routes", tuple(self.static_routes))
        object.__setattr__(self, "ui_css_files", MappingProxyType(dict(self.ui_css_files)))
        object.__setattr__(self, "static_css_files", MappingProxyType(dict(self.static_css_files)))
        object.__setattr__(self, "prerendered_routes", MappingProxyType(dict(self.prerendered_routes)))
        object.__setattr__(self, "worker_scripts", MappingProxyType(dict(self.worker_scripts)))
        object.__setattr__(
            self,
            "worker_packages",
            MappingProxyType({k: tuple(v) for k, v in self.worker_packages.items()}),
        )
        object.__setattr__(self, "worker_dep_archives", MappingProxyType(dict(self.worker_dep_archives)))
        object.__setattr__(self, "worker_fw_archives", MappingProxyType(dict(self.worker_fw_archives)))
        object.__setattr__(self, "js_runtime_files", MappingProxyType(dict(self.js_runtime_files)))
        if self.embedded_resources is not None:
            object.__setattr__(self, "embedded_resources", MappingProxyType(dict(self.embedded_resources)))

    def to_dict(self) -> dict[str, Any]:
        """Serialize the manifest to a JSON-compatible dictionary.

        Excludes runtime-only ``prebuilt_dir`` and ``embedded_resources`` fields
        and omits ``worker_scripts``, ``worker_packages``,
        ``worker_dep_archives``, ``worker_fw_archives``, and
        ``js_runtime_files`` when empty.

        Returns:
            JSON-serializable representation conforming to ``schema_version == 3``.

        """
        result: dict[str, Any] = {
            "schema_version": self.schema_version,
            "webcompy_version": self.webcompy_version,
            "pyodide_version": self.pyodide_version,
            "app_package_name": self.app_package_name,
            "app_version": self.app_version,
            "base_url": self.base_url,
            "wheel_mode": self.wheel_mode,
            "wheel_filename": self.wheel_filename,
            "fw_wheel_filename": self.fw_wheel_filename,
            "extra_wheel_filenames": (
                list(self.extra_wheel_filenames) if self.extra_wheel_filenames is not None else None
            ),
            "pyodide_package_names": list(self.pyodide_package_names),
            "wasm_serving": self.wasm_serving,
            "wasm_asset_files": dict(self.wasm_asset_files),
            "runtime_serving": self.runtime_serving,
            "runtime_asset_files": list(self.runtime_asset_files),
            "lockfile_url": self.lockfile_url,
            "resource_allow_list": list(self.resource_allow_list),
            "resource_version": self.resource_version,
            "static_files": list(self.static_files),
            "static_routes": [route.to_dict() for route in self.static_routes],
            "ui_css_files": dict(self.ui_css_files),
            "static_css_files": dict(self.static_css_files),
            "pwa_enabled": self.pwa_enabled,
            "loading_template_html": self.loading_template_html,
            "prerender_mode": self.prerender_mode,
            "prerendered_routes": dict(self.prerendered_routes),
            "has_404_html": self.has_404_html,
            "ssr_enabled": self.ssr_enabled,
        }
        if self.worker_scripts:
            result["worker_scripts"] = dict(self.worker_scripts)
        if self.worker_packages:
            result["worker_packages"] = {k: list(v) for k, v in self.worker_packages.items()}
        if self.worker_dep_archives:
            result["worker_dep_archives"] = dict(self.worker_dep_archives)
        if self.worker_fw_archives:
            result["worker_fw_archives"] = dict(self.worker_fw_archives)
        if self.js_runtime_files:
            result["js_runtime_files"] = dict(self.js_runtime_files)
        return result

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any],
        *,
        prebuilt_dir: Path | None = None,
        embedded_resources: Mapping[str, bytes] | None = None,
    ) -> PrebuildManifest:
        """Deserialize and validate schema fields into a ``PrebuildManifest``.

        Args:
            data: Deserialized JSON manifest dictionary.
            prebuilt_dir: Optional directory path owning this manifest on disk.
            embedded_resources: Optional pre-loaded resource byte map for zero-FS
                deployments.

        Returns:
            Immutable ``PrebuildManifest`` instance.

        Raises:
            WebComPyException: If ``schema_version`` is unsupported, any
                manifest field has an invalid type or value, or retired hybrid
                runtime metadata (non-``"pyodide"`` ``runtime_mode`` or
                non-empty ``mpy_wheel_filename`` / ``app_worker_script``) is
                present.

        """
        if not isinstance(data, Mapping):
            raise WebComPyException("Invalid prebuild manifest: expected a JSON object")
        schema_version = data.get("schema_version")
        if isinstance(schema_version, bool) or not isinstance(schema_version, int):
            raise WebComPyException("Invalid prebuild manifest: 'schema_version' must be an integer")
        if schema_version != PREBUILD_SCHEMA_VERSION:
            raise WebComPyException(
                f"Unsupported prebuild manifest schema_version={schema_version}; "
                f"expected {PREBUILD_SCHEMA_VERSION}. Rebuild prebuild artifacts."
            )

        wheel_mode = _require_str(data, "wheel_mode")
        if wheel_mode not in _VALID_WHEEL_MODES:
            raise WebComPyException(f"Invalid prebuild manifest: unsupported wheel_mode={wheel_mode!r}")

        wasm_serving = _require_str(data, "wasm_serving")
        if wasm_serving not in _VALID_SERVING_MODES:
            raise WebComPyException(f"Invalid prebuild manifest: unsupported wasm_serving={wasm_serving!r}")

        runtime_serving = _require_str(data, "runtime_serving")
        if runtime_serving not in _VALID_SERVING_MODES:
            raise WebComPyException(f"Invalid prebuild manifest: unsupported runtime_serving={runtime_serving!r}")

        prerender_mode = _require_str(data, "prerender_mode")
        if prerender_mode not in _VALID_PRERENDER_MODES:
            raise WebComPyException(f"Invalid prebuild manifest: unsupported prerender_mode={prerender_mode!r}")

        raw_runtime_mode = data.get("runtime_mode")
        if raw_runtime_mode is not None and raw_runtime_mode != "pyodide":
            raise WebComPyException(
                f"Invalid prebuild manifest: unsupported runtime_mode={raw_runtime_mode!r}. "
                "Rebuild prebuild artifacts for the main-thread Pyodide runtime."
            )
        for retired_key in ("mpy_wheel_filename", "app_worker_script"):
            raw_retired = data.get(retired_key)
            if raw_retired not in (None, ""):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsupported legacy hybrid field {retired_key!r}. "
                    "Rebuild prebuild artifacts for the main-thread Pyodide runtime."
                )

        raw_static_routes = data.get("static_routes", [])
        if isinstance(raw_static_routes, (str, bytes)) or not isinstance(raw_static_routes, (list, tuple)):
            raise WebComPyException("Invalid prebuild manifest: 'static_routes' must be a list")
        static_routes = tuple(PrebuildStaticRouteMeta.from_dict(item) for item in raw_static_routes)

        return cls(
            schema_version=schema_version,
            webcompy_version=_require_str(data, "webcompy_version"),
            pyodide_version=_require_str(data, "pyodide_version"),
            app_package_name=_require_str(data, "app_package_name"),
            app_version=_require_str(data, "app_version"),
            base_url=_require_str(data, "base_url"),
            wheel_mode=cast('Literal["bundled", "split"]', wheel_mode),
            wheel_filename=_require_str(data, "wheel_filename"),
            fw_wheel_filename=_require_str(data, "fw_wheel_filename"),
            extra_wheel_filenames=_optional_str_tuple(data, "extra_wheel_filenames"),
            pyodide_package_names=_require_str_tuple(data, "pyodide_package_names"),
            wasm_serving=cast('Literal["cdn", "local"]', wasm_serving),
            wasm_asset_files=_require_str_dict(data, "wasm_asset_files"),
            runtime_serving=cast('Literal["cdn", "local"]', runtime_serving),
            runtime_asset_files=_require_str_tuple(data, "runtime_asset_files"),
            lockfile_url=_optional_str(data, "lockfile_url"),
            resource_allow_list=_require_str_tuple(data, "resource_allow_list"),
            resource_version=_optional_str(data, "resource_version"),
            static_files=_require_str_tuple(data, "static_files"),
            static_routes=static_routes,
            ui_css_files=_require_ui_css_files(data),
            static_css_files=_require_static_css_files(data),
            pwa_enabled=_require_bool(data, "pwa_enabled"),
            loading_template_html=_optional_str(data, "loading_template_html"),
            prerender_mode=cast('Literal["none", "static", "all"]', prerender_mode),
            prerendered_routes=_require_str_dict(data, "prerendered_routes"),
            has_404_html=_require_bool(data, "has_404_html"),
            ssr_enabled=_require_bool(data, "ssr_enabled"),
            worker_scripts=_optional_worker_scripts(data),
            worker_packages=_optional_worker_packages(data),
            worker_dep_archives=_optional_worker_dep_archives(data),
            worker_fw_archives=_optional_worker_fw_archives(data),
            js_runtime_files=_optional_js_runtime_files(data),
            prebuilt_dir=prebuilt_dir,
            embedded_resources=embedded_resources,
        )


def load_prebuild_manifest(prebuilt_dir: str | Path) -> PrebuildManifest:
    """Load a ``PrebuildManifest`` from a prebuilt artifact directory.

    Reads only ``<prebuilt_dir>/prebuild.json`` without computing file hashes,
    fetching remote resources, or modifying the filesystem.

    Args:
        prebuilt_dir: Directory produced by ``webcompy prebuild``.

    Returns:
        Loaded immutable ``PrebuildManifest`` bound to ``prebuilt_dir``.

    Raises:
        WebComPyException: If the directory or ``prebuild.json`` is missing,
            unreadable, malformed JSON, or uses an unsupported schema version.

    """
    base_dir = Path(prebuilt_dir).resolve()
    manifest_path = base_dir / PREBUILD_MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise WebComPyException(
            f"Prebuild manifest not found: {manifest_path}. Run 'python -m webcompy prebuild' first."
        )
    try:
        raw_text = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise WebComPyException(f"Failed to read prebuild manifest at {manifest_path}: {exc}") from exc
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise WebComPyException(f"Invalid JSON in prebuild manifest {manifest_path}: {exc}") from exc
    return PrebuildManifest.from_dict(parsed, prebuilt_dir=base_dir)


def validate_prebuild_manifest(
    manifest: PrebuildManifest,
    app: WebComPyApp,
    *,
    serve_assets: bool = True,
) -> None:
    """Validate runtime compatibility of a loaded ``PrebuildManifest`` in O(1).

    Performs zero SHA-256 hashing, zero filesystem writes, and zero network I/O.

    Args:
        manifest: Loaded prebuild manifest to validate.
        app: Target ``WebComPyApp`` instance being served.
        serve_assets: Whether asset files under ``<prebuilt_dir>/public`` will
            be served by the runtime ASGI app.

    Raises:
        WebComPyException: On unsupported schema version, ``pyodide_version``
            mismatch, ``base_url`` mismatch, invalid pre-resolved loading
            template, or missing required files
            under ``public/`` when ``serve_assets`` is ``True``.

    """
    if manifest.schema_version != PREBUILD_SCHEMA_VERSION:
        raise WebComPyException(
            f"Unsupported prebuild manifest schema_version={manifest.schema_version}; "
            f"expected {PREBUILD_SCHEMA_VERSION}. Rebuild prebuild artifacts."
        )
    if manifest.pyodide_version != PYODIDE_VERSION:
        raise WebComPyException(
            f"Prebuild manifest pyodide_version={manifest.pyodide_version!r} does not match "
            f"current runtime PYODIDE_VERSION={PYODIDE_VERSION!r}. "
            "Rebuild prebuild artifacts with the current webcompy version."
        )
    if manifest.base_url != app.config.base_url:
        raise WebComPyException(
            f"Prebuild manifest base_url={manifest.base_url!r} does not match "
            f"app.config.base_url={app.config.base_url!r}. "
            "Rebuild prebuild artifacts for the target base_url."
        )
    try:
        installed_version = importlib.metadata.version("webcompy")
    except importlib.metadata.PackageNotFoundError:
        installed_version = None
    if installed_version is not None and installed_version != manifest.webcompy_version:
        _logger.warning(
            "Prebuild manifest was built with webcompy %s, running with webcompy %s",
            manifest.webcompy_version,
            installed_version,
        )

    if serve_assets:
        if manifest.prebuilt_dir is None:
            raise WebComPyException(
                "Cannot serve prebuild assets without a prebuilt_dir on PrebuildManifest; "
                "pass a prebuild directory path or set serve_assets=False."
            )
        public_dir = manifest.prebuilt_dir / "public"
        if not public_dir.is_dir():
            raise WebComPyException(f"Prebuild public directory not found: {public_dir}")
        wheel_path = public_dir / "_webcompy-app-package" / manifest.wheel_filename
        if not wheel_path.is_file():
            raise WebComPyException(f"Prebuilt application wheel not found: {wheel_path}")
        for extra_wheel in manifest.extra_wheel_filenames or ():
            extra_path = public_dir / "_webcompy-app-package" / extra_wheel
            if not extra_path.is_file():
                raise WebComPyException(f"Prebuilt extra wheel not found: {extra_path}")
        for worker_name, worker_file in manifest.worker_scripts.items():
            if not _is_safe_worker_filename(worker_file):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe worker script filename {worker_file!r} for {worker_name!r}"
                )
            worker_path = public_dir / "_webcompy-worker" / worker_file
            if not worker_path.is_file():
                raise WebComPyException(f"Prebuilt worker script not found: {worker_path}")
        for worker_name, archive_file in manifest.worker_dep_archives.items():
            if not _is_safe_worker_archive_filename(archive_file):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe worker archive filename {archive_file!r} for {worker_name!r}"
                )
            archive_path = public_dir / "_webcompy-app-package" / archive_file
            if not archive_path.is_file():
                raise WebComPyException(f"Prebuilt worker dependency archive not found: {archive_path}")
        for worker_name, archive_file in manifest.worker_fw_archives.items():
            if not _is_safe_worker_archive_filename(archive_file):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe worker framework archive filename {archive_file!r} "
                    f"for {worker_name!r}"
                )
            archive_path = public_dir / "_webcompy-app-package" / archive_file
            if not archive_path.is_file():
                raise WebComPyException(f"Prebuilt worker framework archive not found: {archive_path}")
        for logical_name, hashed_name in manifest.js_runtime_files.items():
            if not _is_safe_js_runtime_filename(logical_name) or not _is_safe_js_runtime_filename(hashed_name):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe JS runtime filename {hashed_name!r} for {logical_name!r}"
                )
            runtime_path = public_dir / "_webcompy-runtime" / hashed_name
            if not runtime_path.is_file():
                raise WebComPyException(f"Prebuilt JS runtime bundle not found: {runtime_path}")
        for logical_name, hashed_name in manifest.ui_css_files.items():
            if not _is_safe_ui_css_filename(logical_name) or not _is_safe_ui_css_filename(hashed_name):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe UI CSS filename {hashed_name!r} for {logical_name!r}"
                )
            ui_css_path = public_dir / "_webcompy-ui" / hashed_name
            if not ui_css_path.is_file():
                raise WebComPyException(f"Prebuilt UI CSS bundle not found: {ui_css_path}")
        for logical_name, hashed_rel in manifest.static_css_files.items():
            if not _is_safe_static_css_rel(hashed_rel):
                raise WebComPyException(
                    f"Invalid prebuild manifest: unsafe static CSS path {hashed_rel!r} for {logical_name!r}"
                )
            static_css_path = public_dir / hashed_rel
            if not static_css_path.is_file():
                raise WebComPyException(f"Prebuilt static CSS file not found: {static_css_path}")

    if manifest.loading_template_html is not None:
        _validate_loading_template(manifest.loading_template_html)
