---
title: Server, CLI, RPC & Ports API
description: API reference for webcompy_server, webcompy_cli, webcompy.rpc, webcompy.hydration, and webcompy.ports.
---

# Server, CLI, RPC & Ports API

<!-- author:start:intro -->
API reference for server integration (`webcompy_server`), CLI build and server configuration (`webcompy_cli`, including `WebComPyBuildConfig.runtime_mode` for [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime)), typed RPC client/server APIs (`webcompy.rpc`, `webcompy_server.rpc`), SSR hydration/transfer metadata (`webcompy.hydration`), and environment port interfaces (`webcompy.ports`, `webcompy_server.ports`).
<!-- author:end:intro -->

<!-- generated:start -->

## Server & CLI Configuration

### compose_server_lifespan

```python
def compose_server_lifespan(
    plugins: Sequence[ServerPlugin],
    *,
    scope: DIScope | None = None,
) -> _ServerLifespanCallable
```

Key: `webcompy_server._plugin:compose_server_lifespan` · Exports: `from webcompy_server import compose_server_lifespan`

Create a Starlette-compatible ASGI lifespan managing `plugins`.

The returned callable can be passed directly as `Starlette(..., lifespan=...)` and exposes `.server_scope` and `.runner` attributes for wiring RPC endpoints.

**Args:**

- `plugins`: Ordered sequence of `ServerPlugin` instances.
- `scope`: Optional pre-created `DIScope` to use as `server_scope`.

**Returns:** An async-context-manager lifespan factory for ASGI applications.

### configure_server_context

```python
def configure_server_context(
    app: WebComPyApp,
    *,
    resource_port: ResourcePort | None = None,
    root_app: ASGIApp | None = None,
) -> None
```

Key: `webcompy_server:configure_server_context` · Exports: `from webcompy_server import configure_server_context`

Switch a `WebComPyApp` to server-side rendering.

Sets `ServerRenderContext` as the application's render context class and installs a fresh `ServerFetchPort`, preserving any external HTTP client configured on a previously installed server fetch port.

**Args:**

- `app`: Application to switch to server-side rendering.
- `resource_port`: Optional `ResourcePort` serving app-package resources; when `None`, any existing resource port is left unchanged.
- `root_app`: Optional host ASGI application used for self-site fetches. When given, page routes under the configured base URL are blocked during SSR to prevent recursive self-fetches, and the fetch port is marked as embedded.

### create_asgi_app

```python
def create_asgi_app(
    app: WebComPyApp,
    build_config: WebComPyBuildConfig,
    *,
    mode: Literal['prod', 'dev'] = 'prod',
    prebuilt_dir: str | Path | None = None,
    serve_assets: bool = True,
) -> _ServingApp
```

Key: `webcompy_cli._server:create_asgi_app` · Exports: `from webcompy_cli import create_asgi_app`

Create the ASGI application for serving the WebComPy app.

When `prebuilt_dir` is omitted, resolves build artifacts, wires static, asset, and resource routes, and mounts the HTML and optional RPC and dev-reload routes. When `prebuilt_dir` is given, loads `PrebuildManifest` without running `resolve_build_artifacts()`.

See https://webcompy.net/llms.txt for LLM-readable server CLI docs.

**Args:**

- `app`: Application instance to serve.
- `build_config`: Build configuration controlling artifact resolution.
- `mode`: Serving mode, `"prod"` or `"dev"`.
- `prebuilt_dir`: Optional directory containing prebuilt artifacts. When provided, `mode="dev"` is rejected, build-time artifact resolution is skipped, and `build_config.static_routes` is not re-evaluated because materialized static routes are served from the prebuilt `public/` directory (use `webcompy_server.create_prebuilt_asgi_app(..., static_routes=...)` when runtime static-route overrides are needed).
- `serve_assets`: Whether asset and prebuilt static routes should be served by the ASGI application.

**Returns:** A `_ServingApp` wrapping the ASGI app and its serving metadata.

**Raises:**

- `WebComPyException`: If `prebuilt_dir` is combined with `mode="dev"`, or if manifest/mount/route validation fails.

### create_prebuilt_asgi_app

```python
def create_prebuilt_asgi_app(
    app: WebComPyApp,
    prebuilt: str | Path | PrebuildManifest | None = None,
    *,
    mounts: Mapping[str, ASGIApp] | Callable[[], Mapping[str, ASGIApp] | None] | None = None,
    static_routes: Sequence[StaticRoute] | Callable[[], Sequence[StaticRoute] | None] | None = None,
    root_app: ASGIApp | None = None,
    serve_assets: bool = True,
    resource_port: ResourcePort | None = None,
    resources_dir: str | Path | None = None,
    server_plugins: Sequence[ServerPlugin] = (),
) -> ASGIApp
```

Key: `webcompy_server._asgi:create_prebuilt_asgi_app` · Exports: `from webcompy_server import create_prebuilt_asgi_app`

Create a production ASGI application from prebuilt artifacts.

Loads and validates build metadata in O(1) without rewriting lockfiles, rebuilding wheels, hashing assets, or pulling CLI/dev dependencies. Fails fast with `WebComPyException` if `prebuilt` is omitted without `WEBCOMPY_PREBUILT_DIR` set, if manifest validation fails, or if mount, static-route, or asset checks detect an invalid configuration.

**Args:**

- `app`: Target `WebComPyApp` instance to serve.
- `prebuilt`: Path to the prebuild directory, an in-memory `PrebuildManifest` instance, or `None` to read from `WEBCOMPY_PREBUILT_DIR`.
- `mounts`: Optional mapping (or zero-argument callable returning a mapping) of path prefixes to sub-mounted ASGI applications.
- `static_routes`: Optional sequence (or callable returning a sequence) of dynamic `StaticRoute` overrides registered at runtime.
- `root_app`: Optional host ASGI application for single-call embedded self-site fetch wiring.
- `serve_assets`: Whether this ASGI app serves files from `<prebuilt_dir>/public`. Set `False` when static assets and pre-rendered HTML are offloaded to a CDN or edge asset layer.
- `resource_port`: Optional custom `ResourcePort` used during SSR.
- `resources_dir`: Optional directory overriding where disk-backed resources are read from during SSR.
- `server_plugins`: Optional sequence of server-only `ServerPlugin` instances wired into the ASGI lifespan and RPC endpoints.

**Returns:** Configured Starlette `ASGIApp` ready for Uvicorn, Mangum, Cloudflare Workers ASGI, or mounting into a host application.

### discover_config

```python
def discover_config(module_path: str | None = None) -> WebComPyBuildConfig
```

Key: `webcompy_cli._utils:discover_config` · Exports: `from webcompy_cli import discover_config`

Discover and return the build configuration.

**Args:**

- `module_path`: Dotted import path of the config module. When `None`, `webcompy_config` is imported.

**Returns:** The `WebComPyBuildConfig` instance found in the module.

**Raises:**

- `WebComPyCliException`: If the module cannot be imported, or the `config` attribute is missing or has the wrong type.

### generate_html

```python
async def generate_html(
    ctx: RenderContext,
    app_package_name: str,
    dev_mode: bool,
    prerender: bool,
    wheel_filename: str,
    pyodide_package_names: list[str] | None = None,
    wasm_local_urls: dict[str, str] | None = None,
    lockfile_url: str | None = None,
    runtime_serving: str = 'cdn',
    extra_wheel_filenames: list[str] | None = None,
    app_package_path: Path | None = None,
    pwa_enabled: bool = False,
    asset_hashes: dict[str, str] | None = None,
    resource_version: str | None = None,
    preloaded_loading_template: str | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    worker_scripts: Mapping[str, str] | None = None,
    worker_packages: Mapping[str, Sequence[str]] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_lockfile_url: str | None = None,
    *,
    runtime_mode: Literal['pyodide', 'micropython-worker'] | str = 'pyodide',
    mpy_wheel_filename: str | None = None,
    app_worker_script: str | None = None,
    app_var: str = 'app',
)
```

Key: `webcompy_server._html:generate_html` · Exports: `from webcompy_server import generate_html`

Generate the full HTML document for the application.

**Args:**

- `ctx`: Render context providing app config and DI scope.
- `app_package_name`: Importable name of the app package.
- `dev_mode`: Whether to inject dev-server reload support.
- `prerender`: Whether to prerender the app root and inject hydration data.
- `wheel_filename`: Filename of the app package wheel or zip archive.
- `pyodide_package_names`: Extra Pyodide packages to include.
- `wasm_local_urls`: Mapping of package names to local WASM URLs.
- `lockfile_url`: URL of the Pyodide lock file when serving remotely.
- `runtime_serving`: How the PyScript runtime is served.
- `extra_wheel_filenames`: Additional archive filenames to preload.
- `app_package_path`: Filesystem path of the app package for template resolution.
- `pwa_enabled`: Whether to inject PWA manifest and worker registration.
- `asset_hashes`: Optional mapping of relative asset paths (without leading slash) to short content hashes appended as `?v=<hash>` to matching same-origin `<link href>` and `<script src>` URLs.
- `resource_version`: Optional aggregate digest for allow-listed package resources, emitted as `<meta name="webcompy-resource-version">` in non-dev builds.
- `preloaded_loading_template`: Pre-resolved and pre-validated custom loading template markup used without disk reads when provided.
- `runtime_asset_files`: Optional relative runtime asset filenames used to emit version-aware `<link rel="modulepreload">` and `<link rel="preload">` hints in `<head>`.
- `worker_scripts`: Optional mapping of registered worker names to generated bootstrap script filenames under `_webcompy-worker/`, emitted as `<meta name="webcompy-workers">` when non-empty.
- `worker_packages`: Optional mapping of worker names to package names emitted in `<meta name="webcompy-worker-configs">`.
- `worker_dep_archives`: Optional mapping of worker names to dependency `.zip` archive filenames under `_webcompy-app-package/`.
- `worker_lockfile_url`: Optional Pyodide lockfile URL forwarded to workers with external packages when `runtime_serving != "local"`.
- `runtime_mode`: Client runtime topology (`"pyodide"` or `"micropython-worker"`).
- `mpy_wheel_filename`: Filename of the MicroPython renderer archive in `_webcompy-app-package/` when `runtime_mode == "micropython-worker"`.
- `app_worker_script`: Filename of the generated App Worker bootstrap script under `_webcompy-worker/` when `runtime_mode == "micropython-worker"`.
- `app_var`: Attribute name holding the application instance in `{app_package_name}.app`.

**Returns:** Rendered HTML string for the document.

### generate_static_site

```python
async def generate_static_site(app: WebComPyApp | None = None)
```

Key: `webcompy_cli._generate:generate_static_site` · Exports: `from webcompy_cli import generate_static_site`

Generate static HTML files for the application.

Builds the wheel and assets, copies static and resource files, and fetches each route via the ASGI app to write `index.html` files into the distribution directory.

See https://webcompy.net/llms.txt for LLM-readable SSG CLI docs.

**Args:**

- `app`: Application instance to generate. When `None`, the configuration is discovered via `discover_config` and CLI flags override the build options.

**Raises:**

- `WebComPyException`: If fetching a registered virtual static route fails with a non-200 HTTP status.

### load_prebuild_manifest

```python
def load_prebuild_manifest(prebuilt_dir: str | Path) -> PrebuildManifest
```

Key: `webcompy_server._prebuild:load_prebuild_manifest` · Exports: `from webcompy_server import load_prebuild_manifest`

Load a `PrebuildManifest` from a prebuilt artifact directory.

Reads only `<prebuilt_dir>/prebuild.json` without computing file hashes, fetching remote resources, or modifying the filesystem.

**Args:**

- `prebuilt_dir`: Directory produced by `webcompy prebuild`.

**Returns:** Loaded immutable `PrebuildManifest` bound to `prebuilt_dir`.

**Raises:**

- `WebComPyException`: If the directory or `prebuild.json` is missing, unreadable, malformed JSON, or uses an unsupported schema version.

### LockfileSyncConfig

```python
class LockfileSyncConfig:
    requirements_path: str | None = None
    sync_group: str | None = None
```

Key: `webcompy_cli.config._server_config:LockfileSyncConfig` · Exports: `from webcompy_cli.config import LockfileSyncConfig`

Configuration for syncing the lock file with project manifests.

**Args:**

- `requirements_path`: Path to the `requirements.txt` file used for `sync` and `export`, or `None` to auto-discover.
- `sync_group`: Optional dependency group name in `pyproject.toml` to compare against the lock file.

**Attributes:**

- `requirements_path`: Path to the `requirements.txt` file used for `sync` and `export`, or `None` to auto-discover.
- `sync_group`: Optional dependency group name in `pyproject.toml` to compare against the lock file.

### ManifestConfig

```python
class ManifestConfig:
    name: str
    short_name: str | None = None
    icons: list[ManifestIcon] = field(default_factory=list)
    display: str = 'standalone'
    theme_color: str | None = None
    background_color: str | None = None
    start_url: str | None = None
    scope: str | None = None
```

Key: `webcompy_cli.config._pwa_config:ManifestConfig` · Exports: `from webcompy_cli.config import ManifestConfig`

Web App Manifest metadata serialized to `manifest.webmanifest`.

**Args:**

- `name`: Human-readable application name.
- `short_name`: Optional shortened name for launchers.
- `icons`: Icon entries referenced by the manifest.
- `display`: Display mode; one of `fullscreen`, `standalone`, `minimal-ui` or `browser`.
- `theme_color`: Optional default theme color.
- `background_color`: Optional splash background color.
- `start_url`: Optional start URL; defaults to the app base URL.
- `scope`: Optional navigation scope; defaults to the app base URL.

**Attributes:**

- `name`: Human-readable application name.
- `short_name`: Optional shortened name for launchers.
- `icons`: Icon entries referenced by the manifest.
- `display`: Display mode.
- `theme_color`: Optional default theme color.
- `background_color`: Optional splash background color.
- `start_url`: Optional start URL; defaults to the app base URL.
- `scope`: Optional navigation scope; defaults to the app base URL.

### ManifestIcon

```python
class ManifestIcon:
    src: str
    sizes: str
    type: str | None = None
    purpose: str | None = None
```

Key: `webcompy_cli.config._pwa_config:ManifestIcon` · Exports: `from webcompy_cli.config import ManifestIcon`

An icon entry in the Web App Manifest.

**Args:**

- `src`: URL of the icon, resolved relative to the application base URL. Typically a path inside the static files directory.
- `sizes`: Space-separated icon sizes (e.g. `"192x192 512x512"`).
- `type`: Optional MIME type of the icon resource.
- `purpose`: Optional icon purpose (e.g. `"maskable"`).

**Attributes:**

- `src`: URL of the icon, resolved relative to the application base URL.
- `sizes`: Space-separated icon sizes.
- `type`: Optional MIME type of the icon resource.
- `purpose`: Optional icon purpose.

### NextServerRpcCall

```python
NextServerRpcCall: TypeAlias = Callable[[ServerRpcCall], Awaitable[Any]]
```

Key: `webcompy_server._plugin:NextServerRpcCall` · Exports: `from webcompy_server import NextServerRpcCall`

Continuation callable invoking the next server RPC middleware or handler.

### prebuild_app

```python
def prebuild_app(
    app: WebComPyApp,
    build_config: WebComPyBuildConfig,
    *,
    output_dir: str | Path | None = None,
    emit_python_path: str | Path | None = None,
    embed_resources: bool = True,
) -> Path
```

Key: `webcompy_cli._prebuild:prebuild_app` · Exports: `from webcompy_cli import prebuild_app`

Resolve build artifacts once and materialize an atomic prebuild directory.

Writes a self-contained directory containing `.gitignore`, `public/` (wheels, local WASM/runtime assets, allow-listed resources, hash-rewritten framework CSS, generated worker bootstrap scripts, static files, materialized virtual static routes, pre-rendered HTML pages, and optional PWA assets), and `prebuild.json` written last inside a staging directory before swapping atomically into place. Rejects dangerous `output_dir` targets or `emit_python_path` values inside `build_config.app_package_path` with `WebComPyCliException`, and propagates `WebComPyException` on asset, template, static-route, or prerender errors without corrupting any existing prebuild directory.

**Args:**

- `app`: Target `WebComPyApp` instance to prebuild.
- `build_config`: Build configuration describing packaging, resources, `prebuild_dir`, and `prerender` depth.
- `output_dir`: Optional output directory override. Relative paths resolve against `build_config.app_package_path`.
- `emit_python_path`: Optional output path for a standalone Python manifest module. Must resolve outside `build_config.app_package_path`.
- `embed_resources`: Whether allow-listed resources are embedded in-memory when emitting a standalone Python manifest module.

**Returns:** Resolved path to the materialized prebuild directory.

### PREBUILD_MANIFEST_FILENAME

```python
PREBUILD_MANIFEST_FILENAME: Final[str] = 'prebuild.json'
```

Key: `webcompy_server._prebuild:PREBUILD_MANIFEST_FILENAME` · Exports: `from webcompy_server import PREBUILD_MANIFEST_FILENAME`

Filename of the serialized prebuild manifest in a prebuilt directory.

### PREBUILD_SCHEMA_VERSION

```python
PREBUILD_SCHEMA_VERSION: Final[int] = 1
```

Key: `webcompy_server._prebuild:PREBUILD_SCHEMA_VERSION` · Exports: `from webcompy_server import PREBUILD_SCHEMA_VERSION`

Current JSON schema version for serialized `prebuild.json` manifests.

### PrebuildManifest

```python
class PrebuildManifest:
    schema_version: int
    webcompy_version: str
    pyscript_version: str
    app_package_name: str
    app_version: str
    base_url: str
    wheel_mode: Literal['bundled', 'split']
    wheel_filename: str
    fw_wheel_filename: str
    extra_wheel_filenames: tuple[str, ...] | None
    pyodide_package_names: tuple[str, ...]
    wasm_serving: Literal['cdn', 'local']
    wasm_asset_files: Mapping[str, str]
    runtime_serving: Literal['cdn', 'local']
    runtime_asset_files: tuple[str, ...]
    lockfile_url: str | None
    resource_allow_list: tuple[str, ...]
    resource_version: str | None
    static_files: tuple[str, ...]
    static_routes: tuple[PrebuildStaticRouteMeta, ...]
    asset_hashes: Mapping[str, str]
    pwa_enabled: bool
    loading_template_html: str | None
    prerender_mode: Literal['none', 'static', 'all']
    prerendered_routes: Mapping[str, str]
    has_404_html: bool
    ssr_enabled: bool
    worker_scripts: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    worker_packages: Mapping[str, tuple[str, ...]] = field(default_factory=lambda: MappingProxyType({}))
    worker_dep_archives: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    runtime_mode: Literal['pyodide', 'micropython-worker'] = 'pyodide'
    mpy_wheel_filename: str = ''
    app_worker_script: str = ''
    prebuilt_dir: Path | None = field(default=None, compare=False, repr=False)
    embedded_resources: Mapping[str, bytes] | None = field(default=None, compare=False, repr=False)
```

Key: `webcompy_server._prebuild:PrebuildManifest` · Exports: `from webcompy_server import PrebuildManifest`

Immutable metadata describing prebuilt WebComPy deployment artifacts.

Produced by build-time prebuild tooling and consumed by the runtime ASGI loader to start without rebuilding wheels, hashing assets, or writing to the filesystem.

**Args:**

- `schema_version`: Prebuild manifest schema version.
- `webcompy_version`: Version of `webcompy` used when prebuilding.
- `pyscript_version`: Target PyScript runtime version.
- `app_package_name`: Importable name of the application package.
- `app_version`: Application version used for wheel/cache keys.
- `base_url`: Normalized application base URL (e.g. `"/"` or `"/app/"`).
- `wheel_mode`: Browser package bundling mode (`"bundled"` or `"split"`).
- `wheel_filename`: Filename of the generated application wheel or zip archive.
- `fw_wheel_filename`: Filename of the framework archive in split mode, else `""`.
- `extra_wheel_filenames`: Additional archive filenames in split mode, or `None`.
- `pyodide_package_names`: Additional Pyodide/WASM package names.
- `wasm_serving`: WASM package serving mode (`"cdn"` or `"local"`).
- `wasm_asset_files`: Mapping from package name to local wheel filename.
- `runtime_serving`: PyScript/Pyodide runtime serving mode (`"cdn"` or `"local"`).
- `runtime_asset_files`: Relative runtime asset paths stored under `_webcompy-assets`.
- `lockfile_url`: Explicit Pyodide lockfile URL when applicable, else `None`.
- `resource_allow_list`: Allow-listed package-relative resource paths.
- `resource_version`: Aggregate resource hash digest for `<meta>`, or `None`.
- `static_files`: Relative paths copied from the static files directory.
- `static_routes`: Materialized virtual static route descriptors.
- `asset_hashes`: Content hashes for framework UI stylesheets and static files.
- `pwa_enabled`: Whether PWA manifest and Service Worker outputs were enabled.
- `loading_template_html`: Pre-resolved custom loading template markup, or `None`.
- `prerender_mode`: Configured prerender depth (`"none"`, `"static"`, or `"all"`).
- `prerendered_routes`: Mapping from normalized route path to HTML path under `public/`.
- `has_404_html`: Whether `public/404.html` was emitted.
- `ssr_enabled`: Whether dynamic per-request SSR remains active at runtime.
- `worker_scripts`: Optional mapping from registered worker name to generated script filename under `public/_webcompy-worker/`.
- `worker_packages`: Optional mapping from registered worker name to worker-scoped Pyodide/CDN package names.
- `worker_dep_archives`: Optional mapping from registered worker name to worker dependency archive filename under `public/_webcompy-app-package/`.
- `runtime_mode`: Client runtime topology (`"pyodide"` or `"micropython-worker"`).
- `mpy_wheel_filename`: Filename of the MicroPython main-thread renderer archive under `public/_webcompy-app-package/`, else `""`.
- `app_worker_script`: Filename of the generated App Worker bootstrap script under `public/_webcompy-worker/`, else `""`.
- `prebuilt_dir`: Optional directory on disk containing `prebuild.json` and `public/`.
- `embedded_resources`: Optional in-memory resource bytes for zero-FS deployments.

**Attributes:**

- `schema_version`: Manifest schema version integer.
- `webcompy_version`: Framework version string recorded at build time.
- `pyscript_version`: PyScript version string required at runtime.
- `app_package_name`: Importable application package name.
- `app_version`: Resolved application version string.
- `base_url`: Normalized application base URL.
- `wheel_mode`: Browser package bundling mode (`"bundled"` or `"split"`).
- `wheel_filename`: Application wheel or zip archive filename.
- `fw_wheel_filename`: Framework archive filename in split mode, else empty string.
- `extra_wheel_filenames`: Extra preloaded archive filenames, or `None`.
- `pyodide_package_names`: Extra Pyodide/WASM packages loaded by PyScript.
- `wasm_serving`: Local or CDN WASM serving mode.
- `wasm_asset_files`: Immutable mapping of package names to wheel filenames.
- `runtime_serving`: Local or CDN PyScript runtime serving mode.
- `runtime_asset_files`: Relative asset paths under the PyScript runtime prefix.
- `lockfile_url`: Lockfile URL override or `None`.
- `resource_allow_list`: Tuple of allow-listed relative resource paths.
- `resource_version`: Deterministic aggregate resource version digest or `None`.
- `static_files`: Relative static file paths present in `public/`.
- `static_routes`: Materialized virtual static route descriptors.
- `asset_hashes`: Immutable mapping of asset paths to short SHA-256 hashes.
- `pwa_enabled`: Whether PWA outputs were generated.
- `loading_template_html`: Pre-resolved custom loading template HTML or `None`.
- `prerender_mode`: Build-time prerender depth setting.
- `prerendered_routes`: Immutable mapping from normalized route paths to `public/` HTML files.
- `has_404_html`: Whether `public/404.html` exists.
- `ssr_enabled`: Whether dynamic SSR fallback is enabled at runtime.
- `worker_scripts`: Immutable mapping from worker name to generated script filename under `public/_webcompy-worker/`.
- `worker_packages`: Immutable mapping from worker name to worker package names.
- `worker_dep_archives`: Immutable mapping from worker name to dependency archive filename under `public/_webcompy-app-package/`.
- `runtime_mode`: Client runtime topology (`"pyodide"` or `"micropython-worker"`).
- `mpy_wheel_filename`: MicroPython renderer archive filename under `public/_webcompy-app-package/`, else empty string.
- `app_worker_script`: App Worker bootstrap script filename under `public/_webcompy-worker/`, else empty string.
- `prebuilt_dir`: Resolved root prebuild directory when loaded from disk, or `None`.
- `embedded_resources`: Immutable mapping of embedded resource bytes, or `None`.

#### Members

**`from_dict`** (method)

```python
@classmethod
def from_dict(
    cls,
    data: Mapping[str, Any],
    *,
    prebuilt_dir: Path | None = None,
    embedded_resources: Mapping[str, bytes] | None = None,
) -> PrebuildManifest
```

Deserialize and validate schema fields into a `PrebuildManifest`.

**Args:**

- `data`: Deserialized JSON manifest dictionary.
- `prebuilt_dir`: Optional directory path owning this manifest on disk.
- `embedded_resources`: Optional pre-loaded resource byte map for zero-FS deployments.

**Returns:** Immutable `PrebuildManifest` instance.

**Raises:**

- `WebComPyException`: If `schema_version` is unsupported or any manifest field has an invalid type or value.

**`to_dict`** (method)

```python
def to_dict(self) -> dict[str, Any]
```

Serialize the manifest to a JSON-compatible dictionary.

**Returns:** JSON-serializable representation conforming to `schema_version == 1`.

### PrebuildStaticRouteMeta

```python
class PrebuildStaticRouteMeta:
    path: str
    media_type: str
    cache_control: str
```

Key: `webcompy_server._prebuild:PrebuildStaticRouteMeta` · Exports: `from webcompy_server import PrebuildStaticRouteMeta`

Serialized metadata for a materialized virtual static route.

**Args:**

- `path`: Normalized relative URL path (no leading slash).
- `media_type`: Resolved MIME content type.
- `cache_control`: Resolved `Cache-Control` response header value.

**Attributes:**

- `path`: Normalized relative URL path.
- `media_type`: Resolved MIME content type.
- `cache_control`: Resolved `Cache-Control` header value.

#### Members

**`from_dict`** (method)

```python
@classmethod
def from_dict(cls, data: Mapping[str, Any]) -> PrebuildStaticRouteMeta
```

Deserialize route metadata from a dictionary.

**Args:**

- `data`: Mapping containing `path`, `media_type`, and `cache_control` string entries.

**Returns:** Parsed `PrebuildStaticRouteMeta` instance.

**Raises:**

- `WebComPyException`: If any required field is missing or invalid.

**`to_dict`** (method)

```python
def to_dict(self) -> dict[str, str]
```

Serialize route metadata to a JSON-compatible dictionary.

**Returns:** Dictionary containing `path`, `media_type`, and `cache_control`.

### PWAConfig

```python
class PWAConfig:
    enabled: bool = False
    manifest: ManifestConfig | None = None
    precache: Literal['auto', 'none'] = 'auto'
    precache_runtime: bool = False
    runtime: list[RuntimeCachingRule] = field(default_factory=list)
    fallback_path: str | None = None
```

Key: `webcompy_cli.config._pwa_config:PWAConfig` · Exports: `from webcompy_cli.config import PWAConfig`

Progressive Web App build configuration (disabled by default).

**Args:**

- `enabled`: Whether PWA support is active; defaults to `False`.
- `manifest`: Manifest metadata; required when `enabled` is true.
- `precache`: Precache mode, `"auto"` (enumerate build output) or `"none"` (empty precache manifest).
- `precache_runtime`: Opt-in to precaching the Python runtime files, which logs a build-time size warning.
- `runtime`: Runtime caching rules applied to same-origin requests.
- `fallback_path`: Optional path (relative to the static files directory) of an offline fallback page overriding the framework default.

**Attributes:**

- `enabled`: Whether PWA support is active.
- `manifest`: Manifest metadata; `None` when not configured.
- `precache`: Precache mode (`"auto"` or `"none"`).
- `precache_runtime`: Whether the Python runtime is precached.
- `runtime`: Runtime caching rules.
- `fallback_path`: Optional offline fallback page path.

#### Members

**`validate`** (method)

```python
def validate(self, *, app_package_path: Path, static_files_dir: str) -> None
```

Validate this configuration at build start.

**Args:**

- `app_package_path`: Filesystem path of the application package, used to resolve the static files directory.
- `static_files_dir`: Static files directory relative to the application package path.

**Raises:**

- `WebComPyException`: If any configured value is invalid or an inconsistent combination is used.

### run_inspect

```python
def run_inspect() -> None
```

Key: `webcompy_cli._inspect:run_inspect` · Exports: `from webcompy_cli import run_inspect`

Run the `webcompy inspect` CLI command.

Parses `sys.argv` for the inspect subcommands and dispatches to the selected handler.

**Returns:** `None`.

### run_server

```python
def run_server(app: WebComPyApp | None = None)
```

Key: `webcompy_cli._server:run_server` · Exports: `from webcompy_cli import run_server`

Run the development or production ASGI server.

**Args:**

- `app`: Application instance to serve. When `None`, the configuration is discovered via `discover_config` and CLI flags override the build and server options.

**Raises:**

- `WebComPyCliException`: When `--prebuilt` is combined with `--dev` or build-time override CLI flags.

### RuntimeCachingRule

```python
class RuntimeCachingRule:
    pattern: str
    strategy: RuntimeCachingStrategy
    max_entries: int | None = None
    max_age: int | None = None
```

Key: `webcompy_cli.config._pwa_config:RuntimeCachingRule` · Exports: `from webcompy_cli.config import RuntimeCachingRule`

A runtime caching rule matched against same-origin requests.

**Args:**

- `pattern`: Same-origin URL pattern; a path prefix or a glob with `*` (single segment) and `**` (any depth). Matched against the request path relative to the app scope (always starting with `/`); a missing leading slash is added at generation time. Matching uses the full URL, so different query strings are cached independently.
- `strategy`: Caching strategy applied to matching requests; one of `cache-first`, `network-first` or `stale-while-revalidate`.
- `max_entries`: Optional maximum number of entries kept in the rule's cache before eviction trims it.
- `max_age`: Optional maximum cached entry age in seconds; enforced best-effort within a worker lifetime.

**Attributes:**

- `pattern`: Same-origin URL pattern.
- `strategy`: Caching strategy applied to matching requests.
- `max_entries`: Optional maximum number of cached entries.
- `max_age`: Optional maximum cached entry age in seconds.

### RuntimeCachingStrategy

```python
RuntimeCachingStrategy: TypeAlias = Literal['cache-first', 'network-first', 'stale-while-revalidate']
```

Key: `webcompy_cli.config._pwa_config:RuntimeCachingStrategy` · Exports: `from webcompy_cli.config import RuntimeCachingStrategy`

Caching strategy applied to requests matching a runtime caching rule.

### ServerPlugin

```python
class ServerPlugin
```

Key: `webcompy_server._plugin:ServerPlugin` · Exports: `from webcompy_server import ServerPlugin`

Base class for server-only lifecycle plugins.

Subclasses provision server-lifetime resources (such as database pools or caches) into the ASGI application's `server_scope` during `on_startup`, dispose them during `on_shutdown`, and optionally supply `ServerRpcMiddleware` instances.

**Attributes:**

- `name`: Human-readable plugin name used in diagnostics and logs.

#### Members

**`get_server_rpc_middlewares`** (method)

```python
def get_server_rpc_middlewares(self) -> Sequence[ServerRpcMiddleware]
```

Return server RPC middlewares contributed by this plugin.

**Returns:** Sequence of `ServerRpcMiddleware` callables in outermost-first order.

**`on_shutdown`** (async_method)

```python
async def on_shutdown(self, scope: DIScope) -> None
```

Release server-lifetime resources provisioned in `scope`.

**Args:**

- `scope`: Application-owned server `DIScope`.

**`on_startup`** (async_method)

```python
async def on_startup(self, scope: DIScope) -> None
```

Initialize server-lifetime resources in `scope`.

**Args:**

- `scope`: Application-owned server `DIScope`.

### ServerRenderContext

```python
class ServerRenderContext(RenderContext)
```

Key: `webcompy_server._context:ServerRenderContext` · Exports: `from webcompy_server import ServerRenderContext`

Server-side `RenderContext` that provides server port implementations.

#### Members

**`get_pending_set_cookie_headers`** (method)

```python
def get_pending_set_cookie_headers(self) -> list[str]
```

Collect pending `Set-Cookie` header values.

**Returns:** List of serialized `Set-Cookie` header strings pending for the response.

**`render_html`** (async_method)

```python
async def render_html(self, **kwargs: Any) -> str
```

Render the application to an HTML string.

**Args:**

- `**kwargs`: Forwarded to `generate_html`.

**Returns:** Rendered HTML string.

### ServerRpcCall

```python
class ServerRpcCall:
    method: str
    params: Any
    kind: ServerRpcCallKind
    request_context: RpcRequestContext
    response_meta: RpcResponseMeta
```

Key: `webcompy_server._plugin:ServerRpcCall` · Exports: `from webcompy_server import ServerRpcCall`

Immutable descriptor of a server-side RPC operation passed to middleware.

**Args:**

- `method`: Registered RPC method or subscription name.
- `params`: Decoded parameters object for the RPC call.
- `kind`: Operation kind (`"unary"`, `"notify"`, `"stream"`, or `"subscribe"`).
- `request_context`: Transport-normalized request metadata for the call.
- `response_meta`: Response header/cookie collector for the call.

**Attributes:**

- `method`: Registered RPC method or subscription name.
- `params`: Decoded parameters object for the RPC call.
- `kind`: Operation kind literal.
- `request_context`: Transport-normalized request metadata for the call.
- `response_meta`: Response header/cookie collector for the call.

### ServerRpcCallKind

```python
ServerRpcCallKind: TypeAlias = Literal['unary', 'notify', 'stream', 'subscribe']
```

Key: `webcompy_server._plugin:ServerRpcCallKind` · Exports: `from webcompy_server import ServerRpcCallKind`

Operation kinds intercepted by `ServerRpcMiddleware`.

### ServerRpcMiddleware

```python
class ServerRpcMiddleware(Protocol)
```

Key: `webcompy_server._plugin:ServerRpcMiddleware` · Exports: `from webcompy_server import ServerRpcMiddleware`

Protocol for server-side RPC middleware wrapping RPC operations.

Middlewares execute outermost-first (`middlewares[0]` enters first) inside the active per-operation `DIScope`.

### StaticRoute

```python
class StaticRoute:
    path: str
    handler: Callable[[], bytes | str | Awaitable[bytes | str]]
    media_type: str | None = None
    cache_control: str | None = None
```

Key: `webcompy_server._static_route:StaticRoute` · Exports: `from webcompy_cli.config import StaticRoute`, `from webcompy_server import StaticRoute`

Programmatic virtual static endpoint served alongside the app.

Registered as an exact ASGI route during serving and materialized into static or prebuild output directories during builds. Production mode caches rendered bytes per route, whereas development mode evaluates the handler on every request.

**Args:**

- `path`: Non-empty, non-root URL path (e.g. `"/llms.txt"`). Must not contain `..` segments, `{`/`}` template braces, trailing slashes, `/_webcompy*` reserved prefixes, `index.html` / `404.html`, or directory/mount collisions.
- `handler`: Zero-argument sync or async callable returning `bytes` or UTF-8 `str` content.
- `media_type`: Explicit `Content-Type` media type, or `None` to infer from `path` with UTF-8 charset for `text/*` responses.
- `cache_control`: Explicit `Cache-Control` header value, or `None` to use serving-mode defaults.

**Attributes:**

- `path`: Normalized target URL path for the virtual static route.
- `handler`: Zero-argument sync or async content producer.
- `media_type`: Explicit MIME type override, or `None` for inference.
- `cache_control`: Explicit `Cache-Control` override, or `None`.

### WEBCOMPY_PREBUILT_DIR_ENV

```python
WEBCOMPY_PREBUILT_DIR_ENV: Final[str] = 'WEBCOMPY_PREBUILT_DIR'
```

Key: `webcompy_server._asgi:WEBCOMPY_PREBUILT_DIR_ENV` · Exports: `from webcompy_server import WEBCOMPY_PREBUILT_DIR_ENV`

Environment variable consulted when `prebuilt` is omitted.

### WebComPyBuildConfig

```python
class WebComPyBuildConfig:
    app_module: ModuleType
    app_var: str = 'app'
    dependencies: list[str] | None = None
    dependencies_from: str | None = None
    workers: dict[str, WorkerBuildConfig] | None = None
    resources: list[str] | None = None
    resource_exclude: list[str] | None = None
    version: str | None = None
    serve_all_deps: bool = True
    wasm_serving: Literal['cdn', 'local'] | None = None
    runtime_serving: Literal['cdn', 'local'] | None = None
    standalone: bool = False
    wheel_mode: Literal['bundled', 'split'] = 'bundled'
    resource_transfer: Literal['used', 'all-text'] = 'used'
    dist: str = 'dist'
    static_files_dir: str = 'static'
    prebuild_dir: str = '.webcompy-build'
    prerender: Literal['none', 'static', 'all'] = 'none'
    lockfile_sync_config: LockfileSyncConfig | None = None
    server: WebComPyServerConfig = field(default_factory=WebComPyServerConfig)
    pwa: PWAConfig = field(default_factory=PWAConfig)
    static_routes: Callable[[], Sequence[StaticRoute]] | None = None
    runtime_mode: Literal['pyodide', 'micropython-worker'] = 'pyodide'
    allow_secret_like_files: Sequence[str] = ()
```

Key: `webcompy_cli.config._build_config:WebComPyBuildConfig` · Exports: `from webcompy_cli.config import WebComPyBuildConfig`

Build configuration for a WebComPy application package.

Collects all options controlling dependency resolution, wheel building, resource handling, and serving. `app_package_path` and `app` are derived from `app_module`/`app_var` in `__post_init__`.

**Args:**

- `app_module`: Python module containing the application instance.
- `app_var`: Attribute name of the application inside `app_module`.
- `dependencies`: Explicit browser dependency names, or `None` to discover from `pyproject.toml`.
- `dependencies_from`: Optional dependency group name in `pyproject.toml` to resolve `dependencies` from.
- `workers`: Optional mapping of registered worker names to per-worker `WorkerBuildConfig` dependency and external package declarations.
- `resources`: Glob patterns selecting resource files, or `None` for the default includes. An empty list disables resources.
- `resource_exclude`: Glob patterns excluding resource files.
- `version`: Application version string, or `None` for `"0.0.0"`.
- `serve_all_deps`: Whether to bundle all pure-Python dependencies into the app wheel.
- `wasm_serving`: How WASM packages are served, or `None` to resolve from `standalone`.
- `runtime_serving`: How the PyScript/Pyodide runtime is served, or `None` to resolve from `standalone`.
- `standalone`: Whether to serve all assets locally.
- `wheel_mode`: Wheel bundling mode.
- `resource_transfer`: How resource files are transferred to the browser.
- `dist`: Output directory for the static site.
- `static_files_dir`: Directory housing static files relative to the app package path.
- `prebuild_dir`: Default directory for materialized prebuild outputs, resolved relative to `app_package_path` when relative.
- `prerender`: Build-time prerender depth policy (`"none"`, `"static"`, or `"all"`).
- `lockfile_sync_config`: Configuration for lock file synchronization.
- `server`: Server configuration.
- `pwa`: Progressive Web App build configuration.
- `static_routes`: Optional zero-argument callable returning virtual `StaticRoute` endpoints to serve and export during SSG.
- `runtime_mode`: Client runtime topology (`"pyodide"` or `"micropython-worker"`).
- `allow_secret_like_files`: Pinpoint POSIX relative paths or glob patterns explicitly permitted by the CLI secret file guard. Must be a sequence of strings (bare `str` values are rejected).

**Attributes:**

- `app_module`: Python module containing the application instance.
- `app_var`: Attribute name of the application inside `app_module`.
- `app`: The application instance resolved from `app_module`/ `app_var`.
- `app_package_path`: Directory containing the application package, derived from `app_module`.
- `dependencies`: Explicit browser dependency names, or `None` to discover from `pyproject.toml`.
- `dependencies_from`: Optional dependency group name in `pyproject.toml` to resolve `dependencies` from.
- `workers`: Optional mapping of worker names to `WorkerBuildConfig` declarations.
- `resources`: Glob patterns selecting resource files, or `None` for the default includes.
- `resource_exclude`: Glob patterns excluding resource files.
- `version`: Application version string, or `None` for `"0.0.0"`.
- `serve_all_deps`: Whether to bundle all pure-Python dependencies into the app wheel.
- `wasm_serving`: How WASM packages are served.
- `runtime_serving`: How the PyScript/Pyodide runtime is served.
- `standalone`: Whether to serve all assets locally.
- `wheel_mode`: Wheel bundling mode.
- `resource_transfer`: How resource files are transferred.
- `dist`: Output directory for the static site.
- `static_files_dir`: Directory housing static files.
- `prebuild_dir`: Default output directory for prebuilt artifacts.
- `prerender`: Build-time prerender depth policy.
- `lockfile_sync_config`: Configuration for lock file synchronization.
- `server`: Server configuration.
- `pwa`: Progressive Web App build configuration.
- `static_routes`: Optional zero-argument callable returning virtual `StaticRoute` endpoints.
- `runtime_mode`: Client runtime topology (`"pyodide"` or `"micropython-worker"`).
- `allow_secret_like_files`: Normalized tuple of explicitly allowed secret-like relative paths or glob patterns.

#### Members

**`resolve_standalone`** (method)

```python
def resolve_standalone(self)
```

Resolve implicit serving modes from the `standalone` flag.

### WebComPyServerConfig

```python
class WebComPyServerConfig:
    port: int = 8080
    dev: bool = False
    mounts: Callable[[], dict[str, ASGIApp]] | None = None
    plugins: Sequence[ServerPlugin] | Callable[[], Sequence[ServerPlugin]] = ()
```

Key: `webcompy_cli.config._server_config:WebComPyServerConfig` · Exports: `from webcompy_cli.config import WebComPyServerConfig`

Configuration for the development server, ASGI mounts, and server plugins.

**Args:**

- `port`: TCP port the server listens on.
- `dev`: Whether to run in development mode with live reload.
- `mounts`: Callable returning additional `{prefix: app}` ASGI mounts.
- `plugins`: Sequence of server-only `ServerPlugin` instances, or a zero-argument factory returning them. Never bundled into browser wheels.

**Attributes:**

- `port`: TCP port the server listens on.
- `dev`: Whether to run in development mode with live reload.
- `mounts`: Callable returning additional `{prefix: app}` ASGI mounts.
- `plugins`: Configured server-only plugins or factory callable.

### WorkerBuildConfig

```python
class WorkerBuildConfig:
    dependencies: list[str] | None = None
    dependencies_from: str | None = None
    package_path: str | Path | None = None
```

Key: `webcompy_cli.config._build_config:WorkerBuildConfig` · Exports: `from webcompy_cli.config import WorkerBuildConfig`

Build-time configuration for a single registered Web Worker.

Allows isolating worker-specific code and third-party packages from the main-thread bundle so main startup can remain free of worker-only imports and unused dependencies.

**Args:**

- `dependencies`: Explicit package names required by the worker, or `None` to resolve from `dependencies_from`, the worker's own `pyproject.toml` (when `package_path` is set), or an empty list. Mutually exclusive with `dependencies_from`.
- `dependencies_from`: Optional dependency group name in `pyproject.toml` (`[project.optional-dependencies.<group>]`) to resolve worker packages from. When `package_path` is set, reads from the external worker's `pyproject.toml`; otherwise reads from the main project's `pyproject.toml`. Mutually exclusive with `dependencies`.
- `package_path`: Path to an external pure-Python worker package directory or project root (containing `__init__.py`, `src/<pkg>/`, or a flat `<pkg>/` layout). Relative paths resolve against `WebComPyBuildConfig.app_package_path`. Native extensions (`.so`, `.pyd`, `.dylib`), overlaps with `app_package_path`, and package names matching `webcompy` or the main application package are rejected.

**Attributes:**

- `dependencies`: Explicit worker package names, or `None`.
- `dependencies_from`: Optional `pyproject.toml` group name, or `None`.
- `package_path`: External worker package path, or `None`.

## Typed RPC (Client & Server)

### add_rpc_middleware

```python
def add_rpc_middleware(middleware: RpcMiddleware) -> None
```

Key: `webcompy.rpc._middleware:add_rpc_middleware` · Exports: `from webcompy.rpc import add_rpc_middleware`

Append *middleware* to the active RPC middleware registry.

Registrations are consulted at each HTTP RPC operation, so they take effect on subsequent calls. Ordering is `middlewares[0]` outermost.

**Args:**

- `middleware`: Callable invoked with the procedure context and a `next` handle.

**Raises:**

- `RuntimeError`: If no registry is available in the current scope (no active render context).

### batch

```python
async def batch(
    *calls: RpcCall[Any, Any],
    return_exceptions: bool = False,
) -> tuple[Any, ...]
```

Key: `webcompy.rpc._contracts:batch` · Exports: `from webcompy.rpc import batch`

Await several RPC calls issued through the same transport and return their results.

`return_exceptions=False` (default) propagates the first failure; with `True` each failure is collected as an `RpcError` in the result tuple. Each occurrence of an `RpcCall` in the argument list is dispatched as its own request; reusing a call that was already awaited elsewhere raises `RuntimeError`.

**Args:**

- `*calls`: RPC calls created from the same transport instance.
- `return_exceptions`: When `True`, collect failures as `RpcError` entries instead of raising on the first one.

**Returns:** A tuple holding each call's result in call order; entries are `RpcError` instances when `return_exceptions` is `True`.

**Raises:**

- `RuntimeError`: If any call was already awaited.
- `RpcError`: If the calls are invalid, use different transports, target an unsupported or non-open connection, or the batch response is malformed.

### create_dispatcher_app

```python
def create_dispatcher_app(
    registry: ProcedureRegistry,
    *,
    parent_scope: DIScope | None = None,
    middlewares: Sequence[ServerRpcMiddleware] = (),
    plugin_runner: ServerPluginRunner | None = None,
)
```

Key: `webcompy_server.rpc._dispatcher:create_dispatcher_app` · Exports: `from webcompy_server.rpc import create_dispatcher_app`

Return the JSON-RPC dispatcher as a class-based ASGI application.

The returned app is usable directly as an ASGI application or as the endpoint of a Starlette `Route` (which dispatches to class-based ASGI apps verbatim). It serves ordinary JSON-RPC responses as `application/json` or content-negotiated `application/vnd.webcompy.rpc-frame+bin` when binary buffers are present, and single `"stream": true` calls to streaming procedures as `text/event-stream` or `application/vnd.webcompy.rpc-stream+bin`.

**Args:**

- `registry`: Procedure registry serving the dispatched calls.
- `parent_scope`: Optional server-lifetime `DIScope` parent for per-request child scopes.
- `middlewares`: Optional ordered sequence of `ServerRpcMiddleware` callables wrapping dispatched RPC calls.
- `plugin_runner`: Optional `ServerPluginRunner` supplying `server_scope`, plugin middlewares, and lazy startup.

**Returns:** The dispatcher ASGI app.

### create_rpc_ws_endpoint

```python
def create_rpc_ws_endpoint(
    registry: ProcedureRegistry,
    *,
    parent_scope: DIScope | None = None,
    middlewares: Sequence[ServerRpcMiddleware] = (),
    plugin_runner: ServerPluginRunner | None = None,
)
```

Key: `webcompy_server.rpc._ws_endpoint:create_rpc_ws_endpoint` · Exports: `from webcompy_server.rpc import create_rpc_ws_endpoint`

Return the JSON-RPC WebSocket endpoint handler for `registry`.

The endpoint accepts a WebSocket, feeds each incoming text or `WCPB` binary frame through the shared transport-neutral dispatch core (`dispatch_payload`) and writes each response back as a text or WCPB binary frame via a per-connection send queue (single FIFO path guarantees response → replay → live ordering for subscriptions). Reserved `_webcompy.*` methods are handled here: ping is answered with pong, close closes the socket with code 1011 so the client reconnect loop engages, subscribe/unsubscribe drive the subscription hub, and stream-cancel stops a per-call stream. Single `"stream": true` calls to streaming procedures are answered with a `stream_id` and streamed by the `StreamCallHub`. Starlette is imported lazily so this module stays importable outside a Starlette context.

**Args:**

- `registry`: Procedure registry serving the dispatched calls and backing the subscription/stream hubs.
- `parent_scope`: Optional server-lifetime `DIScope` parent for connection and per-operation child scopes.
- `middlewares`: Optional ordered sequence of `ServerRpcMiddleware` callables wrapping dispatched RPC calls.
- `plugin_runner`: Optional `ServerPluginRunner` supplying `server_scope`, plugin middlewares, and lazy startup.

**Returns:** The async Starlette WebSocket endpoint handler for `registry`.

### decode_wcpb

```python
def decode_wcpb(
    data: bytes | bytearray | memoryview,
    *,
    max_frame_bytes: int = DEFAULT_MAX_WCPB_FRAME_BYTES,
    max_json_bytes: int = DEFAULT_MAX_WCPB_JSON_BYTES,
    max_buffers: int = DEFAULT_MAX_WCPB_BUFFERS,
) -> Any
```

Key: `webcompy.rpc._binary_codec:decode_wcpb` · Exports: `from webcompy.rpc import decode_wcpb`

Decode a `WCPB` v1 binary frame with fail-closed bounds validation.

**Args:**

- `data`: Raw `WCPB` v1 frame bytes or buffer view.
- `max_frame_bytes`: Maximum allowed total frame byte length.
- `max_json_bytes`: Maximum allowed UTF-8 JSON envelope byte length.
- `max_buffers`: Maximum allowed number of trailing binary buffers.

**Returns:** Rehydrated JSON-RPC payload with `bytes` and `bytearray` leaves restored.

**Raises:**

- `WcpbDecodeError`: If the frame fails header, bounds, JSON, pointer, or buffer validation.

### dispatch_payload

```python
async def dispatch_payload(
    payload: Any,
    registry: ProcedureRegistry,
    *,
    result_encoder: ResultEncoder | None = None,
    entry_executor: EntryExecutor | None = None,
) -> dict[str, Any] | list[dict[str, Any]] | None
```

Key: `webcompy_server.rpc._dispatcher:dispatch_payload` · Exports: `from webcompy_server.rpc import dispatch_payload`

Dispatch a parsed JSON-RPC payload (transport-neutral).

`payload` is either a single request object or a batch array. Returns the response object(s) as plain JSON-serializable dictionaries, or `None` when there is nothing to respond (e.g. notifications only). HTTP and WebSocket transports serialize the result to their own wire format.

**Args:**

- `payload`: Parsed JSON-RPC request object, or a batch array of them.
- `registry`: Procedure registry resolving method names to handlers.
- `result_encoder`: Optional encoder replacing `encode_with_meta` for outgoing procedure results.
- `entry_executor`: Optional per-entry execution wrapper for DI scope and server RPC middleware integration.

**Returns:** The JSON-RPC response object, list of responses, or None if no response.

### encode_wcpb

```python
def encode_wcpb(rpc_payload: Any) -> bytes
```

Key: `webcompy.rpc._binary_codec:encode_wcpb` · Exports: `from webcompy.rpc import encode_wcpb`

Encode `rpc_payload` into a `WCPB` v1 binary frame.

Automatically extracts nested `bytes`, `bytearray`, and `memoryview` leaves into sidecar buffers without Base64 expansion. Non-binary leaves must already be JSON-compatible (`encode_with_meta` handles typed RPC values beforehand).

**Args:**

- `rpc_payload`: JSON-RPC request, batch array, response, or stream event object.

**Returns:** Self-delimiting `WCPB` v1 binary frame bytes.

### notify

```python
async def notify(*calls: RpcCall[Any, Any]) -> None
```

Key: `webcompy.rpc._contracts:notify` · Exports: `from webcompy.rpc import notify`

Send JSON-RPC notifications for the given calls without waiting.

**Args:**

- `*calls`: RPC calls created from the same transport instance.

**Raises:**

- `RuntimeError`: If any call was already awaited.
- `RpcError`: If the calls are invalid or use different transports.

### Procedure

```python
class Procedure:
    def __init__(self, name: str, params_type: type[P], result_type: type[R]) -> None
```

Key: `webcompy.rpc._contracts:Procedure` · Exports: `from webcompy.rpc import Procedure`

Declaration of a request/response RPC method.

Calling a procedure with a transport and parameters builds an awaitable `RpcCall`.

**Args:**

- `name`: Name of the RPC method.
- `params_type`: Dataclass type of the request parameters.
- `result_type`: Dataclass type of the response.

**Attributes:**

- `name`: Name this declaration was created with.
- `params_type`: Dataclass type of the request parameters.
- `result_type`: Dataclass type of the response.

#### Members

**`name`** (property)

```python
@property
def name(self) -> str
```

The RPC method name.

**Returns:** The name this declaration was created with.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

The dataclass type of the request parameters.

**Returns:** The parameters dataclass type.

**`result_type`** (property)

```python
@property
def result_type(self) -> type[R]
```

The dataclass type of the response.

**Returns:** The result dataclass type.

### ProcedureRegistry

```python
class ProcedureRegistry:
    def __init__(self, *, base_url: str = '/') -> None
```

Key: `webcompy.rpc._registry:ProcedureRegistry` · Exports: `from webcompy.rpc import ProcedureRegistry`

Registry of RPC procedures and subscriptions for an application.

**Args:**

- `base_url`: Base URL path used to compute the HTTP endpoint.

**Attributes:**

- `path`: The absolute URL path serving the RPC endpoint.
- `endpoint_url`: The base URL joined with the endpoint path.
- `has_procedures`: `True` when at least one procedure or subscription is registered.
- `meta_encoders`: Mapping of Python types to `(tag, encoder)` pairs.
- `meta_decoders`: Mapping of meta tags to decoder callables.

#### Members

**`bind`** (method)

```python
def bind(
    self,
    contract: Any,
    impl: Callable[..., Any] | None = None,
    *,
    partition_key: Callable[[], str | None] | None = None,
) -> Any
```

Register an implementation for an RPC contract.

**Args:**

- `contract`: A `Procedure`, `StreamingProcedure`, or `Subscription` declaring the contract.
- `impl`: The implementation function, or `None` to use as a decorator factory.
- `partition_key`: Optional server-side zero-argument partition key resolver for a shared `Subscription` contract.

**Returns:** `None` when binding directly, or a decorator that registers `impl` when called without one.

**Raises:**

- `TypeError`: If `contract` is not a recognized RPC contract type or `partition_key` is not callable.
- `WebComPyException`: If the implementation does not satisfy the contract's requirements or `partition_key` is used with a non-subscription or connection-scoped subscription contract.

**`endpoint_url`** (property)

```python
@property
def endpoint_url(self) -> str
```

The full RPC endpoint URL.

**Returns:** The base URL joined with the endpoint path.

**`get`** (method)

```python
def get(self, name: str) -> ProcedureInfo | None
```

Return the registered procedure with the given name.

**Args:**

- `name`: Name of the procedure.

**Returns:** The `ProcedureInfo` for `name`, or `None` if unknown.

**`get_subscription`** (method)

```python
def get_subscription(self, name: str) -> SubscriptionInfo | None
```

Return the registered subscription with the given name.

**Args:**

- `name`: Name of the subscription.

**Returns:** The `SubscriptionInfo` for `name`, or `None` if unknown.

**`has_procedures`** (property)

```python
@property
def has_procedures(self) -> bool
```

Whether any procedure or subscription is registered.

**Returns:** `True` if at least one procedure or subscription is registered.

**`is_known_meta_tag`** (method)

```python
def is_known_meta_tag(self, tag: str) -> bool
```

Whether a meta tag is builtin or registered.

**Args:**

- `tag`: The meta tag to check.

**Returns:** `True` if `tag` is a builtin meta tag or a registered type tag.

**`meta_decoders`** (property)

```python
@property
def meta_decoders(self) -> dict[str, Callable[[Any], Any]]
```

The registered type decoders.

**Returns:** A mapping from meta tags to decoder callables.

**`meta_encoders`** (property)

```python
@property
def meta_encoders(self) -> dict[type, tuple[str, Callable[[Any], Any]]]
```

The registered type encoders.

**Returns:** A mapping from custom types to `(tag, encoder)` pairs.

**`next_id`** (method)

```python
def next_id(self) -> int
```

Return the next monotonic JSON-RPC request id.

**Returns:** The next available request id.

**`path`** (property)

```python
@property
def path(self) -> str
```

The RPC endpoint path.

**Returns:** The absolute URL path serving the RPC endpoint.

**`register_type_handler`** (method)

```python
def register_type_handler(
    self,
    cls: type,
    encoder: Callable[[Any], Any],
    decoder: Callable[[Any], Any],
) -> None
```

Register a custom codec for RPC parameter and result values.

**Args:**

- `cls`: Custom type handled by this codec.
- `encoder`: Converts an instance of `cls` to a JSON-serializable value.
- `decoder`: Restores an instance of `cls` from the encoded value.

**`set_path`** (method)

```python
def set_path(self, path: str) -> None
```

Set the RPC endpoint path.

**Args:**

- `path`: An absolute, non-root URL path.

**Raises:**

- `WebComPyException`: If `path` is not an absolute non-root path.

### RpcBatchEntry

```python
class RpcBatchEntry:
    method: str
    params: Any
    result_type: Any
```

Key: `webcompy.rpc._middleware:RpcBatchEntry` · Exports: `from webcompy.rpc import RpcBatchEntry`

One procedure invocation inside a batch dispatched through middleware.

**Attributes:**

- `method`: RPC method name.
- `params`: Typed parameters before encoding; middleware MAY replace.
- `result_type`: Type the result is deserialized as.

### RpcCall

```python
class RpcCall:
    def __init__(
        self,
        name: str,
        params: P,
        result_type: type[R],
        transport: RpcTransport,
    ) -> None
```

Key: `webcompy.rpc._contracts:RpcCall` · Exports: `from webcompy.rpc import RpcCall`

An awaitable describing one typed JSON-RPC call.

Awaiting the instance issues the call through its transport and yields the typed result. Instances are single-use: awaiting one twice, or passing the same instance to a batch twice, raises `RuntimeError`.

**Args:**

- `name`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: Type the result is deserialized as.
- `transport`: Transport executing the call.

### RpcContext

```python
class RpcContext:
    method: str = ''
    params: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    result_type: Any = None
    is_batch: bool = False
    batch_entries: list[RpcBatchEntry] | None = None
```

Key: `webcompy.rpc._middleware:RpcContext` · Exports: `from webcompy.rpc import RpcContext`

Mutable view of an outgoing JSON-RPC operation handled by middleware.

For single calls `method`/`params`/`result_type` describe the operation and `is_batch` is `False`. For batch dispatches `is_batch` is `True`, `method` is empty, and `batch_entries` lists every invocation in order; middleware MAY replace any entry's `params` before the envelopes are encoded. `headers` starts empty and is merged onto the fixed transport headers.

**Args:**

- `method`: RPC method name (empty for batches).
- `params`: Typed parameters before encoding.
- `headers`: Extra request headers contributed by middleware.
- `result_type`: Type the result is deserialized as.
- `is_batch`: Whether this context wraps a batch dispatch.
- `batch_entries`: Per-invocation view when `is_batch` is `True`.

**Attributes:**

- `method`: RPC method name (empty for batches).
- `params`: Typed parameters before encoding.
- `headers`: Extra request headers contributed by middleware.
- `result_type`: Type the result is deserialized as.
- `is_batch`: Whether this context wraps a batch dispatch.
- `batch_entries`: Per-invocation view when `is_batch` is `True`.

### RpcError

```python
class RpcError(WebComPyException):
    def __init__(self, code: int, message: str, data: Any = None) -> None
```

Key: `webcompy.rpc._errors:RpcError` · Exports: `from webcompy.rpc import RpcError`, `from webcompy_data.testing import RpcError`

A JSON-RPC error returned by the server or raised by the client.

**Args:**

- `code`: JSON-RPC error code, e.g. `SERVER_ERROR`.
- `message`: Human-readable error message.
- `data`: Optional error payload supplied by the server.

**Attributes:**

- `code`: JSON-RPC error code carried by the error.
- `message`: Human-readable error message.
- `data`: Optional error payload; `None` when absent.

### RpcHttpClient

```python
class RpcHttpClient:
    def __init__(self) -> None
```

Key: `webcompy.rpc._contracts:RpcHttpClient` · Exports: `from webcompy.rpc import RpcHttpClient`

JSON-RPC transport dispatching calls over HTTP.

Uses content-negotiated `application/json` or `WCPB` v1 binary sidecar frames (`application/vnd.webcompy.rpc-frame+bin`) for calls, notifications, and batches. Streams are delivered over SSE (`text/event-stream`) or length-prefixed `WCPB` v1 binary chunks (`application/vnd.webcompy.rpc-stream+bin`); subscriptions are not supported and always raise `RpcError`.

#### Members

**`call`** (async_method)

```python
async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any
```

Perform a request/response JSON-RPC call over HTTP.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize the result as this type.

**Returns:** The method result.

**`notify`** (async_method)

```python
async def notify(self, method: str, params: Any = None) -> None
```

Send a JSON-RPC notification over HTTP.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.

**`stream`** (method)

```python
def stream(
    self,
    method: str,
    params: Any = None,
    *,
    result_type: Any = None,
) -> RpcStream[Any]
```

Start a finite streaming JSON-RPC call over HTTP.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize each item as this type.

**Returns:** A `RpcStream` of items from the server.

**`subscribe`** (method)

```python
def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any
```

Unavailable on the HTTP transport.

**Args:**

- `method`: Name of the subscription method.
- `params`: Parameters object for the subscription.
- `event_type`: Type of the expected events.

**Returns:** Never; this method always raises.

**Raises:**

- `RpcError`: Always, because subscriptions require a WebSocket.

### RpcMiddleware

```python
RpcMiddleware: TypeAlias = Callable[[RpcContext, RpcNext], Awaitable[Any]]
```

Key: `webcompy.rpc._middleware:RpcMiddleware` · Exports: `from webcompy.rpc import RpcMiddleware`

Async callable that wraps one HTTP JSON-RPC operation.

Receives the typed procedure context and a `next` handle whose synthetic `response` short-circuits the wire while keeping schema validation.

### RpcMiddlewareRegistry

```python
class RpcMiddlewareRegistry:
    def __init__(self) -> None
```

Key: `webcompy.rpc._middleware:RpcMiddlewareRegistry` · Exports: `from webcompy.rpc import RpcMiddlewareRegistry`

Ordered, additively mutated collection of RPC middlewares.

One instance is provided per render context under `RPC_MIDDLEWARE_KEY`. Middlewares are consulted at each operation, so registrations made after installation take effect on subsequent calls.

#### Members

**`middlewares`** (property)

```python
@property
def middlewares(self) -> tuple[RpcMiddleware, ...]
```

Snapshot of registered middlewares in registration order.

**Returns:** Middlewares ordered so index `0` is the outermost layer.

**`use`** (method)

```python
def use(self, middleware: RpcMiddleware) -> None
```

Append *middleware* to the registry.

**Args:**

- `middleware`: Async callable invoked with the operation context and a `next` callable.

### RpcRequestContext

```python
class RpcRequestContext:
    transport: RpcTransportKind
    path: str = '/_webcompy-rpc'
    headers: Mapping[str, str] = field(default_factory=dict)
    cookies: Mapping[str, str] = field(default_factory=dict)
    query_params: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    client: tuple[str, int] | None = None
    asgi_state: Mapping[str, Any] = field(default_factory=dict)
```

Key: `webcompy.rpc._context:RpcRequestContext` · Exports: `from webcompy.rpc import RpcRequestContext`

Immutable, transport-normalized request metadata for server RPC handlers.

Resolved inside bound RPC procedures, middlewares, and subscription partition callbacks via `inject(RpcRequestContext)` without adding transport parameters to contract signatures.

**Args:**

- `transport`: Transport kind (`"http"`, `"ws"`, `"sse"`, or `"in_process"`).
- `path`: Request URL path. Defaults to `"/_webcompy-rpc"`.
- `headers`: Request headers; normalized to lowercase keys and exposed as an immutable mapping.
- `cookies`: Parsed request cookies exposed as an immutable mapping.
- `query_params`: Parsed query string parameters mapping names to tuples of string values.
- `client`: Remote client `(host, port)` tuple when available.
- `asgi_state`: Read-only view of upstream ASGI `scope["state"]` values.

**Attributes:**

- `transport`: Transport kind for the active RPC operation.
- `path`: Request URL path.
- `headers`: Immutable mapping of lowercase header names to values.
- `cookies`: Immutable mapping of cookie names to values.
- `query_params`: Immutable mapping of query parameter names to value tuples.
- `client`: Remote client `(host, port)` tuple, or `None`.
- `asgi_state`: Read-only mapping of ASGI scope state entries.

#### Members

**`header`** (method)

```python
def header(self, name: str, default: str | None = None) -> str | None
```

Look up a request header case-insensitively.

**Args:**

- `name`: Header name to look up.
- `default`: Value returned when the header is absent.

**Returns:** The header value if present, otherwise `default`.

### RpcResponseMeta

```python
class RpcResponseMeta:
    def __init__(self, transport: RpcTransportKind = 'http') -> None
```

Key: `webcompy.rpc._context:RpcResponseMeta` · Exports: `from webcompy.rpc import RpcResponseMeta`

Mutable response header and cookie collector for server RPC handlers.

Resolved via `inject(RpcResponseMeta)`. Mutations succeed on `"http"` and `"in_process"` transports and fail fast with `RpcResponseMetaError` on `"ws"` and `"sse"` transports where HTTP response headers cannot be emitted.

**Args:**

- `transport`: Transport kind for the active RPC operation.

**Raises:**

- `ValueError`: If `transport` is not a valid RPC transport kind.

**Attributes:**

- `transport`: Transport kind associated with this metadata handle.
- `is_mutable`: `True` when response headers and cookies may be mutated.
- `headers`: Immutable tuple of buffered `(name, value)` header pairs.
- `cookies`: Immutable tuple of buffered `Set-Cookie` header values.

#### Members

**`append_header`** (method)

```python
def append_header(self, name: str, value: str) -> None
```

Append a response header without removing existing values for `name`.

**Args:**

- `name`: HTTP header name.
- `value`: HTTP header value.

**`cookies`** (property)

```python
@property
def cookies(self) -> tuple[str, ...]
```

Buffered `Set-Cookie` header values.

**Returns:** Tuple of serialized `Set-Cookie` header strings in insertion order.

**`delete_cookie`** (method)

```python
def delete_cookie(
    self,
    key: str,
    *,
    path: str = '/',
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    samesite: Literal['lax', 'strict', 'none'] | None = 'lax',
) -> None
```

Append an expired `Set-Cookie` header to delete a cookie.

**Args:**

- `key`: Cookie name to delete.
- `path`: Cookie path scope. Defaults to `"/"`.
- `domain`: Optional cookie domain scope.
- `secure`: Whether to add the `Secure` attribute.
- `httponly`: Whether to add the `HttpOnly` attribute.
- `samesite`: `SameSite` policy (`"lax"`, `"strict"`, `"none"`, or `None` to omit).

**`headers`** (property)

```python
@property
def headers(self) -> tuple[tuple[str, str], ...]
```

Buffered custom response headers.

**Returns:** Tuple of `(name, value)` header pairs in insertion order.

**`is_mutable`** (property)

```python
@property
def is_mutable(self) -> bool
```

Whether this transport permits mutating HTTP response headers.

**Returns:** `False` on `"ws"` and `"sse"` transports, otherwise `True`.

**`set_cookie`** (method)

```python
def set_cookie(
    self,
    key: str,
    value: str = '',
    *,
    max_age: int | None = None,
    expires: str | int | None = None,
    path: str = '/',
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    samesite: Literal['lax', 'strict', 'none'] | None = 'lax',
) -> None
```

Append a `Set-Cookie` header to the response.

**Args:**

- `key`: Cookie name.
- `value`: Cookie value.
- `max_age`: Optional lifetime in seconds.
- `expires`: Optional expiration offset in seconds or HTTP-date string.
- `path`: Cookie path scope. Defaults to `"/"`.
- `domain`: Optional cookie domain scope.
- `secure`: Whether to add the `Secure` attribute.
- `httponly`: Whether to add the `HttpOnly` attribute.
- `samesite`: `SameSite` policy (`"lax"`, `"strict"`, `"none"`, or `None` to omit).

**Raises:**

- `ValueError`: If `key` is empty or `samesite` is invalid.

**`set_header`** (method)

```python
def set_header(self, name: str, value: str) -> None
```

Set a response header, replacing any previous values for `name`.

**Args:**

- `name`: HTTP header name.
- `value`: HTTP header value.

**`to_asgi_headers`** (method)

```python
def to_asgi_headers(self) -> list[tuple[bytes, bytes]]
```

Serialize buffered headers and cookies for ASGI `http.response.start`.

**Returns:** List of `(name_bytes, value_bytes)` tuples encoded in `latin-1`.

**`transport`** (property)

```python
@property
def transport(self) -> RpcTransportKind
```

Transport kind associated with this response metadata handle.

**Returns:** The transport kind literal.

### RpcResponseMetaError

```python
class RpcResponseMetaError(WebComPyException)
```

Key: `webcompy.rpc._context:RpcResponseMetaError` · Exports: `from webcompy.rpc import RpcResponseMetaError`

Raised when response headers or cookies are mutated on a locked transport.

### RpcStream

```python
class RpcStream(Generic[T]):
    def __init__(
        self,
        *,
        cancel: Callable[[], None] | None = None,
        decode: Callable[[Any, Any], T] | None = None,
        closed: bool = False,
    ) -> None
```

Key: `webcompy.rpc._stream:RpcStream` · Exports: `from webcompy.rpc import RpcStream`, `from webcompy_data.testing import RpcStream`

An async iterator over a finite, call-scoped RPC stream.

`.state` is a `Signal[RpcStreamState]`: `OPEN` while the stream is active, `CLOSED` after normal exhaustion or explicit close, and `FAILED` when the stream failed. `.close()` is idempotent, terminates the stream, and cancels the underlying transport. Streams created inside component setup are closed automatically on component destroy.

**Args:**

- `cancel`: Optional callback cancelling the underlying transport.
- `decode`: Optional two-argument function decoding each raw item.
- `closed`: When `True`, the stream starts already closed.

**Attributes:**

- `state`: `Signal[RpcStreamState]` — `OPEN` while active, `CLOSED` after normal exhaustion or explicit close, and `FAILED` when the stream failed.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Terminate the stream and cancel the underlying transport.

### RpcStreamState

```python
class RpcStreamState(Enum)
```

Key: `webcompy.rpc._stream:RpcStreamState` · Exports: `from webcompy.rpc import RpcStreamState`

Lifecycle stages of an `RpcStream`.

`OPEN` while active, `CLOSED` after normal exhaustion or explicit closure, and `FAILED` when the stream failed.

### RpcSubscription

```python
class RpcSubscription(Generic[E]):
    def __init__(
        self,
        client: RpcWsClient,
        method: str,
        params: Any,
        event_type: type[E] | None,
        *,
        closed: bool = False,
    ) -> None
```

Key: `webcompy.rpc._ws_client:RpcSubscription` · Exports: `from webcompy import RpcSubscription`, `from webcompy.rpc import RpcSubscription`

An async iterator of server events for one subscription.

`.state` is a `Signal[RpcSubscriptionState]`: `PENDING` until the server confirms, `ACTIVE` while events flow, `RESYNC_REQUIRED` when the server reports the replay buffer overflowed (the caller should refetch authoritative state and resubscribe), and `CLOSED` after unsubscribe or close. `.last_cursor` is a `Signal[int | None]` tracking the last received cursor, used for automatic rejoin after reconnects.

**Args:**

- `client`: The client this subscription belongs to.
- `method`: Name of the subscription method.
- `params`: Parameters object for the subscription.
- `event_type`: When given, deserialize events as this type.
- `closed`: When `True`, the subscription starts already closed.

**Attributes:**

- `state`: `Signal[RpcSubscriptionState]` tracking the subscription lifecycle.
- `last_cursor`: `Signal[int | None]` tracking the last received cursor, used for automatic rejoin after reconnects.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

End the subscription and detach it from the client.

### RpcSubscriptionState

```python
class RpcSubscriptionState(Enum)
```

Key: `webcompy.rpc._ws_client:RpcSubscriptionState` · Exports: `from webcompy import RpcSubscriptionState`, `from webcompy.rpc import RpcSubscriptionState`

Lifecycle stages of an `RpcSubscription`.

`PENDING` until the server confirms, `ACTIVE` while events flow, `RESYNC_REQUIRED` when the server's replay buffer overflowed, and `CLOSED` after unsubscribe or close.

### RpcTransport

```python
class RpcTransport(Protocol)
```

Key: `webcompy.rpc._contracts:RpcTransport` · Exports: `from webcompy.rpc import RpcTransport`

Transport-neutral JSON-RPC operations implemented by RPC clients.

Contract classes invoke these methods to issue calls, notifications, streams, and subscriptions through whichever client they are bound to.

#### Members

**`call`** (async_method)

```python
async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any
```

Perform a request/response JSON-RPC call.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize the result as this type.

**Returns:** The method result.

**`notify`** (async_method)

```python
async def notify(self, method: str, params: Any = None) -> None
```

Send a JSON-RPC notification without waiting for a result.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.

**`stream`** (method)

```python
def stream(self, method: str, params: Any = None, *, result_type: Any = None) -> Any
```

Start a finite streaming JSON-RPC call.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize each item as this type.

**Returns:** A stream of items from the server.

**`subscribe`** (method)

```python
def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any
```

Subscribe to a server-side event stream.

**Args:**

- `method`: Name of the subscription method.
- `params`: Parameters object for the subscription.
- `event_type`: When given, deserialize each event as this type.

**Returns:** A subscription yielding server events.

### RpcTransportKind

```python
RpcTransportKind: TypeAlias = Literal['http', 'ws', 'sse', 'in_process']
```

Key: `webcompy.rpc._context:RpcTransportKind` · Exports: `from webcompy.rpc import RpcTransportKind`

Supported transport kinds for server RPC request contexts.

### RpcWsClient

```python
class RpcWsClient:
    def __init__(
        self,
        url: str | None = None,
        *,
        heartbeat_interval: float | None = 30.0,
        heartbeat_timeout: float = 10.0,
        reconnect_base_delay: float = 1.0,
        reconnect_max_delay: float = 30.0,
        reconnect_max_attempts: int | None = None,
        max_queue: int | None = None,
    ) -> None
```

Key: `webcompy.rpc._ws_client:RpcWsClient` · Exports: `from webcompy import RpcWsClient`, `from webcompy.rpc import RpcWsClient`

JSON-RPC 2.0 over a shared, auto-reconnecting WebSocket.

Calls correlate responses by `id` and raise `RpcError` on error or disconnect (never silently retried). `subscribe` returns an `RpcSubscription` async iterator that automatically rejoins with the last received cursor after reconnects. Optional application-level heartbeat detects dead connections and forces an abnormal close so the reconnect loop engages. Live-client runtime (or non-no-op port): outside live-client contexts without a real socket port a warning is emitted and no socket work is performed.

Create the client inside component setup so its subscriptions and the shared socket are released automatically on component destroy. When the client is held outside a component (e.g. a module-level service), call `close()` explicitly to release the connection.

**Args:**

- `url`: WebSocket endpoint URL. Defaults to the app's RPC endpoint.
- `heartbeat_interval`: Seconds between application-level pings, or `None` to disable the heartbeat. Defaults to 30.
- `heartbeat_timeout`: Seconds without any frame after which the connection is force-closed. Defaults to 10.
- `reconnect_base_delay`: Base delay in seconds before reconnecting. Defaults to 1.
- `reconnect_max_delay`: Maximum delay in seconds before reconnecting. Defaults to 30.
- `reconnect_max_attempts`: Optional bound on the number of reconnection attempts.
- `max_queue`: Optional bound on the per-subscription message queue.

**Attributes:**

- `state`: Signal holding the `ConnectionState` of the underlying WebSocket connection.
- `last_error`: Signal holding the most recent decode or protocol error, or `None`.

#### Members

**`call`** (async_method)

```python
async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any
```

Perform a request/response JSON-RPC call over the WebSocket.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize the result as this type.

**Returns:** The method result.

**Raises:**

- `RpcError`: If the client is unusable or the connection is not open.

**`close`** (method)

```python
def close(self) -> None
```

Close the client and all its streams and subscriptions.

**`last_error`** (property)

```python
@property
def last_error(self) -> Signal[Exception | None]
```

The most recent decode or protocol error, if any.

**Returns:** A signal holding the last error, or `None`.

**`notify`** (async_method)

```python
async def notify(self, method: str, params: Any = None) -> None
```

Send a JSON-RPC notification over the WebSocket.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.

**Raises:**

- `RpcError`: If the client is unusable or the connection is not open.

**`state`** (property)

```python
@property
def state(self) -> Signal[ConnectionState]
```

The state of the underlying WebSocket connection.

**Returns:** A signal holding `ConnectionState`.

**`stream`** (method)

```python
def stream(
    self,
    method: str,
    params: Any = None,
    *,
    result_type: Any = None,
) -> RpcStream[Any]
```

Start a finite streaming JSON-RPC call over the WebSocket.

**Args:**

- `method`: Name of the RPC method.
- `params`: Parameters object for the method.
- `result_type`: When given, deserialize each item as this type.

**Returns:** An `RpcStream` items from the server. Outside the browser an already closed stream is returned.

**Raises:**

- `RpcError`: If the client is unusable or the connection is not open.

**`subscribe`** (method)

```python
def subscribe(
    self,
    method: str,
    params: Any = None,
    *,
    event_type: type[E] | None = None,
) -> RpcSubscription[E]
```

Subscribe to server-side events over the WebSocket.

**Args:**

- `method`: Name of the subscription method.
- `params`: Parameters object for the subscription.
- `event_type`: When given, deserialize events as this type.

**Returns:** An `RpcSubscription` yielding the server's events.

### SERVER_ERROR

```python
SERVER_ERROR = -32000
```

Key: `webcompy.rpc._errors:SERVER_ERROR` · Exports: `from webcompy_data.testing import SERVER_ERROR`

### StreamingProcedure

```python
class StreamingProcedure:
    def __init__(self, name: str, params_type: type[P], result_type: type[T]) -> None
```

Key: `webcompy.rpc._contracts:StreamingProcedure` · Exports: `from webcompy.rpc import StreamingProcedure`

Declaration of a finite streaming RPC method.

Calling a streaming procedure with a transport and parameters starts a call-scoped `RpcStream`.

**Args:**

- `name`: Name of the RPC method.
- `params_type`: Dataclass type of the request parameters.
- `result_type`: Dataclass type of each stream item.

**Attributes:**

- `name`: Name this declaration was created with.
- `params_type`: Dataclass type of the request parameters.
- `result_type`: Dataclass type of each stream item.

#### Members

**`name`** (property)

```python
@property
def name(self) -> str
```

The RPC method name.

**Returns:** The name this declaration was created with.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

The dataclass type of the request parameters.

**Returns:** The parameters dataclass type.

**`result_type`** (property)

```python
@property
def result_type(self) -> type[T]
```

The dataclass type of each stream item.

**Returns:** The item dataclass type.

### Subscription

```python
class Subscription:
    def __init__(
        self,
        name: str,
        params_type: type[P],
        event_type: type[E],
        replay_size: int = 256,
        *,
        scope: Literal['shared', 'connection'] = 'shared',
        partition_key: Callable[[], str | None] | None = None,
    ) -> None
```

Key: `webcompy.rpc._contracts:Subscription` · Exports: `from webcompy.rpc import Subscription`

Declaration of a server-side event subscription.

Calling a subscription with a transport and parameters starts an `RpcSubscription` yielding typed events.

**Args:**

- `name`: Name of the subscription method.
- `params_type`: Dataclass type of the request parameters.
- `event_type`: Dataclass type of each event.
- `replay_size`: Suggested number of events the server replays to a rejoining client. Defaults to 256.
- `scope`: Stream sharing scope (`"shared"` or `"connection"`). Defaults to `"shared"`.
- `partition_key`: Optional zero-argument callable resolving a tenant or user partition token inside the subscribe DI scope. Cannot be combined with `scope="connection"`.

**Raises:**

- `TypeError`: If `partition_key` is neither `None` nor callable.
- `ValueError`: If `replay_size` is less than 1, `scope` is invalid, or `scope="connection"` is combined with `partition_key`.

**Attributes:**

- `name`: Name this declaration was created with.
- `params_type`: Dataclass type of the request parameters.
- `event_type`: Dataclass type of each event.
- `replay_size`: Suggested number of events the server replays to a rejoining client.
- `scope`: Configured stream sharing scope.
- `partition_key`: Optional zero-argument partition key resolver.

#### Members

**`event_type`** (property)

```python
@property
def event_type(self) -> type[E]
```

The dataclass type of each event.

**Returns:** The event dataclass type.

**`name`** (property)

```python
@property
def name(self) -> str
```

The RPC method name.

**Returns:** The name this declaration was created with.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

The dataclass type of the request parameters.

**Returns:** The parameters dataclass type.

**`partition_key`** (property)

```python
@property
def partition_key(self) -> Callable[[], str | None] | None
```

The optional zero-argument partition key resolver.

**Returns:** The configured partition key callable, or `None`.

**`replay_size`** (property)

```python
@property
def replay_size(self) -> int
```

The suggested event replay size for rejoin.

**Returns:** The configured replay size.

**`scope`** (property)

```python
@property
def scope(self) -> Literal['shared', 'connection']
```

The stream sharing scope.

**Returns:** Either `"shared"` or `"connection"`.

### WCPB_FRAME_MEDIA_TYPE

```python
WCPB_FRAME_MEDIA_TYPE = 'application/vnd.webcompy.rpc-frame+bin'
```

Key: `webcompy.rpc._binary_codec:WCPB_FRAME_MEDIA_TYPE` · Exports: `from webcompy.rpc import WCPB_FRAME_MEDIA_TYPE`

MIME media type for single/batch WCPB v1 RPC frames.

### WCPB_STREAM_MEDIA_TYPE

```python
WCPB_STREAM_MEDIA_TYPE = 'application/vnd.webcompy.rpc-stream+bin'
```

Key: `webcompy.rpc._binary_codec:WCPB_STREAM_MEDIA_TYPE` · Exports: `from webcompy.rpc import WCPB_STREAM_MEDIA_TYPE`

MIME media type for length-prefixed WCPB v1 streaming responses.

### WcpbDecodeError

```python
class WcpbDecodeError(WebComPyException):
    def __init__(self, message: str = '', *, frames: tuple[Any, ...] = ()) -> None
```

Key: `webcompy.rpc._binary_codec:WcpbDecodeError` · Exports: `from webcompy.rpc import WcpbDecodeError`

Raised when a WCPB binary frame or stream chunk fails structural or bounds validation.

**Args:**

- `message`: Error description.
- `frames`: Decoded stream frames preceding the failure within the same chunk.

**Attributes:**

- `frames`: Decoded stream frames preceding the failure within the same chunk.

## Hydration & State Transfer

### apply_transfer_meta

```python
def apply_transfer_meta(
    data: Any,
    meta: Mapping[str, str] | None,
    *,
    strict: bool = False,
    decoders: Mapping[str, Callable[[Any], Any]] | None = None,
) -> Any
```

Key: `webcompy.hydration._transfer_meta:apply_transfer_meta` · Exports: `from webcompy.hydration import apply_transfer_meta`

Apply transfer meta type tags to decoded JSON data.

Walks the meta map in order of path depth and decodes each tagged value, rebuilding the structure without mutating `data`.

**Args:**

- `data`: JSON-decoded response value.
- `meta`: Map of JSON Pointer paths to type tags, or `None` for a no-op.
- `strict`: Whether unknown tags raise instead of warning.
- `decoders`: Optional mapping of type tags to decoder callables, merged over the built-in decoders.

**Returns:** The decoded value with tagged entries converted.

**Raises:**

- `ValueError`: If `meta` is not a mapping or a meta path does not exist in `data`.

### decode

```python
def decode(value: Any) -> Any
```

Key: `webcompy.hydration._codec:decode` · Exports: `from webcompy.hydration import decode`

Decode an encoded structure back into Python values.

Type-tagged dicts are decoded through the registered handlers; plain dicts and lists are decoded recursively.

**Args:**

- `value`: Encoded JSON-compatible value.

**Returns:** The decoded Python value.

### encode

```python
def encode(
    value: Any,
    _seen: set[int] | None = None,
    _flag: _FailureFlag | None = None,
) -> Any
```

Key: `webcompy.hydration._codec:encode` · Exports: `from webcompy.hydration import encode`

Encode a value into a JSON-compatible structure with type tags.

Values covered by JSON pass through unchanged; dicts and lists are encoded recursively; supported Python types become `__webcompy_` tagged envelopes. Unencodable values are dropped and reported via logging.

**Args:**

- `value`: Value to encode.
- `_seen`: Object ids currently being encoded, for cycle detection.
- `_flag`: Failure flag marking the payload as lossy when a value cannot be encoded.

**Returns:** A JSON-compatible representation of `value`.

### encode_with_meta

```python
def encode_with_meta(
    value: Any,
    *,
    type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]] | None = None,
) -> tuple[Any, dict[str, str]]
```

Key: `webcompy.hydration._transfer_meta:encode_with_meta` · Exports: `from webcompy.hydration import encode_with_meta`

Encode a value for JSON alongside a map of type-tag metadata.

Non-JSON types are converted into JSON-friendly forms, and each conversion is recorded as a JSON Pointer path-to-type-tag entry in the returned metadata map.

**Args:**

- `value`: Value to encode.
- `type_handlers`: Optional mapping of types to `(tag, encoder)` pairs for custom types.

**Returns:** A tuple of the encoded JSON-friendly value and the metadata map of JSON Pointer paths to type tags.

### has_resolved_data

```python
def has_resolved_data(component_id: str) -> bool
```

Key: `webcompy.hydration:has_resolved_data` · Exports: `from webcompy.hydration import has_resolved_data`

Return whether hydration payload data exists for a component.

**Args:**

- `component_id`: Transfer ID of the component.

**Returns:** `True` when the injected hydration payload contains data for `component_id`.

### HydrationMismatchRecord

```python
class HydrationMismatchRecord:
    kind: MismatchKind
    expected: Any
    actual: Any
    component_id: str = ''
```

Key: `webcompy.hydration._report:HydrationMismatchRecord` · Exports: `from webcompy.hydration import HydrationMismatchRecord`

One server/client hydration mismatch observation.

**Args:**

- `kind`: Kind of mismatch observed.
- `expected`: Server-rendered value the client expected.
- `actual`: Value actually found in the client DOM.
- `component_id`: Component the mismatch occurred in, when known.

**Attributes:**

- `kind`: Kind of mismatch observed.
- `expected`: Server-rendered value the client expected.
- `actual`: Value actually found in the client DOM.
- `component_id`: Component the mismatch occurred in, when known.

### merge_meta_into_body

```python
def merge_meta_into_body(json_data: Any, meta: Mapping[str, str]) -> dict[str, Any]
```

Key: `webcompy.hydration._transfer_meta:merge_meta_into_body` · Exports: `from webcompy.hydration import merge_meta_into_body`

Merge the transfer meta map into a JSON response body.

Body mode requires a top-level JSON object so the meta map can be embedded under `META_BODY_KEY`.

**Args:**

- `json_data`: Response body to attach the meta map to.
- `meta`: Map of JSON Pointer paths to type tags.

**Returns:** A dict combining `json_data` with the embedded meta map.

**Raises:**

- `WebComPyException`: If `json_data` is not a dict.

### META_BODY_KEY

```python
META_BODY_KEY = '__webcompy_transfer_meta__'
```

Key: `webcompy.hydration._transfer_meta:META_BODY_KEY` · Exports: `from webcompy.hydration import META_BODY_KEY`

Body key carrying the transfer meta map in body mode.

### META_HEADER_NAME

```python
META_HEADER_NAME = 'X-WebComPy-Transfer-Meta'
```

Key: `webcompy.hydration._transfer_meta:META_HEADER_NAME` · Exports: `from webcompy.hydration import META_HEADER_NAME`

HTTP header carrying the transfer meta map in header mode.

### record_mismatch

```python
def record_mismatch(
    kind: MismatchKind,
    expected: Any,
    actual: Any,
    component_id: str = '',
) -> None
```

Key: `webcompy.hydration._report:record_mismatch` · Exports: `from webcompy.hydration import record_mismatch`

Record a hydration mismatch with the active reporter, if any.

Mismatches observed outside an active hydration window are ignored.

**Args:**

- `kind`: Kind of mismatch observed.
- `expected`: Server-rendered value the client expected.
- `actual`: Value actually found in the client DOM.
- `component_id`: Component the mismatch occurred in, when known.

### register_type_handler

```python
def register_type_handler(
    cls: type,
    encoder: Callable[[Any], Any],
    decoder: Callable[[Any], Any],
) -> None
```

Key: `webcompy.hydration._codec:register_type_handler` · Exports: `from webcompy.hydration import register_type_handler`

Register a custom encoder/decoder pair for a type in the transfer codec.

**Args:**

- `cls`: Type whose instances the handlers apply to.
- `encoder`: Callable turning an instance into an encodable payload.
- `decoder`: Callable turning the encoded payload back into a value.

## Port Interfaces & Server Implementations

### add_fetch_middleware

```python
def add_fetch_middleware(middleware: FetchMiddleware) -> None
```

Key: `webcompy.ports._middleware:add_fetch_middleware` · Exports: `from webcompy.ports import add_fetch_middleware`

Append *middleware* to the active fetch middleware registry.

The call is threaded through the current DI scope. Registrations remain visible to subsequent fetch operations (including streaming); ordering is `middlewares[0]` outermost.

**Args:**

- `middleware`: Callable invoked with the request view and a `next` handle.

**Raises:**

- `RuntimeError`: If no registry is available in the current scope (no active render context).

### ASYNC_SCHEDULER_PORT_KEY

```python
ASYNC_SCHEDULER_PORT_KEY: InjectKey[AsyncSchedulerPort] = InjectKey('webcompy-port-async-scheduler')
```

Key: `webcompy.ports._keys:ASYNC_SCHEDULER_PORT_KEY` · Exports: `from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY`

Injection key for the `AsyncSchedulerPort` implementation.

### AsyncSchedulerPort

```python
class AsyncSchedulerPort(ABC)
```

Key: `webcompy.ports._async_scheduler:AsyncSchedulerPort` · Exports: `from webcompy.ports import AsyncSchedulerPort`

Scheduling and draining surface for background and render tasks.

Implementations wrap the `asyncio` event loop of the current runtime. Browser implementations run tasks fire-and-forget on the persistent page event loop; server implementations additionally keep a registry so rendering can await pending work before the render context is disposed.

#### Members

**`await_pending`** (async_method)

```python
async def await_pending(self, *, only_render: bool = False) -> None
```

Await all currently scheduled tasks.

**Args:**

- `only_render`: When true, only await tasks scheduled with `schedule(coro, render=True)`. Tasks scheduled without the flag SHALL NOT block the call.

**`schedule`** (method)

```python
def schedule(
    self,
    coro: Coroutine[Any, Any, Any],
    *,
    render: bool = False,
) -> asyncio.Task[Any]
```

Schedule a coroutine as an `asyncio.Task`.

**Args:**

- `coro`: The coroutine to schedule.
- `render`: Whether the task is a hydration/render task that must complete before the browser hydration reveal (awaitable via `await_pending(only_render=True)`).

**Returns:** The `asyncio.Task` wrapping the scheduled coroutine.

### BLOB_URL_PORT_KEY

```python
BLOB_URL_PORT_KEY: InjectKey[BlobUrlPort] = InjectKey('webcompy-port-blob-url')
```

Key: `webcompy.ports._keys:BLOB_URL_PORT_KEY` · Exports: `from webcompy.ports import BLOB_URL_PORT_KEY`

Injection key for the `BlobUrlPort` implementation.

### BlobUrlPort

```python
class BlobUrlPort(ABC)
```

Key: `webcompy.ports._blob_url:BlobUrlPort` · Exports: `from webcompy.ports import BlobUrlPort`

Port abstracting browser `URL.createObjectURL` and `URL.revokeObjectURL`.

Implementations mint revocable `blob:` Object URLs from in-memory binary buffers and release their underlying browser storage on demand. Server implementations set `noop = True` and perform no I/O.

**Attributes:**

- `noop`: `True` on server/no-op ports so callers degrade cleanly during SSR and SSG without minting URLs.

#### Members

**`create_object_url`** (method)

```python
def create_object_url(
    self,
    data: bytes | bytearray | memoryview,
    mime_type: str = 'application/octet-stream',
) -> str
```

Create a `blob:` Object URL backed by `data`.

**Args:**

- `data`: Raw binary payload to expose through the Object URL.
- `mime_type`: MIME media type assigned to the underlying `Blob`.

**Returns:** Newly minted `blob:` Object URL string (or `""` on no-op ports).

**`revoke_object_url`** (method)

```python
def revoke_object_url(self, url: str) -> None
```

Release a previously created `blob:` Object URL.

**Args:**

- `url`: Object URL string previously returned by `create_object_url`.

### BoundingClientRect

```python
class BoundingClientRect(TypedDict)
```

Key: `webcompy.ports._dom:BoundingClientRect` · Exports: `from webcompy.elements import BoundingClientRect`, `from webcompy.ports import BoundingClientRect`

Viewport-relative bounding rectangle coordinates returned by layout measurement.

### BrokeredWorkerConnection

```python
class BrokeredWorkerConnection(WorkerConnection):
    def __init__(
        self,
        port: Any,
        *,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None
```

Key: `webcompy.ports._remote._worker:BrokeredWorkerConnection` · Exports: `from webcompy.ports._remote import BrokeredWorkerConnection`

Brokered `WorkerConnection` over a transferred peer `MessagePort`.

**Args:**

- `port`: Transferred browser `MessagePort` returned by `wc_peer_ready`.
- `lease_id`: Optional dedicated lease identifier released on close.
- `release_cb`: Callback notifying the broker when `lease_id` closes.
- `js_mod`: Optional JS global namespace override.
- `to_js`: Optional `to_js` conversion helper override.
- `create_proxy`: Optional `create_proxy` callable override.

#### Members

**`close`** (async_method)

```python
async def close(self) -> None
```

Close the peer `MessagePort` and release any dedicated broker lease.

**`on_error`** (method)

```python
def on_error(self, callback: Callable[[Exception], None]) -> None
```

Register the error callback and flush buffered errors.

**Args:**

- `callback`: Callable receiving connection errors.

**`on_message`** (method)

```python
def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None
```

Register the inbound frame callback and flush buffered messages.

**Args:**

- `callback`: Callable receiving `(payload, buffers)` tuples.

**`ready`** (property)

```python
@property
def ready(self) -> bool
```

Whether the brokered peer channel is open and ready.

**`send`** (method)

```python
def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None
```

Send an RPC frame and transferable binary buffers directly over the peer port.

**Args:**

- `payload`: Encoded JSON frame payload.
- `buffers`: Binary byte segments transferred zero-copy.

**Raises:**

- `WebComPyException`: If the peer connection is closed or not ready.

**`wait_ready`** (async_method)

```python
async def wait_ready(self) -> None
```

Await the initial `__webcompy_ready__` handshake on the peer port.

**Raises:**

- `BaseException`: Propagates transport errors or task cancellation after cleaning up local port handles and dedicated leases.

### BrokeredWorkerPort

```python
class BrokeredWorkerPort(WorkerPort):
    def __init__(
        self,
        transport: RemoteTransport,
        *,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None
```

Key: `webcompy.ports._remote._worker:BrokeredWorkerPort` · Exports: `from webcompy.ports._remote import BrokeredWorkerPort`

`WorkerPort` brokering worker channels via `wc_peer_*` envelopes.

Intended for `WorkerAppRenderContext` inside an App Worker or CPython in-memory test harness, allowing components using `use_worker()` to share workers directly over transferred `MessagePort` links without proxying RPC payloads through the main thread.

**Args:**

- `transport`: `RemoteTransport` carrying `wc_peer_*` control frames.
- `js_mod`: Optional JS module override passed to `BrokeredWorkerConnection`.
- `to_js`: Optional `to_js` helper override.
- `create_proxy`: Optional `create_proxy` callable override.

#### Members

**`close_sync`** (method)

```python
def close_sync(self) -> None
```

Detach transport listeners and cancel any pending peer requests.

**`spawn`** (async_method)

```python
async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection
```

Request a pooled peer channel to `worker` via the host broker.

**Args:**

- `worker`: Worker descriptor identifying target identity and config.

**Returns:** Connected `WorkerConnection` directly linked to `worker`.

### ByteFetchStream

```python
class ByteFetchStream(ABC):
    def __init__(self, status_code: int, headers: dict[str, str], ok: bool) -> None
```

Key: `webcompy.ports._fetch:ByteFetchStream` · Exports: `from webcompy.ports import ByteFetchStream`

A binary streaming HTTP response.

Metadata (`status_code`, `headers`, `ok`) is available immediately after the request is opened, without consuming the response body. Iteration yields raw `bytes` chunks without UTF-8 decoding. `close()` and `aclose()` abort the underlying request, are idempotent, and finish in-flight iteration without yielding further chunks.

**Args:**

- `status_code`: HTTP status code of the streamed response.
- `headers`: Response headers.
- `ok`: Whether the response status code indicates success.

**Attributes:**

- `status_code`: HTTP status code of the streamed response.
- `headers`: Response headers.
- `ok`: Whether the response status code indicates success.

#### Members

**`aclose`** (async_method)

```python
async def aclose(self) -> None
```

Asynchronous counterpart of `close()`.

**`close`** (method)

```python
def close(self) -> None
```

Abort the underlying request and mark the stream closed.

### COOKIE_PORT_KEY

```python
COOKIE_PORT_KEY: InjectKey[CookiePort] = InjectKey('webcompy-port-cookie')
```

Key: `webcompy.ports._keys:COOKIE_PORT_KEY` · Exports: `from webcompy.ports import COOKIE_PORT_KEY`

Injection key for the `CookiePort` implementation.

### CookiePort

```python
class CookiePort(ABC)
```

Key: `webcompy.ports._cookie:CookiePort` · Exports: `from webcompy.ports import CookiePort`

Cookie read/write surface.

Browser implementations serialize to and parse from `document.cookie`; server implementations may operate on plain stores.

#### Members

**`delete`** (method)

```python
def delete(self, name: str, path: str = '/') -> None
```

Delete a cookie by setting its `max-age` to 0.

**Args:**

- `name`: Cookie name.
- `path`: Path scope of the cookie to delete (must match `set`).

**`get`** (method)

```python
def get(self, name: str) -> str | None
```

Read a single cookie value by name.

**Args:**

- `name`: Cookie name.

**Returns:** Cookie value, or `None` if not set.

**`get_all`** (method)

```python
def get_all(self) -> dict[str, str]
```

Read all cookies as a dict.

**Returns:** Mapping of cookie names to values.

**`set`** (method)

```python
def set(
    self,
    name: str,
    value: str,
    *,
    max_age: int | None = None,
    expires: datetime | None = None,
    path: str = '/',
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    samesite: str | None = None,
) -> None
```

Set a cookie.

**Args:**

- `name`: Cookie name.
- `value`: Cookie value.
- `max_age`: Lifetime in seconds.
- `expires`: Absolute expiry timestamp (converted to a UTC date string).
- `path`: URL path scope (default `"/"`).
- `domain`: Domain scope for the cookie.
- `secure`: Restrict to HTTPS.
- `httponly`: Prevent JavaScript access via `document.cookie`.
- `samesite`: SameSite attribute (`"Strict"`, `"Lax"`, `"None"`).

### CUSTOM_ELEMENT_PORT_KEY

```python
CUSTOM_ELEMENT_PORT_KEY: InjectKey[CustomElementPort] = InjectKey('webcompy-port-custom-element')
```

Key: `webcompy.ports._keys:CUSTOM_ELEMENT_PORT_KEY` · Exports: `from webcompy.ports import CUSTOM_ELEMENT_PORT_KEY`

Injection key for the `CustomElementPort` implementation.

### CustomElementPort

```python
class CustomElementPort(ABC)
```

Key: `webcompy.ports._custom_element:CustomElementPort` · Exports: `from webcompy.ports import CustomElementPort`

Port for custom-element registration and per-node binding.

The browser implementation defines `HTMLElement` subclasses and forwards lifecycle and attribute reactions to the callables supplied at `bind()` time. Server and testing implementations no-op or record instead.

#### Members

**`bind`** (method)

```python
def bind(
    self,
    node: DOMNode,
    *,
    observed_attributes: tuple[str, ...],
    on_connected: Callable[[], None],
    on_disconnected: Callable[[], None],
    on_attribute_changed: Callable[[str, str | None], None],
) -> CustomElementBinding
```

Bind a node to custom-element reaction callbacks.

**Args:**

- `node`: DOM node to bind.
- `observed_attributes`: Attribute names whose changes are reported through `on_attribute_changed`.
- `on_connected`: Called when the node becomes connected.
- `on_disconnected`: Called when the node is disconnected.
- `on_attribute_changed`: Called with `(attribute_name, new_value)`; `new_value` is `None` when the attribute was removed.

**Returns:** A `CustomElementBinding` handle that releases the FFI proxies on `dispose()`.

**`ensure_defined`** (method)

```python
def ensure_defined(
    self,
    name: str,
    observed_attributes: tuple[str, ...],
    definition_key: str,
) -> None
```

Ensure `name` is defined in the document's custom-element registry.

**Args:**

- `name`: Custom element name to define.
- `observed_attributes`: Attribute names observed by the generated element class and forwarded to bound reactions.
- `definition_key`: Key identifying the WebComPy definition, used to detect incompatible redefinitions.

**`is_document_connected`** (method)

```python
def is_document_connected(self, node: DOMNode) -> bool
```

Return whether `node` is currently connected to a document.

**Args:**

- `node`: DOM node to inspect.

**Returns:** True if `node` is connected to a document, False otherwise.

### decode_patch_jsonl

```python
def decode_patch_jsonl(jsonl: str) -> list[list[Any]]
```

Key: `webcompy.ports._remote._protocol:decode_patch_jsonl` · Exports: `from webcompy.ports._remote import decode_patch_jsonl`

Parse and validate a JSONL patch payload into UI IR instruction lists.

**Args:**

- `jsonl`: Newline-delimited JSON string produced by `encode_patch_jsonl`.

**Returns:** Decoded list of validated instruction lists.

**Raises:**

- `ValueError`: If any line is invalid JSON, not a non-empty list, or uses an opcode outside `VALID_OPCODES`.

### DOM_PORT_KEY

```python
DOM_PORT_KEY: InjectKey[DOMPort] = InjectKey('webcompy-port-dom')
```

Key: `webcompy.ports._keys:DOM_PORT_KEY` · Exports: `from webcompy.ports import DOM_PORT_KEY`

Injection key for the `DOMPort` implementation.

### DOMEvent

```python
class DOMEvent(Protocol)
```

Key: `webcompy.ports._dom:DOMEvent` · Exports: `from webcompy.elements import DOMEvent`

Event abstraction mirroring the read-only surface of a native DOM event.

**Attributes:**

- `bubbles`: Whether the event bubbles up through the DOM tree.
- `cancelable`: Whether the event can be canceled via `preventDefault()`.
- `currentTarget`: Node whose listener is currently processing the event.
- `defaultPrevented`: Whether `preventDefault()` has already been called.
- `eventPhase`: Numeric phase the event flow is in (capturing, at target, or bubbling).
- `target`: Node the event was originally dispatched to, or `None`.
- `timeStamp`: Time (in milliseconds) at which the event was created.
- `type`: Event type name (e.g. `"click"`).

#### Members

**`bubbles`** (property)

```python
@property
def bubbles(self) -> bool
```

Whether the event bubbles up through the DOM tree.

**`cancelable`** (property)

```python
@property
def cancelable(self) -> bool
```

Whether the event can be canceled via `preventDefault()`.

**`currentTarget`** (property)

```python
@property
def currentTarget(self) -> DOMNode | None
```

Node whose listener is currently processing the event.

**`defaultPrevented`** (property)

```python
@property
def defaultPrevented(self) -> bool
```

Whether `preventDefault()` has already been called.

**`eventPhase`** (property)

```python
@property
def eventPhase(self) -> int
```

Numeric phase the event flow is in (capturing, at target, or bubbling).

**`preventDefault`** (method)

```python
def preventDefault(self) -> None
```

Cancel the event if it is cancelable.

**`stopPropagation`** (method)

```python
def stopPropagation(self) -> None
```

Prevent further propagation of the event in the DOM tree.

**`target`** (property)

```python
@property
def target(self) -> DOMNode | None
```

Node the event was originally dispatched to.

**`timeStamp`** (property)

```python
@property
def timeStamp(self) -> int
```

Time (in milliseconds) at which the event was created.

**`type`** (property)

```python
@property
def type(self) -> str
```

Event type name (e.g. `"click"`).

### DOMNode

```python
class DOMNode(Protocol)
```

Key: `webcompy.ports._dom:DOMNode` · Exports: `from webcompy.elements import DOMNode`, `from webcompy.ports import DOMNode`

Node abstraction mirroring the DOM interfaces the framework consumes.

**Attributes:**

- `__webcompy_node__`: Marker flag identifying nodes created by the virtual DOM layer.
- `__webcompy_prerendered_node__`: Marker flag identifying nodes adopted from pre-rendered (SSG/SSR) markup.

#### Members

**`addEventListener`** (method)

```python
def addEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Register an event listener on this node.

**Args:**

- `event_type`: Event type name (e.g. `"click"`).
- `handler`: Callback invoked when the event fires.
- `options_or_capture`: Listener options object or capture boolean (default `False`).

**`appendChild`** (method)

```python
def appendChild(self, child: DOMNode) -> None
```

Append `child` as the last child of this node.

**Args:**

- `child`: Node to append.

**`childNodes`** (property)

```python
@property
def childNodes(self) -> DOMNodeList
```

Live list of this node's child nodes.

**`dispatchEvent`** (method)

```python
def dispatchEvent(self, event: DOMEvent) -> bool
```

Dispatch an event on this node.

**Args:**

- `event`: Event to dispatch.

**Returns:** `False` if the event was canceled via `preventDefault()`.

**`getAttribute`** (method)

```python
def getAttribute(self, name: str) -> str | None
```

Return the value of an attribute.

**Args:**

- `name`: Attribute name.

**Returns:** The attribute value, or `None` if not present.

**`getAttributeNames`** (method)

```python
def getAttributeNames(self) -> list[str]
```

Return the names of all attributes on this node.

**Returns:** List of attribute names.

**`hasAttribute`** (method)

```python
def hasAttribute(self, name: str) -> bool
```

Return whether the attribute exists on this node.

**Args:**

- `name`: Attribute name.

**Returns:** `True` if the attribute is present.

**`insertBefore`** (method)

```python
def insertBefore(self, new_node: DOMNode, ref_node: DOMNode) -> None
```

Insert `new_node` immediately before `ref_node`.

**Args:**

- `new_node`: Node to insert.
- `ref_node`: Reference node the new node is inserted before.

**`nodeName`** (property)

```python
@property
def nodeName(self) -> str
```

Name of this node (e.g. the tag name of an element).

**`nodeType`** (property)

```python
@property
def nodeType(self) -> int
```

Numeric node type constant of this node.

**`parentNode`** (property)

```python
@property
def parentNode(self) -> DOMNode | None
```

Parent node of this node, or `None` if it has no parent.

**`remove`** (method)

```python
def remove(self) -> None
```

Remove this node from its parent.

**`removeAttribute`** (method)

```python
def removeAttribute(self, name: str) -> None
```

Remove an attribute from this node.

**Args:**

- `name`: Attribute name.

**`removeChild`** (method)

```python
def removeChild(self, child: DOMNode) -> None
```

Remove `child` from this node's children.

**Args:**

- `child`: Child node to remove.

**`removeEventListener`** (method)

```python
def removeEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Remove a previously registered event listener.

**Args:**

- `event_type`: Event type name the listener was registered for.
- `handler`: The callback to remove.
- `options_or_capture`: Listener options object or capture boolean used at registration.

**`replaceChild`** (method)

```python
def replaceChild(self, new_node: DOMNode, old_node: DOMNode) -> None
```

Replace `old_node` with `new_node`.

**Args:**

- `new_node`: Replacement node.
- `old_node`: Node being replaced.

**`setAttribute`** (method)

```python
def setAttribute(self, name: str, value: str | None) -> None
```

Set an attribute on this node (`None` removes it).

**Args:**

- `name`: Attribute name.
- `value`: Attribute value, or `None` to remove the attribute.

**`textContent`** (property)

```python
@property
def textContent(self) -> str | None
```

Text content of this node and its descendants.

### DOMNodeList

```python
class DOMNodeList:
    def __init__(self, nodes: list[DOMNode]) -> None
```

Key: `webcompy.ports._dom:DOMNodeList` · Exports: `from webcompy.ports import DOMNodeList`

Immutable sequence wrapper over child DOM nodes.

**Args:**

- `nodes`: The child nodes, in document order.

**Attributes:**

- `length`: Number of nodes in the list.

#### Members

**`length`** (property)

```python
@property
def length(self) -> int
```

Number of nodes in the list.

### DOMPort

```python
class DOMPort(ABC)
```

Key: `webcompy.ports._dom:DOMPort` · Exports: `from webcompy.ports import DOMPort`

DOM element construction and document-query surface.

Implementations create real or virtual DOM nodes: the browser port returns live PyScript element proxies, the server port builds virtual DOM trees.

#### Members

**`add_document_event_listener`** (method)

```python
def add_document_event_listener(
    self,
    event_type: str,
    handler: Any,
    *,
    capture: bool = False,
) -> Callable[[], None]
```

Register a document-level event listener via `document.addEventListener`.

**Args:**

- `event_type`: Event name (e.g. `"click"`, `"keydown"`).
- `handler`: Callback invoked when the event fires.
- `capture`: Register the listener for the capture phase instead of bubbling; capture listeners run before the target's own handlers and observe clicks stopped during bubbling.

**Returns:** A cleanup function; call it to remove the listener.

**`create_comment`** (method)

```python
def create_comment(self, data: str) -> DOMNode
```

Create a comment node.

**Args:**

- `data`: Comment data. Callers must supply comment-safe data (no `--` sequence).

**Returns:** A new comment node.

**`create_element`** (method)

```python
def create_element(self, tag: str) -> DOMNode
```

Create an HTML element.

**Args:**

- `tag`: HTML tag name (e.g. `"div"`, `"span"`, `"p"`).

**Returns:** A new DOM element.

**`create_event`** (method)

```python
def create_event(
    self,
    event_type: str,
    *,
    bubbles: bool = False,
    cancelable: bool = False,
) -> DOMEvent
```

Create a DOM event object.

**Args:**

- `event_type`: Event type string (e.g. `"click"`, `"submit"`).
- `bubbles`: Whether the event bubbles up through the DOM.
- `cancelable`: Whether the event can be canceled via `preventDefault()`.

**Returns:** A new DOM event object.

**`create_text_node`** (method)

```python
def create_text_node(self, text: str) -> DOMNode
```

Create a text node.

**Args:**

- `text`: Text content for the node.

**Returns:** A new text node.

**`get_element_by_id`** (method)

```python
def get_element_by_id(self, element_id: str) -> DOMNode | None
```

Retrieve an element by its `id` attribute.

**Args:**

- `element_id`: The element's `id` value.

**Returns:** The matching element, or `None` if not found.

**`query_bounding_client_rect`** (async_method)

```python
async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect
```

Return the bounding rectangle of `node` in viewport pixel coordinates.

**Args:**

- `node`: Mounted DOM node to measure.

**Returns:** `BoundingClientRect` dictionary containing float pixel metrics.

**`query_selector`** (method)

```python
def query_selector(self, selector: str) -> DOMNode | None
```

Query the document for the first element matching a CSS selector.

**Args:**

- `selector`: CSS selector string.

**Returns:** The first matching element, or `None` if none found.

**`query_selector_all`** (method)

```python
def query_selector_all(self, selector: str, *, root: DOMNode | None = None) -> list[DOMNode]
```

Query for all elements matching a CSS selector.

**Args:**

- `selector`: CSS selector string.
- `root`: Optional subtree root to scope the query to. When `None`, the document root is searched.

**Returns:** Matching element nodes in document order.

**`set_title`** (method)

```python
def set_title(self, title: str) -> None
```

Set the document title (`document.title`).

**Args:**

- `title`: New document title.

### DOWNLOAD_PORT_KEY

```python
DOWNLOAD_PORT_KEY: InjectKey[DownloadPort] = InjectKey('webcompy-port-download')
```

Key: `webcompy.ports._keys:DOWNLOAD_PORT_KEY` · Exports: `from webcompy.ports import DOWNLOAD_PORT_KEY`

Injection key for the `DownloadPort` implementation.

### DownloadPort

```python
class DownloadPort(ABC)
```

Key: `webcompy.ports._download:DownloadPort` · Exports: `from webcompy.ports import DownloadPort`

Port abstracting browser-safe client-side file downloads.

Implementations trigger a user download for binary or text payloads while managing Object URL cleanup safely across browsers. Server implementations set `noop = True` and perform no I/O.

**Attributes:**

- `noop`: `True` on server/no-op ports so callers degrade cleanly during SSR and SSG.

#### Members

**`trigger_download`** (method)

```python
def trigger_download(
    self,
    data: bytes | bytearray | memoryview | str,
    filename: str,
    mime_type: str = 'application/octet-stream',
) -> None
```

Trigger a client-side file download.

**Args:**

- `data`: Binary buffer or text payload (encoded as UTF-8 when `str`).
- `filename`: Suggested filename presented to the user.
- `mime_type`: MIME media type assigned to the downloaded file.

### encode_patch_jsonl

```python
def encode_patch_jsonl(ops: Sequence[Sequence[Any]]) -> str
```

Key: `webcompy.ports._remote._protocol:encode_patch_jsonl` · Exports: `from webcompy.ports._remote import encode_patch_jsonl`

Serialize a sequence of UI IR operations into validated JSONL lines.

**Args:**

- `ops`: Sequence of instruction lists beginning with a valid opcode.

**Returns:** Newline-delimited JSON string of validated instructions.

**Raises:**

- `ValueError`: If an operation is empty or carries an opcode outside `VALID_OPCODES`.

### EVENT_FLAG_AT_TARGET_ONLY

```python
EVENT_FLAG_AT_TARGET_ONLY: Final[int] = 8
```

Key: `webcompy.ports._remote._protocol:EVENT_FLAG_AT_TARGET_ONLY` · Exports: `from webcompy.ports._remote import EVENT_FLAG_AT_TARGET_ONLY`

Listener bitflag ignoring bubbled events where `event.target !== currentTarget`.

### EVENT_FLAG_CAPTURE

```python
EVENT_FLAG_CAPTURE: Final[int] = 4
```

Key: `webcompy.ports._remote._protocol:EVENT_FLAG_CAPTURE` · Exports: `from webcompy.ports._remote import EVENT_FLAG_CAPTURE`

Listener bitflag requesting capture-phase DOM event registration.

### EVENT_FLAG_PREVENT_DEFAULT

```python
EVENT_FLAG_PREVENT_DEFAULT: Final[int] = 1
```

Key: `webcompy.ports._remote._protocol:EVENT_FLAG_PREVENT_DEFAULT` · Exports: `from webcompy.ports._remote import EVENT_FLAG_PREVENT_DEFAULT`

Listener bitflag requesting synchronous `event.preventDefault()` on the host.

### EVENT_FLAG_STOP_PROPAGATION

```python
EVENT_FLAG_STOP_PROPAGATION: Final[int] = 2
```

Key: `webcompy.ports._remote._protocol:EVENT_FLAG_STOP_PROPAGATION` · Exports: `from webcompy.ports._remote import EVENT_FLAG_STOP_PROPAGATION`

Listener bitflag requesting synchronous `event.stopPropagation()` on the host.

### EVENT_SOURCE_PORT_KEY

```python
EVENT_SOURCE_PORT_KEY: InjectKey[EventSourcePort] = InjectKey('webcompy-port-event-source')
```

Key: `webcompy.ports._keys:EVENT_SOURCE_PORT_KEY` · Exports: `from webcompy.ports import EVENT_SOURCE_PORT_KEY`

Injection key for the `EventSourcePort` implementation.

### EventSourcePort

```python
class EventSourcePort(ABC)
```

Key: `webcompy.ports._event_source:EventSourcePort` · Exports: `from webcompy.ports import EventSourcePort`

Port for Server-Sent Events connections (callback surface).

Implementations open a connection for the given URL and event types and deliver lifecycle transitions and received events to the supplied callbacks. The returned cleanup callable closes the connection. The port has no component knowledge; all subscriber fan-out is owned by the caller.

#### Members

**`open`** (method)

```python
def open(
    self,
    url: str,
    *,
    events: tuple[str, ...],
    on_open: Callable[[], None],
    on_message: Callable[[str, str, str], None],
    on_error: Callable[[], None],
    on_close: Callable[[], None],
) -> Callable[[], None]
```

Open an SSE connection for `url` and the named `events`.

**Args:**

- `url`: SSE endpoint URL to connect to.
- `events`: Named event types delivered through `on_message`.
- `on_open`: Called when the connection is established.
- `on_message`: Called with `(event_type, data, last_event_id)` for each received event.
- `on_error`: Called when a connection-level error occurs.
- `on_close`: Called when the connection closes.

**Returns:** A cleanup callable closing the underlying connection.

### FETCH_MIDDLEWARE_KEY

```python
FETCH_MIDDLEWARE_KEY: InjectKey[FetchMiddlewareRegistry] = InjectKey('webcompy-fetch-middleware')
```

Key: `webcompy.ports._keys:FETCH_MIDDLEWARE_KEY` · Exports: `from webcompy.ports import FETCH_MIDDLEWARE_KEY`

Injection key for the per-context `FetchMiddlewareRegistry`.

### FETCH_PORT_KEY

```python
FETCH_PORT_KEY: InjectKey[FetchPort] = InjectKey('webcompy-port-fetch')
```

Key: `webcompy.ports._keys:FETCH_PORT_KEY` · Exports: `from webcompy.ports import FETCH_PORT_KEY`

Injection key for the `FetchPort` implementation.

### FetchMiddleware

```python
FetchMiddleware: TypeAlias = ...
```

Key: `webcompy.ports._middleware:FetchMiddleware` · Exports: `from webcompy.ports import FetchMiddleware`

Async callable that wraps one fetch or streaming HTTP request.

Receives the mutable request view and a `next` handle whose synthetic `response` short-circuits the inner port. Middleware at index `0` runs outermost.

### FetchMiddlewareRegistry

```python
class FetchMiddlewareRegistry:
    def __init__(self) -> None
```

Key: `webcompy.ports._middleware:FetchMiddlewareRegistry` · Exports: `from webcompy.ports import FetchMiddlewareRegistry`

Ordered, additively mutated collection of fetch middlewares.

One instance is provided per render context under `FETCH_MIDDLEWARE_KEY`. `use` appends a middleware and advances `generation` so an installed chain wrapper can rebuild its cached sub-chains lazily on the next request.

#### Members

**`generation`** (property)

```python
@property
def generation(self) -> int
```

Counter advanced on every registration.

**Returns:** Current generation value.

**`middlewares`** (property)

```python
@property
def middlewares(self) -> tuple[FetchMiddleware, ...]
```

Snapshot of registered middlewares in registration order.

**Returns:** Middlewares ordered so index `0` is the outermost layer.

**`use`** (method)

```python
def use(self, middleware: FetchMiddleware) -> None
```

Append *middleware* to the registry and advance `generation`.

**Args:**

- `middleware`: Async callable invoked with the request view and a `next` callable.

### FetchNext

```python
class FetchNext(Protocol)
```

Key: `webcompy.ports._middleware:FetchNext` · Exports: `from webcompy.ports import FetchNext`

Invokes the next middleware layer or the terminal dispatch.

Calling with only `request` proceeds normally. Supplying `response` short-circuits every remaining layer and the inner port: the supplied object becomes the result of the operation without any network access. On the streaming path the supplied object is a `FetchStream` or `ByteFetchStream` whose metadata is already committed.

### FetchPort

```python
class FetchPort(ABC)
```

Key: `webcompy.ports._fetch:FetchPort` · Exports: `from webcompy.ports import FetchPort`

HTTP client surface for buffered and streaming requests.

Implementations perform real network requests (browser `fetch`) or go through an in-process transport (server-side ASGI self-fetch).

#### Members

**`fetch`** (async_method)

```python
async def fetch(
    self,
    url: str,
    *,
    method: str = 'GET',
    headers: dict[str, str] | None = None,
    body: str | bytes | None = None,
) -> Response
```

Perform an HTTP request.

**Args:**

- `url`: Target URL.
- `method`: HTTP method (default `"GET"`).
- `headers`: Optional request headers.
- `body`: Optional request body as text or bytes.

**Returns:** A `Response` object with text, headers, and status.

**`is_self_site_url`** (method)

```python
def is_self_site_url(self, url: str) -> bool
```

Return whether *url* is a self-site URL (relative to the same application).

**Args:**

- `url`: URL to classify.

**Returns:** True if `url` is a self-site URL, False otherwise.

**`stream`** (async_method)

```python
async def stream(
    self,
    url: str,
    *,
    method: str = 'GET',
    headers: dict[str, str] | None = None,
    body: str | bytes | None = None,
) -> FetchStream
```

Open a streaming HTTP request.

**Args:**

- `url`: Target URL.
- `method`: HTTP method (default `"GET"`).
- `headers`: Optional request headers.
- `body`: Optional request body as text or bytes.

**Returns:** A `FetchStream` with response metadata and an async iterator of body text chunks.

**`stream_bytes`** (async_method)

```python
async def stream_bytes(
    self,
    url: str,
    *,
    method: str = 'GET',
    headers: dict[str, str] | None = None,
    body: str | bytes | None = None,
) -> ByteFetchStream
```

Open a binary streaming HTTP request.

**Args:**

- `url`: Target URL.
- `method`: HTTP method (default `"GET"`).
- `headers`: Optional request headers.
- `body`: Optional request body as text or bytes.

**Returns:** A `ByteFetchStream` with response metadata and an async iterator of raw `bytes` chunks.

### FetchRequest

```python
class FetchRequest:
    url: str
    method: str
    headers: dict[str, str] | None
    body: str | bytes | None
```

Key: `webcompy.ports._middleware:FetchRequest` · Exports: `from webcompy.ports import FetchRequest`

Mutable view of an outgoing HTTP request handled by fetch middleware.

Middleware MAY mutate any field in place, or hand a replacement `FetchRequest` to `next`, before invoking the next layer.

**Args:**

- `url`: Target URL.
- `method`: HTTP method.
- `headers`: Mutable request headers, or `None`.
- `body`: Request body as text or bytes, or `None`.

**Attributes:**

- `url`: Target URL.
- `method`: HTTP method.
- `headers`: Mutable request headers, or `None`.
- `body`: Request body as text or bytes, or `None`.

### FetchStream

```python
class FetchStream(ABC):
    def __init__(self, status_code: int, headers: dict[str, str], ok: bool) -> None
```

Key: `webcompy.ports._fetch:FetchStream` · Exports: `from webcompy.ports import FetchStream`

A streaming HTTP response.

Metadata (`status_code`, `headers`, `ok`) is available immediately after the request is opened, without consuming the response body. Iteration yields text chunks whose concatenation equals the complete body text. `close()` and `aclose()` abort the underlying request, are idempotent, and finish in-flight iteration without yielding further chunks.

**Args:**

- `status_code`: HTTP status code of the streamed response.
- `headers`: Response headers.
- `ok`: Whether the response status code indicates success.

**Attributes:**

- `status_code`: HTTP status code of the streamed response.
- `headers`: Response headers.
- `ok`: Whether the response status code indicates success.

#### Members

**`aclose`** (async_method)

```python
async def aclose(self) -> None
```

Asynchronous counterpart of `close()`.

**`close`** (method)

```python
def close(self) -> None
```

Abort the underlying request and mark the stream closed.

### FFI_PORT_KEY

```python
FFI_PORT_KEY: InjectKey[FFIPort] = InjectKey('webcompy-port-ffi')
```

Key: `webcompy.ports._keys:FFI_PORT_KEY` · Exports: `from webcompy.ports import FFI_PORT_KEY`

Injection key for the `FFIPort` implementation.

### FFIPort

```python
class FFIPort(ABC)
```

Key: `webcompy.ports._ffi:FFIPort` · Exports: `from webcompy.ports import FFIPort`

FFI bridge between Python callables and JavaScript values.

Implementations wrap the runtime's FFI layer (Pyodide/PyScript FFI in the browser) for proxy creation, destruction, null checks, and ordinary object conversion.

#### Members

**`assign`** (method)

```python
def assign(self, target: Any, source: Any) -> None
```

Copy properties from `source` to `target`.

**Args:**

- `target`: Destination JavaScript object.
- `source`: Source JavaScript object whose properties are copied.

**`create_proxy`** (method)

```python
def create_proxy(self, obj: Any) -> Any
```

Wrap a Python callable for use in JavaScript.

**Args:**

- `obj`: Python callable (or any object) to proxy.

**Returns:** A JS-side proxy reference.

**`destroy_proxy`** (method)

```python
def destroy_proxy(self, proxy: Any) -> None
```

Release a proxy created by `create_proxy`.

**Args:**

- `proxy`: The proxy object returned by `create_proxy`.

**`is_none`** (method)

```python
def is_none(self, obj: Any) -> bool
```

Check whether a value represents JavaScript `null` or `undefined`.

**Args:**

- `obj`: Value to inspect.

**Returns:** `True` if the value is `None` (JS null/undefined).

**`to_js`** (method)

```python
def to_js(self, obj: Any) -> Any
```

Convert a Python dict to a plain JavaScript object.

**Args:**

- `obj`: Python dictionary to convert.

**Returns:** JavaScript object equivalent.

### FILE_PORT_KEY

```python
FILE_PORT_KEY: InjectKey[FilePort] = InjectKey('webcompy-port-file')
```

Key: `webcompy.ports._keys:FILE_PORT_KEY` · Exports: `from webcompy.ports import FILE_PORT_KEY`

Injection key for the `FilePort` implementation.

### FilePort

```python
class FilePort(ABC)
```

Key: `webcompy.ports._file:FilePort` · Exports: `from webcompy.ports import FilePort`

Port abstracting local file extraction from DOM `change` and `drop` events.

Implementations wrap browser `File` handles into `LocalFile` instances and inspect drag-event payload metadata. Server implementations set `noop = True` and return empty results.

**Attributes:**

- `noop`: `True` on server/no-op ports so callers degrade cleanly during SSR and SSG.

#### Members

**`extract_files`** (method)

```python
def extract_files(self, event: DOMEvent) -> list[LocalFile]
```

Extract local files attached to a DOM `change` or `drop` event.

**Args:**

- `event`: DOM event received from an `<input type="file">` or drop target.

**Returns:** List of wrapped `LocalFile` objects (empty if none are present).

**`has_file_payload`** (method)

```python
def has_file_payload(self, event: DOMEvent) -> bool
```

Return whether a DOM drag or input event carries or advertises files.

**Args:**

- `event`: DOM event to inspect.

**Returns:** `True` when the event carries or advertises files, otherwise `False`.

### HISTORY_PORT_KEY

```python
HISTORY_PORT_KEY: InjectKey[HistoryPort] = InjectKey('webcompy-port-history')
```

Key: `webcompy.ports._keys:HISTORY_PORT_KEY` · Exports: `from webcompy.ports import HISTORY_PORT_KEY`

Injection key for the `HistoryPort` implementation.

### HistoryPort

```python
class HistoryPort(SignalBase[str]):
    def __init__(self, initial_path: str, *, mode: Literal['hash', 'history']) -> None
```

Key: `webcompy.ports._history:HistoryPort` · Exports: `from webcompy.ports import HistoryPort`

Reactive view of the current route path with history integration.

Wraps a `SignalBase[str]` holding the current path and adds browser history support: push/replace operations, popstate reaction, navigation state, and scroll-management hooks. Browser implementations perform real `history` manipulation; the base class is a portable no-op used by server and testing runtimes.

**Args:**

- `initial_path`: Path value the signal starts with.
- `mode`: Routing mode (`"hash"` or `"history"`).

**Attributes:**

- `mode`: Configured routing mode (`"hash"` or `"history"`).
- `value`: Current path value (reactive).
- `state`: State dict associated with the current navigation, or `None`.

#### Members

**`current_search`** (method)

```python
def current_search(self) -> str
```

Return `window.location.search` (query string including `?`).

**Returns:** The current query string (`""` if none).

**`history_state`** (method)

```python
def history_state(self) -> object | None
```

Return `window.history.state`.

**Returns:** The state object associated with the current history entry, or `None`.

**`mode`** (property)

```python
@property
def mode(self) -> Literal['hash', 'history']
```

Configured routing mode (`"hash"` or `"history"`).

**`navigate`** (method)

```python
def navigate(self, path: str, state: dict[str, Any] | None = None) -> None
```

Update the signal value and optionally store route state.

**Args:**

- `path`: Target URL path.
- `state`: Optional state dict to store alongside the path.

**`push_url`** (method)

```python
def push_url(self, path: str, state: dict[str, Any] | None = None) -> None
```

Update the browser address bar via `history.pushState`.

**Args:**

- `path`: App-internal path (no mode prefix, no base_url).
- `state`: Optional history state dict.

**`refresh_from_window`** (method)

```python
def refresh_from_window(self) -> None
```

Re-read the current URL from `window.location` and update the signal value, triggering reactivity.

**`replace_url`** (method)

```python
def replace_url(self, path: str, state: dict[str, Any] | None = None) -> None
```

Update the browser address bar via `history.replaceState`.

**Args:**

- `path`: App-internal path (no mode prefix, no base_url).
- `state`: Optional history state dict.

**`set_navigation_callback`** (method)

```python
def set_navigation_callback(
    self,
    callback: Callable[[str, dict[str, Any] | None], None] | None,
) -> None
```

Set a callback invoked on popstate events instead of the default `_do_navigate()` path.

**Args:**

- `callback`: A callable receiving `(path, state)` when the browser popstate event fires, or `None` to clear.

**`set_scroll_manager`** (method)

```python
def set_scroll_manager(self, manager: ScrollManager | None) -> None
```

Register an object notified on push/pop navigation classification.

**Args:**

- `manager`: An object with `on_push(from_path, to_path)` and `on_pop(from_path, to_path)` methods, or `None` to clear.

**`state`** (property)

```python
@property
def state(self) -> dict[str, Any] | None
```

Return the current route state.

**Returns:** State dict associated with the current navigation, or `None`.

**`value`** (property)

```python
@property
def value(self) -> str
```

Current path value (reactive).

### HOST_PORT_KEY

```python
HOST_PORT_KEY: InjectKey[HostPort] = InjectKey('webcompy-port-host')
```

Key: `webcompy.ports._keys:HOST_PORT_KEY` · Exports: `from webcompy.ports import HOST_PORT_KEY`

Injection key for the `HostPort` implementation.

### HostPort

```python
class HostPort(ABC)
```

Key: `webcompy.ports._host:HostPort` · Exports: `from webcompy.ports import HostPort`

Host-level browser APIs (macrotask scheduling, window events, globals).

Browser implementations delegate to `window`; server implementations degrade to no-ops or inert getters so framework code can call the port unconditionally.

#### Members

**`add_window_event_listener`** (method)

```python
def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]
```

Register a window-level event listener via `window.addEventListener`.

**Args:**

- `event_type`: Event name (e.g. `"resize"`, `"scroll"`).
- `handler`: Callback invoked when the event fires.

**Returns:** A cleanup function; call it to remove the listener.

**`create_js_global_getter`** (method)

```python
def create_js_global_getter(
    self,
    name: str,
    *,
    wrapper: Callable[[Any | None], Any] | None = None,
    default: Any = None,
) -> Callable[[], Any]
```

Create a lazy getter for a JavaScript global.

**Args:**

- `name`: Name of the JavaScript global to look up.
- `wrapper`: Optional transformation applied to the resolved value. Always invoked — receives `None` when the global is missing.
- `default`: Fallback value used when the global is missing and no `wrapper` is provided.

**Returns:** A zero-argument callable that returns the resolved (and optionally wrapped) global, `default`, or `None`.

**`schedule_macro_task`** (method)

```python
def schedule_macro_task(self, callback: Callable[..., Any]) -> None
```

Defer a callback to the next macrotask (via `setTimeout(callback, 0)`).

**Args:**

- `callback`: Zero-argument callable to execute.

**`trigger_download`** (method)

```python
def trigger_download(
    self,
    data: bytes | memoryview,
    filename: str,
    mime_type: str = 'application/octet-stream',
) -> None
```

Trigger a browser file download for binary data.

**Args:**

- `data`: Raw binary file payload.
- `filename`: Suggested download filename passed to `<a download>`.
- `mime_type`: MIME type for the constructed download `Blob`.

### IMPERATIVE_METHODS

```python
IMPERATIVE_METHODS: Final[frozenset[str]] = frozenset({'focus', 'blur', 'click', 'scrollIntoView'})
```

Key: `webcompy.ports._remote._protocol:IMPERATIVE_METHODS` · Exports: `from webcompy.ports._remote import IMPERATIVE_METHODS`

Allowed imperative DOM element method names dispatched via `call` opcodes.

### INDEXED_DB_PORT_KEY

```python
INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort] = InjectKey('webcompy-port-indexed-db')
```

Key: `webcompy.ports._keys:INDEXED_DB_PORT_KEY` · Exports: `from webcompy.ports import INDEXED_DB_PORT_KEY`

Injection key for the `IndexedDBPort` implementation.

### IndexedDBPort

```python
class IndexedDBPort(ABC)
```

Key: `webcompy.ports._indexed_db:IndexedDBPort` · Exports: `from webcompy.ports import IndexedDBPort`

Port abstracting asynchronous binary key-value persistence via IndexedDB.

Implementations operate across browser main-thread, App Worker, Compute Worker, server (no-op), and test environments using raw binary buffers. Server implementations set `noop = True` so callers skip I/O cleanly.

**Attributes:**

- `noop`: `True` on server/no-op ports so callers skip IndexedDB I/O.

#### Members

**`clear`** (async_method)

```python
async def clear(self, prefix: str = '') -> None
```

Remove all keys matching `prefix`.

**Args:**

- `prefix`: Optional key prefix filter. Empty string clears all keys.

**`close`** (method)

```python
def close(self) -> None
```

Release any open database handle and FFI proxies held by this port.

**`delete`** (async_method)

```python
async def delete(self, key: str) -> None
```

Remove `key` from the store if present.

**Args:**

- `key`: Storage key name.

**`get`** (async_method)

```python
async def get(self, key: str) -> bytes | None
```

Read the raw binary payload stored under `key`.

**Args:**

- `key`: Storage key name.

**Returns:** Stored `bytes` payload, or `None` when `key` is absent or unavailable.

**`keys`** (async_method)

```python
async def keys(self, prefix: str = '') -> list[str]
```

List stored keys matching `prefix`.

**Args:**

- `prefix`: Optional key prefix filter. Empty string returns all keys.

**Returns:** List of matching key strings.

**`put`** (async_method)

```python
async def put(self, key: str, value: BufferLike) -> None
```

Persist a binary payload under `key`.

**Args:**

- `key`: Storage key name.
- `value`: Binary payload (`bytes`, `bytearray`, or `memoryview`).

**Raises:**

- `StorageQuotaError`: When the write exceeds storage quota.

### InMemoryRemoteTransport

```python
class InMemoryRemoteTransport:
    def __init__(self) -> None
```

Key: `webcompy.ports._remote._transport:InMemoryRemoteTransport` · Exports: `from webcompy.ports import InMemoryRemoteTransport`, `from webcompy.ports._remote import InMemoryRemoteTransport`

In-memory `RemoteTransport` for browserless CPython unit and integration tests.

Records outbound control envelopes in `sent_messages` and decodes any `patch` batches into `applied_ops`.

**Attributes:**

- `sent_messages`: Chronological list of control dicts posted by the worker side.
- `applied_ops`: Flattened list of validated UI IR opcode lists decoded from `patch` envelopes sent over this transport.
- `closed`: Whether `close` has been called.

#### Members

**`attach_worker_broker`** (method)

```python
def attach_worker_broker(
    self,
    worker_port: WorkerPort,
    *,
    app: Any = None,
) -> Callable[[], None]
```

Broker outbound `wc_peer_request` / `wc_peer_release` calls to `worker_port`.

**Args:**

- `worker_port`: Host `WorkerPort` (typically `InProcessWorkerPort`).
- `app`: Optional owning application whose `workers` registry resolves worker targets by name when explicit descriptors are omitted.

**Returns:** Cleanup callable cancelling pending broker tasks and detaching the hook.

**`close`** (method)

```python
def close(self) -> None
```

Close the in-memory transport and discard registered listeners.

**`deliver`** (method)

```python
def deliver(self, message: dict[str, Any], transferred: Any = None) -> None
```

Simulate the host renderer delivering a control message to the worker.

**Args:**

- `message`: Inbound host control envelope.
- `transferred`: Optional transferred endpoint or connection object.

**`on_control`** (method)

```python
def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]
```

Register a listener invoked when `deliver` feeds a host message.

**Args:**

- `callback`: Callable receiving `(message_dict, transferred)`.

**Returns:** Idempotent unsubscribe function removing `callback`.

**`on_send`** (method)

```python
def on_send(self, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]
```

Register a synchronous hook invoked whenever `send_control` is called.

**Args:**

- `callback`: Callable receiving each sent control message dictionary.

**Returns:** Idempotent unsubscribe function removing `callback`.

**`send_control`** (method)

```python
def send_control(
    self,
    message: dict[str, Any],
    *,
    transfer: Sequence[Any] | None = None,
) -> None
```

Record an outbound control envelope and decode any `patch` payload.

**Args:**

- `message`: Outbound control dictionary.
- `transfer`: Optional sequence of transferable objects recorded onto `sent_transfers`.

**Raises:**

- `WebComPyException`: If the transport has already been closed.

### InMemoryServerResourcePort

```python
class InMemoryServerResourcePort(ResourcePort):
    def __init__(self, resources: Mapping[str, bytes], allow_list: frozenset[str]) -> None
```

Key: `webcompy_server.ports._resource:InMemoryServerResourcePort` · Exports: `from webcompy_server import InMemoryServerResourcePort`, `from webcompy_server.ports import InMemoryServerResourcePort`

In-memory server resource port backed by embedded prebuild bytes.

Serves allow-listed resources with zero filesystem I/O while keeping recorded hydration resources strictly isolated per `.fresh()` clone.

**Args:**

- `resources`: Mapping from package-relative POSIX paths to raw bytes.
- `allow_list`: Set of allowed package-relative POSIX paths.

#### Members

**`fresh`** (method)

```python
def fresh(self) -> InMemoryServerResourcePort
```

Create a per-request clone sharing the immutable embedded bytes map.

**Returns:** New `InMemoryServerResourcePort` with empty per-request recordings.

**`get_recorded_resources`** (method)

```python
def get_recorded_resources(self) -> dict[str, bytes]
```

Return recorded resource contents for the current request context.

**Returns:** Mapping of loaded relative paths to raw byte contents.

**`load_bytes`** (async_method)

```python
async def load_bytes(self, path: str) -> bytes
```

Load an embedded binary resource from memory.

**Args:**

- `path`: Relative POSIX resource path.

**Returns:** Binary content of the resource.

**Raises:**

- `ResourceNotFoundError`: If the resource is missing or outside the allow-list.

**`load_text`** (async_method)

```python
async def load_text(self, path: str) -> str
```

Load an embedded UTF-8 text resource from memory.

**Args:**

- `path`: Relative POSIX resource path.

**Returns:** Decoded UTF-8 text content of the resource.

**Raises:**

- `ResourceNotFoundError`: If the resource is missing, not UTF-8, or outside the allow-list.

### make_clipboard_write_message

```python
def make_clipboard_write_message(req_id: int, text: str) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_clipboard_write_message` · Exports: `from webcompy.ports._remote import make_clipboard_write_message`

Build a `clipboard_write` control message requesting `navigator.clipboard.writeText`.

**Args:**

- `req_id`: Worker-allocated integer correlation identifier matched in `clipboard_ack`.
- `text`: Text string to copy to the system clipboard.

**Returns:** Dictionary representing the outbound `clipboard_write` envelope.

### make_download_message

```python
def make_download_message(filename: str, mime_type: str, buffer: Any) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_download_message` · Exports: `from webcompy.ports._remote import make_download_message`

Build a `download` control message triggering a file download on the host.

**Args:**

- `filename`: Suggested download filename passed to `<a download>`.
- `mime_type`: MIME type for the constructed `Blob`.
- `buffer`: Binary payload or transferable `ArrayBuffer` backing the download.

**Returns:** Dictionary representing the outbound `download` envelope.

### make_patch_message

```python
def make_patch_message(batch_id: int, ops: Sequence[Sequence[Any]]) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_patch_message` · Exports: `from webcompy.ports._remote import make_patch_message`

Wrap encoded UI IR operations in a `patch` control envelope.

**Args:**

- `batch_id`: Monotonically increasing batch identifier.
- `ops`: Sequence of UI IR instruction lists to encode.

**Returns:** Dictionary representing the outbound `patch` envelope.

### make_q_rect_message

```python
def make_q_rect_message(req_id: int, nid: str) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_q_rect_message` · Exports: `from webcompy.ports._remote import make_q_rect_message`

Build a `q_rect` control message querying host `getBoundingClientRect()`.

**Args:**

- `req_id`: Worker-allocated integer request identifier echoed in `q_rect_res`.
- `nid`: Target DOM node identifier on the host renderer.

**Returns:** Dictionary representing the outbound `q_rect` envelope.

### make_q_style_message

```python
def make_q_style_message(req_id: int, nid: str) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_q_style_message` · Exports: `from webcompy.ports._remote import make_q_style_message`

Build a `q_style` control message inspecting host computed transition styles.

**Args:**

- `req_id`: Worker-allocated integer request identifier echoed in `q_style_res`.
- `nid`: Target DOM node identifier on the host renderer.

**Returns:** Dictionary representing the outbound `q_style` envelope.

### make_raf2_message

```python
def make_raf2_message(req_id: int) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_raf2_message` · Exports: `from webcompy.ports._remote import make_raf2_message`

Build a `raf2` control message requesting a main-thread double-rAF tick.

**Args:**

- `req_id`: Worker-allocated integer request identifier echoed in `raf2_done`.

**Returns:** Dictionary representing the outbound `raf2` envelope.

### make_storage_listen_message

```python
def make_storage_listen_message(enabled: bool) -> dict[str, Any]
```

Key: `webcompy.ports._remote._protocol:make_storage_listen_message` · Exports: `from webcompy.ports._remote import make_storage_listen_message`

Build a `storage_listen` control message toggling cross-tab storage forwarding.

**Args:**

- `enabled`: `True` to attach the host `storage` listener, `False` to detach it when no worker subscribers remain.

**Returns:** Dictionary representing the outbound `storage_listen` envelope.

### MARKDOWN_PORT_KEY

```python
MARKDOWN_PORT_KEY: InjectKey[MarkdownPort] = InjectKey('webcompy-port-markdown')
```

Key: `webcompy.ports._keys:MARKDOWN_PORT_KEY` · Exports: `from webcompy.ports import MARKDOWN_PORT_KEY`, `from webcompy.template import MARKDOWN_PORT_KEY`

Injection key for the `MarkdownPort` implementation.

### MarkdownPort

```python
class MarkdownPort(ABC)
```

Key: `webcompy.ports._markdown:MarkdownPort` · Exports: `from webcompy.ports import MarkdownPort`

Markdown rendering surface.

Implementations convert Markdown source text into HTML exactly once per call; cacheable results are layered by the callers.

#### Members

**`render`** (method)

```python
def render(self, source: str) -> str
```

Render Markdown source text to HTML.

**Args:**

- `source`: Markdown source text.

**Returns:** The rendered HTML.

### MEDIA_QUERY_PORT_KEY

```python
MEDIA_QUERY_PORT_KEY: InjectKey[MediaQueryPort] = InjectKey('webcompy-port-media-query')
```

Key: `webcompy.ports._keys:MEDIA_QUERY_PORT_KEY` · Exports: `from webcompy.ports import MEDIA_QUERY_PORT_KEY`

Injection key for the `MediaQueryPort` implementation.

### MediaQueryPort

```python
class MediaQueryPort(ABC)
```

Key: `webcompy.ports._media_query:MediaQueryPort` · Exports: `from webcompy.ports import MediaQueryPort`

User-preference media queries (dark color scheme and reduced motion).

#### Members

**`prefers_dark`** (method)

```python
def prefers_dark(self) -> bool
```

Return whether the user prefers a dark color scheme.

**`prefers_reduced_motion`** (method)

```python
def prefers_reduced_motion(self) -> bool
```

Return whether the user prefers reduced motion.

### MessagePortRemoteTransport

```python
class MessagePortRemoteTransport:
    def __init__(
        self,
        port: Any,
        *,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None
```

Key: `webcompy.ports._remote._transport:MessagePortRemoteTransport` · Exports: `from webcompy.ports._remote import MessagePortRemoteTransport`

Pyodide worker `RemoteTransport` backed by a browser `MessagePort`.

**Args:**

- `port`: Browser `MessagePort` received during worker bootstrap.
- `js_mod`: Optional `js` module override for testing or custom FFI wiring.
- `to_js`: Optional Pyodide `to_js` callable override.
- `create_proxy`: Optional Pyodide `create_proxy` callable override.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Detach message handlers, destroy JS proxies, and close the port.

**`on_control`** (method)

```python
def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]
```

Register an inbound control message listener on the port.

**Args:**

- `callback`: Callable receiving `(message_dict, transferred)`.

**Returns:** Idempotent unsubscribe function removing `callback`.

**`send_control`** (method)

```python
def send_control(
    self,
    message: dict[str, Any],
    *,
    transfer: Sequence[Any] | None = None,
) -> None
```

Serialize `message` to JS and post it over the underlying `MessagePort`.

**Args:**

- `message`: Outbound control dictionary.
- `transfer`: Optional sequence of transferable objects (such as `ArrayBuffer`) passed as the second `postMessage` argument.

**Raises:**

- `WebComPyException`: If the transport has already been closed.

### op_ce_bind

```python
def op_ce_bind(
    node_id: str,
    binding_id: int,
    observed_attributes: Sequence[str] = (),
) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_ce_bind` · Exports: `from webcompy.ports._remote import op_ce_bind`

Build a `ce_bind` opcode attaching lifecycle/attribute observers to a host element.

**Args:**

- `node_id`: Target shadow element identifier.
- `binding_id`: Worker-allocated integer binding correlation identifier.
- `observed_attributes`: Observed HTML attribute names for `ce_ev` filtering.

**Returns:** Encoded `ce_bind` opcode list.

### op_ce_define

```python
def op_ce_define(name: str, observed_attributes: Sequence[str] = ()) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_ce_define` · Exports: `from webcompy.ports._remote import op_ce_define`

Build a `ce_def` opcode defining a Light DOM custom element without `eval()`.

**Args:**

- `name`: Hyphenated custom element tag name.
- `observed_attributes`: Attribute names observed on instances.

**Returns:** Encoded `ce_def` opcode list.

### op_ce_unbind

```python
def op_ce_unbind(node_id: str, binding_id: int) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_ce_unbind` · Exports: `from webcompy.ports._remote import op_ce_unbind`

Build a `ce_unbind` opcode detaching lifecycle observers for `binding_id`.

**Args:**

- `node_id`: Target shadow element identifier.
- `binding_id`: Binding correlation identifier passed to `op_ce_bind`.

**Returns:** Encoded `ce_unbind` opcode list.

### op_cookie_set

```python
def op_cookie_set(cookie_string: str) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_cookie_set` · Exports: `from webcompy.ports._remote import op_cookie_set`

Build a `ck` opcode assigning a serialized cookie string on `document.cookie`.

**Args:**

- `cookie_string`: Formatted `name=value; ...` cookie assignment string.

**Returns:** Encoded `ck` opcode list.

### op_scroll_mode

```python
def op_scroll_mode(mode: str) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_scroll_mode` · Exports: `from webcompy.ports._remote import op_scroll_mode`

Build a `scroll_mode` opcode setting `history.scrollRestoration`.

**Args:**

- `mode`: Scroll restoration mode (only `"manual"` is supported).

**Returns:** Encoded `scroll_mode` opcode list.

**Raises:**

- `ValueError`: If `mode` is not `"manual"`.

### op_scroll_to

```python
def op_scroll_to(x: int, y: int, max_attempts: int, nav_seq: int) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_scroll_to` · Exports: `from webcompy.ports._remote import op_scroll_to`

Build a `scroll_to` opcode scheduling bounded macro-task window scrolling.

**Args:**

- `x`: Horizontal target scroll offset in pixels.
- `y`: Vertical target scroll offset in pixels.
- `max_attempts`: Maximum bounded retry attempts when document height is growing.
- `nav_seq`: Monotonic navigation sequence counter superseding stale retries.

**Returns:** Encoded `scroll_to` opcode list.

### op_storage_remove

```python
def op_storage_remove(area: str, key: str) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_storage_remove` · Exports: `from webcompy.ports._remote import op_storage_remove`

Build an `st_rm` opcode deleting a key from Web Storage.

**Args:**

- `area`: Storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**Returns:** Encoded `st_rm` opcode list.

**Raises:**

- `ValueError`: If `area` is neither `"local"` nor `"session"`.

### op_storage_set

```python
def op_storage_set(area: str, key: str, value: str) -> list[Any]
```

Key: `webcompy.ports._remote._protocol:op_storage_set` · Exports: `from webcompy.ports._remote import op_storage_set`

Build an `st_set` opcode persisting a key/value pair in Web Storage.

**Args:**

- `area`: Storage area (`"local"` or `"session"`).
- `key`: Storage key name.
- `value`: Serialized string value.

**Returns:** Encoded `st_set` opcode list.

**Raises:**

- `ValueError`: If `area` is neither `"local"` nor `"session"`.

### parse_dom_error

```python
def parse_dom_error(payload: Mapping[str, Any]) -> RemoteDOMError
```

Key: `webcompy.ports._remote._protocol:parse_dom_error` · Exports: `from webcompy.ports._remote import parse_dom_error`

Convert an inbound `dom_err` control payload into `RemoteDOMError`.

**Args:**

- `payload`: Inbound `dom_err` mapping delivered by the host transport.

**Returns:** Parsed `RemoteDOMError` instance.

### parse_selector

```python
def parse_selector(selector: str) -> list[_SelectorChain]
```

Key: `webcompy.ports._remote._selector:parse_selector` · Exports: `from webcompy.ports._remote import parse_selector`

Parse `selector` into structured comma-separated selector chains.

**Args:**

- `selector`: CSS selector text supporting `*`, tag names, `#id`, `.class`, `[attr]`, `[attr="val"]`, compounds, descendant (` `) and child (`>`) combinators, and `,` groups.

**Returns:** List of parsed `_SelectorChain` objects in source order.

**Raises:**

- `ValueError`: If `selector` is empty or uses unsupported syntax.

### PeerChannelRequest

```python
class PeerChannelRequest:
    req_id: int
    target: str
    shared: bool = True
    script: str | None = None
    entrypoint: str = ''
    config: Mapping[str, Any] | None = None
    inherit_config: bool = True
```

Key: `webcompy.ports._worker:PeerChannelRequest` · Exports: `from webcompy.ports import PeerChannelRequest`

Transport-level descriptor for a peer-to-peer worker channel request.

Emitted by a worker control bridge when requesting a direct peer channel to another worker so port layers remain decoupled from worker declarations.

**Attributes:**

- `req_id`: Correlation identifier assigned by the requesting worker.
- `target`: Logical unique name of the destination worker.
- `shared`: Whether to share a pooled target instance (`True`) or allocate an isolated dedicated target instance (`False`).
- `script`: Optional explicit target worker script URL.
- `entrypoint`: Optional dotted entrypoint specification for the target.
- `config`: Optional PyScript worker configuration mapping.
- `inherit_config`: Whether inherited host/metadata configuration applies when spawning the target worker.

### PROTOCOL_VERSION

```python
PROTOCOL_VERSION: Final[int] = 1
```

Key: `webcompy.ports._remote._protocol:PROTOCOL_VERSION` · Exports: `from webcompy.ports._remote import PROTOCOL_VERSION`

Wire version number of the remote UI IR / JSONL protocol.

### REFLECTED_PROPS

```python
REFLECTED_PROPS: Final[frozenset[str]] = ...
```

Key: `webcompy.ports._remote._protocol:REFLECTED_PROPS` · Exports: `from webcompy.ports._remote import REFLECTED_PROPS`

DOM property names synchronized via `pr` opcodes and input event captures.

### RemoteCookiePort

```python
class RemoteCookiePort(CookiePort):
    def __init__(
        self,
        cookie_header: str = '',
        *,
        dom_port: RemoteDOMPort | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._cookie:RemoteCookiePort` · Exports: `from webcompy.ports._remote import RemoteCookiePort`

Remote `CookiePort` seeded from `boot_app` and synced via `ck` ops.

Reads operate synchronously against an in-worker cookie map parsed from the initial `boot_app["cookie"]` snapshot (and refreshed on inbound `cookie_sync` messages). Mutations serialize RFC 6265 cookie strings identically to `BrowserCookiePort`, update the readable local mirror, and emit `ck` instructions through the paired `RemoteDOMPort`.

**Args:**

- `cookie_header`: Initial `document.cookie` / `Cookie` header string.
- `dom_port`: Optional `RemoteDOMPort` receiving outbound `ck` instructions; when omitted, mutations only update the local mirror.

#### Members

**`delete`** (method)

```python
def delete(self, name: str, path: str = '/') -> None
```

Delete cookie `name` for `path` by setting `max-age=0`.

**Args:**

- `name`: Cookie name.
- `path`: Cookie path scope (defaults to `"/"`).

**`get`** (method)

```python
def get(self, name: str) -> str | None
```

Return the value of cookie `name`, or `None` if absent.

**Args:**

- `name`: Cookie name.

**Returns:** Decoded cookie string value, or `None` if missing.

**`get_all`** (method)

```python
def get_all(self) -> dict[str, str]
```

Return a shallow copy of all readable cookies in the local mirror.

**Returns:** Dictionary mapping cookie names to decoded string values.

**`set`** (method)

```python
def set(
    self,
    name: str,
    value: str,
    *,
    max_age: int | None = None,
    expires: datetime | None = None,
    path: str = '/',
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    samesite: str | None = None,
) -> None
```

Set a cookie and emit a host `ck` instruction when connected to DOMPort.

**Args:**

- `name`: Cookie name.
- `value`: Cookie value.
- `max_age`: Optional max lifetime in seconds; non-positive values delete the cookie from the readable mirror.
- `expires`: Optional expiration timestamp.
- `path`: Cookie path scope (defaults to `"/"`).
- `domain`: Optional domain scope.
- `secure`: Whether to include the `secure` attribute.
- `httponly`: Whether to include the `httponly` attribute (excluded from `document.cookie` readable mirrors).
- `samesite`: Optional `SameSite` attribute value.

**`sync_cookie_header`** (method)

```python
def sync_cookie_header(self, cookie_header: str) -> None
```

Replace the local cookie mirror from an inbound `cookie_sync` string.

**Args:**

- `cookie_header`: Updated `document.cookie` string from the host.

### RemoteCustomElementPort

```python
class RemoteCustomElementPort(CustomElementPort):
    def __init__(
        self,
        dom_port: RemoteDOMPort,
        *,
        predefined: Mapping[str, Any] | Collection[str] | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._custom_element:RemoteCustomElementPort` · Exports: `from webcompy.ports._remote import RemoteCustomElementPort`

`CustomElementPort` bridging custom-element definitions and host lifecycles.

**Args:**

- `dom_port`: Owning `RemoteDOMPort` whose shadow tree and main-thread channel carry custom-element operations and host events.
- `predefined`: Custom element tag names or `{tag: observed_attrs | None}` mapping reported in `boot_app["defined_custom_elements"]`.

#### Members

**`bind`** (method)

```python
def bind(
    self,
    node: DOMNode,
    *,
    observed_attributes: tuple[str, ...],
    on_connected: Callable[[], None],
    on_disconnected: Callable[[], None],
    on_attribute_changed: Callable[[str, str | None], None],
) -> CustomElementBinding
```

Attach host lifecycle and attribute observers via `ce_bind` and shadow hooks.

**Args:**

- `node`: Target shadow DOM wrapper node.
- `observed_attributes`: Attributes whose mutations invoke `on_attribute_changed`.
- `on_connected`: Callback fired when the host joins the live document.
- `on_disconnected`: Callback fired when the host leaves the live document.
- `on_attribute_changed`: Callback fired on observed attribute changes.

**Returns:** `CustomElementBinding` detaching observers on `dispose()`.

**`dispatch_event`** (method)

```python
def dispatch_event(
    self,
    binding_id: int,
    kind: str,
    name: str | None = None,
    value: str | None = None,
) -> None
```

Dispatch a main-thread custom-element lifecycle event to the bound host.

**Args:**

- `binding_id`: Binding identifier assigned by `bind`.
- `kind`: Event kind (`"mount"` / `"connected"` / `"c"`, `"unmount"` / `"disconnected"` / `"d"`, or `"attr"` / `"a"`).
- `name`: Changed attribute name when `kind` is `"attr"`.
- `value`: New attribute value (or `None` if removed) when `kind` is `"attr"`.

**`dispose`** (method)

```python
def dispose(self) -> None
```

Mark the port disposed and release all active custom-element bindings.

**`ensure_defined`** (method)

```python
def ensure_defined(
    self,
    name: str,
    observed_attributes: tuple[str, ...],
    definition_key: str,
) -> None
```

Ensure `name` is compatibly registered within this context.

**Args:**

- `name`: Custom element tag name.
- `observed_attributes`: Tuple of observed HTML attribute names.
- `definition_key`: Unique digest identifying the component definition.

**Raises:**

- `WebComPyComponentException`: If `name` was previously registered with incompatible metadata or already exists incompatibly in main DOM.

**`is_document_connected`** (method)

```python
def is_document_connected(self, node: DOMNode) -> bool
```

Return whether `node` is connected to the live or shadow document.

**Args:**

- `node`: DOM node to inspect.

**Returns:** `True` when connected in both shadow ancestry and settled host state.

### RemoteDOMError

```python
class RemoteDOMError:
    batch_id: int
    op_index: int
    op: str
    name: str
    message: str
```

Key: `webcompy.ports._remote._protocol:RemoteDOMError` · Exports: `from webcompy.ports import RemoteDOMError`, `from webcompy.ports._remote import RemoteDOMError`

Structured error report emitted by the main-thread DOM patch applier.

**Attributes:**

- `batch_id`: Monotonic identifier of the patch batch that failed.
- `op_index`: Zero-based index of the failing JSONL line within the batch.
- `op`: Opcode name that caused the failure.
- `name`: Short error category or exception class name (e.g. `SecurityError`).
- `message`: Human-readable failure description from the host runtime.

### RemoteDOMEvent

```python
class RemoteDOMEvent:
    def __init__(
        self,
        event_type: str,
        *,
        bubbles: bool = True,
        cancelable: bool = True,
        target: DOMNode | None = None,
        current_target: DOMNode | None = None,
        payload: Mapping[str, Any] | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._dom:RemoteDOMEvent` · Exports: `from webcompy.ports._remote import RemoteDOMEvent`

In-worker `DOMEvent` representing inbound or locally dispatched events.

**Args:**

- `event_type`: Event type string (e.g. `"click"`, `"input"`).
- `bubbles`: Whether the event propagates up through ancestor nodes.
- `cancelable`: Whether `preventDefault()` can cancel default actions.
- `target`: Node where the event originated, or `None`.
- `current_target`: Node currently processing the active listener.
- `payload`: Optional inbound event fields exposed via attribute access.

#### Members

**`bubbles`** (property)

```python
@property
def bubbles(self) -> bool
```

Whether the event bubbles up through the shadow DOM tree.

**`cancelable`** (property)

```python
@property
def cancelable(self) -> bool
```

Whether the event can be canceled via `preventDefault`.

**`currentTarget`** (property)

```python
@property
def currentTarget(self) -> DOMNode | None
```

Node whose listener is currently processing this event.

**`defaultPrevented`** (property)

```python
@property
def defaultPrevented(self) -> bool
```

Whether `preventDefault` has been called on a cancelable event.

**`eventPhase`** (property)

```python
@property
def eventPhase(self) -> int
```

Numeric DOM propagation phase constant.

**`files`** (property)

```python
@property
def files(self) -> tuple[Any, ...]
```

Structured-cloned host JS `File` handles attached to `change` or `drop`.

**`has_files`** (property)

```python
@property
def has_files(self) -> bool
```

Whether this event carries or signals dragged/selected files.

**`preventDefault`** (method)

```python
def preventDefault(self) -> None
```

Mark the event as default-prevented if cancelable.

**`stopPropagation`** (method)

```python
def stopPropagation(self) -> None
```

Stop further local propagation of this event.

**`target`** (property)

```python
@property
def target(self) -> DOMNode | None
```

Originating DOM node, or `None`.

**`timeStamp`** (property)

```python
@property
def timeStamp(self) -> int
```

Event timestamp in milliseconds.

**`type`** (property)

```python
@property
def type(self) -> str
```

Event type name (e.g. `"click"`).

### RemoteDOMNode

```python
class RemoteDOMNode:
    def __init__(
        self,
        port: RemoteDOMPort,
        node_id: str,
        node_type: int,
        tag: str,
        *,
        text: str = '',
        attrs: Mapping[str, str] | None = None,
        synthetic: bool = False,
        inert: bool = False,
        namespace: str | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._dom:RemoteDOMNode` · Exports: `from webcompy.ports._remote import RemoteDOMNode`

Shadow DOM node synchronized to the host renderer via UI IR JSONL opcodes.

**Args:**

- `port`: Owning `RemoteDOMPort`.
- `node_id`: Unique node identifier (worker or snapshot namespace).
- `node_type`: Numeric DOM node type (`1`, `3`, `8`, or `9`).
- `tag`: Tag or marker name (e.g. `"div"`, `"#text"`, `"#comment"`).
- `text`: Initial text content for text or comment nodes.
- `attrs`: Initial element attributes mapping.
- `synthetic`: When `True`, node exists only in the local shadow tree (never emitting wire creation/removal instructions).
- `inert`: When `True`, represents a host runtime element (such as `<script>` or `<template>`) protected against mutations/removal.
- `namespace`: Optional foreign element namespace key (`"svg"` or `"math"`), or `None` for standard HTML elements.

#### Members

**`addEventListener`** (method)

```python
def addEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Register an event listener on this node and emit `on`.

**Args:**

- `event_type`: DOM event type name.
- `handler`: Listener callback.
- `options_or_capture`: Boolean capture flag or mapping of listener options.

**`appendChild`** (method)

```python
def appendChild(self, child: DOMNode) -> None
```

Append `child` as the last child of this node.

**Args:**

- `child`: Shadow DOM node to append or move.

**Raises:**

- `TypeError`: If `child` is not a `RemoteDOMNode`.

**`blur`** (method)

```python
def blur(self) -> None
```

Emit an imperative `call` instruction invoking `blur()` on the host node.

**`childNodes`** (property)

```python
@property
def childNodes(self) -> DOMNodeList
```

Live `DOMNodeList` view over child nodes.

**`click`** (method)

```python
def click(self) -> None
```

Emit an imperative `call` instruction invoking `click()` on the host node.

**`dispatchEvent`** (method)

```python
def dispatchEvent(self, event: DOMEvent) -> bool
```

Dispatch `event` synchronously across shadow capture and bubble phases.

**Args:**

- `event`: `DOMEvent` instance to dispatch.

**Returns:** `False` if `preventDefault()` was called on a cancelable event, otherwise `True`.

**`focus`** (method)

```python
def focus(self) -> None
```

Emit an imperative `call` instruction invoking `focus()` on the host node.

**`getAttribute`** (method)

```python
def getAttribute(self, name: str) -> str | None
```

Return an attribute value, or `None` if unset.

**Args:**

- `name`: Attribute name.

**Returns:** Attribute value string or `None`.

**`getAttributeNames`** (method)

```python
def getAttributeNames(self) -> list[str]
```

Return all attribute names currently present on this element.

**Returns:** List of attribute name strings.

**`hasAttribute`** (method)

```python
def hasAttribute(self, name: str) -> bool
```

Return whether an attribute is present on this element.

**Args:**

- `name`: Attribute name.

**Returns:** `True` when the attribute is set.

**`innerHTML`** (property)

```python
@property
def innerHTML(self) -> str
```

Serialized inner HTML string reconstructed from shadow child nodes.

**`insertBefore`** (method)

```python
def insertBefore(self, new_node: DOMNode, ref_node: DOMNode) -> None
```

Insert `new_node` immediately before `ref_node`.

**Args:**

- `new_node`: Shadow DOM node to insert or move.
- `ref_node`: Existing child reference node.

**Raises:**

- `TypeError`: If either argument is not a `RemoteDOMNode`.
- `ValueError`: If `ref_node` is not a child of this node.

**`isConnected`** (property)

```python
@property
def isConnected(self) -> bool
```

Whether this node is connected under `__head__` or `__body__`.

**`nodeName`** (property)

```python
@property
def nodeName(self) -> str
```

Tag name for elements (uppercase for HTML), or DOM marker name.

**`nodeType`** (property)

```python
@property
def nodeType(self) -> int
```

Numeric DOM node type constant.

**`parentNode`** (property)

```python
@property
def parentNode(self) -> RemoteDOMNode | None
```

Parent `RemoteDOMNode` or `None` if detached.

**`remove`** (method)

```python
def remove(self) -> None
```

Detach and remove this node from its parent if currently attached.

**`removeAttribute`** (method)

```python
def removeAttribute(self, name: str) -> None
```

Remove an attribute from this element and emit `at` with `None`.

**Args:**

- `name`: Attribute name.

**`removeChild`** (method)

```python
def removeChild(self, child: DOMNode) -> None
```

Remove `child` permanently from this node's children.

**Args:**

- `child`: Child `RemoteDOMNode` to remove.

**Raises:**

- `TypeError`: If `child` is not a `RemoteDOMNode`.
- `ValueError`: If `child` is not a child of this node.

**`removeEventListener`** (method)

```python
def removeEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Remove a matching event listener from this node and emit `off`.

**Args:**

- `event_type`: Registered DOM event type name.
- `handler`: Previously registered listener callback.
- `options_or_capture`: Boolean capture flag or mapping matching registration.

**`replaceChild`** (method)

```python
def replaceChild(self, new_node: DOMNode, old_node: DOMNode) -> None
```

Replace child `old_node` with `new_node`.

**Args:**

- `new_node`: Replacement `RemoteDOMNode`.
- `old_node`: Existing child `RemoteDOMNode` to replace.

**Raises:**

- `TypeError`: If either argument is not a `RemoteDOMNode`.
- `ValueError`: If `old_node` is not a child of this node.

**`scrollIntoView`** (method)

```python
def scrollIntoView(self, *args: Any) -> None
```

Emit an imperative `call` instruction invoking `scrollIntoView()` on the host node.

**Args:**

- `*args`: Optional positional options forwarded to `scrollIntoView`.

**`setAttribute`** (method)

```python
def setAttribute(self, name: str, value: str | None) -> None
```

Set or remove an element attribute and emit `at`.

**Args:**

- `name`: Attribute name.
- `value`: Attribute string value, or `None` to remove.

**`splitText`** (method)

```python
def splitText(self, offset: int) -> RemoteDOMNode
```

Split a text node at a UTF-16 code-unit offset and emit `sp`.

**Args:**

- `offset`: Non-negative UTF-16 code-unit offset within the node's text.

**Returns:** Newly created trailing `RemoteDOMNode` sibling.

**Raises:**

- `TypeError`: If this node is not a text node or `offset` is not an `int`.
- `IndexError`: If `offset` is outside `[0, utf16_length]`.

**`tagName`** (property)

```python
@property
def tagName(self) -> str
```

Element tag name matching `nodeName`.

**`textContent`** (property)

```python
@property
def textContent(self) -> str | None
```

Plain text content of this node or concatenated descendant text.

### RemoteDOMPort

```python
class RemoteDOMPort(DOMPort):
    def __init__(self, transport: RemoteTransport) -> None
```

Key: `webcompy.ports._remote._dom:RemoteDOMPort` · Exports: `from webcompy.ports._remote import RemoteDOMPort`

`DOMPort` maintaining an in-worker shadow DOM and flushing JSONL patches.

**Args:**

- `transport`: `RemoteTransport` receiving batched `patch` envelopes.

#### Members

**`active_element`** (property)

```python
@property
def active_element(self) -> RemoteDOMNode | None
```

Return the shadow DOM node last reported or focused as `document.activeElement`.

**`add_document_event_listener`** (method)

```python
def add_document_event_listener(
    self,
    event_type: str,
    handler: Any,
    *,
    capture: bool = False,
) -> Callable[[], None]
```

Register a listener on `"__doc__"` and return an unsubscribe cleanup.

**Args:**

- `event_type`: DOM event name (e.g. `"click"`, `"keydown"`).
- `handler`: Callback invoked when the host relays an `ev` message.
- `capture`: Whether to register for capture phase.

**Returns:** Cleanup callable emitting `off` for the listener.

**`create_comment`** (method)

```python
def create_comment(self, data: str) -> DOMNode
```

Create a shadow DOM comment node and emit `cc`.

**Args:**

- `data`: Comment data string.

**Returns:** New `RemoteDOMNode` comment node.

**`create_element`** (method)

```python
def create_element(self, tag: str, *, namespace: str | None = None) -> DOMNode
```

Create a shadow DOM element node and emit `cr`.

**Args:**

- `tag`: Element tag name.
- `namespace`: Optional foreign element namespace key (`"svg"` or `"math"`), defaulting automatically when `tag` is `svg` or `math`.

**Returns:** New `RemoteDOMNode` element.

**`create_event`** (method)

```python
def create_event(
    self,
    event_type: str,
    *,
    bubbles: bool = False,
    cancelable: bool = False,
) -> DOMEvent
```

Create an in-worker `RemoteDOMEvent` for synthetic dispatch.

**Args:**

- `event_type`: Event type name.
- `bubbles`: Whether the event bubbles.
- `cancelable`: Whether the event can be canceled.

**Returns:** New `RemoteDOMEvent`.

**`create_text_node`** (method)

```python
def create_text_node(self, text: str) -> DOMNode
```

Create a shadow DOM text node and emit `ct`.

**Args:**

- `text`: Initial text string.

**Returns:** New `RemoteDOMNode` text node.

**`dispatch_event`** (method)

```python
def dispatch_event(
    self,
    hid: str,
    nid: str | None,
    ev_payload: Mapping[str, Any] | None = None,
    *,
    target_id: str | None = None,
) -> None
```

Dispatch an inbound `ev` event payload to the registered listener and flush.

**Args:**

- `hid`: Handler correlation identifier emitted by `on`.
- `nid`: Target identifier where the listener was registered.
- `ev_payload`: Inbound event dictionary containing event fields and any captured host form properties.
- `target_id`: Optional actual `event.target` node identifier (e.g. for delegated document/window listeners).

**`dispose`** (method)

```python
def dispose(self) -> None
```

Cancel any pending flush timer and clear port listener state.

**`emit`** (method)

```python
def emit(self, op: list[Any]) -> None
```

Buffer an outbound UI IR operation and schedule microtask batch flushing.

**Args:**

- `op`: UI IR instruction list whose opcode is in `VALID_OPCODES`.

**`emit_front`** (method)

```python
def emit_front(self, op: list[Any]) -> None
```

Buffer an outbound UI IR operation at the front of the current batch.

**Args:**

- `op`: UI IR instruction list whose opcode is in `VALID_OPCODES`.

**`flush`** (method)

```python
def flush(self) -> None
```

Flush all pending UI IR operations immediately as one JSONL `patch` batch.

**`get_element_by_id`** (method)

```python
def get_element_by_id(self, element_id: str) -> DOMNode | None
```

Return the first shadow element whose `id` attribute equals `element_id`.

**Args:**

- `element_id`: Element `id` attribute value.

**Returns:** Matching `RemoteDOMNode`, or `None`.

**`load_snapshot`** (method)

```python
def load_snapshot(
    self,
    snapshot: Mapping[str, Any] | None,
    *,
    head_snapshot: Sequence[Mapping[str, Any]] = (),
    hydration_data: str | None = None,
) -> None
```

Populate the shadow `_head` and `_body` trees from a DOM snapshot.

**Args:**

- `snapshot`: Root mount subtree snapshot mapping (or `body` wrapper), or `None` when no SSR markup exists.
- `head_snapshot`: Sequence of snapshot node mappings inside `<head>`.
- `hydration_data`: Optional JSON string for `#__webcompy_data__` transfer when delivered outside the inline DOM snapshot.

**`query_bounding_client_rect`** (async_method)

```python
async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect
```

Query the live `getBoundingClientRect()` metrics of `node`.

**Args:**

- `node`: Target shadow DOM node.

**Returns:** Dictionary with DOMRect numeric geometry fields.

**Raises:**

- `WebComPyException`: If the port is disposed or `node` is invalid.

**`query_selector`** (method)

```python
def query_selector(self, selector: str) -> DOMNode | None
```

Find the first element in the shadow document matching `selector`.

**Args:**

- `selector`: CSS selector string from the supported core subset.

**Returns:** First matching `RemoteDOMNode`, or `None`.

**`query_selector_all`** (method)

```python
def query_selector_all(self, selector: str, *, root: DOMNode | None = None) -> list[DOMNode]
```

Find all elements matching `selector` within `root` or the document.

**Args:**

- `selector`: CSS selector string from the supported core subset.
- `root`: Optional subtree root node; defaults to the shadow document.

**Returns:** List of matching `RemoteDOMNode` instances in document order.

**`resolve_rect_query`** (method)

```python
def resolve_rect_query(self, req_id: int, rect: Mapping[str, Any] | None) -> None
```

Resolve an in-flight bounding-client-rect query from `q_rect_res`.

**Args:**

- `req_id`: Query request identifier returned by `q_rect`.
- `rect`: Geometry mapping from main thread, or `None` if unavailable.

**`set_title`** (method)

```python
def set_title(self, title: str) -> None
```

Emit a `title` opcode updating `document.title`.

**Args:**

- `title`: Document title string.

### RemoteHistoryPort

```python
class RemoteHistoryPort(HistoryPort):
    def __init__(
        self,
        dom_port: RemoteDOMPort,
        *,
        mode: Literal['hash', 'history'],
        base_url: str = '',
        location: Mapping[str, Any] | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._history:RemoteHistoryPort` · Exports: `from webcompy.ports._remote import RemoteHistoryPort`

`HistoryPort` driving host navigation via `nav` opcodes over `RemoteDOMPort`.

**Args:**

- `dom_port`: Owning `RemoteDOMPort` receiving `nav` commands.
- `mode`: Routing mode (`"hash"` or `"history"`).
- `base_url`: Optional application URL base prefix.
- `location`: Optional initial location mapping (`pathname`, `search`, `hash`, `state`).

#### Members

**`apply_popstate`** (method)

```python
def apply_popstate(
    self,
    *,
    pathname: str = '/',
    search: str = '',
    hash_str: str = '',
    state: Mapping[str, Any] | None = None,
) -> None
```

Apply a host `popstate` notification under `_is_pop_dispatch = True`.

**Args:**

- `pathname`: Updated host pathname.
- `search`: Updated host query string.
- `hash_str`: Updated host URL hash fragment.
- `state`: Restored history state mapping, or `None`.

**`current_search`** (method)

```python
def current_search(self) -> str
```

Return the last known query string including leading `?`.

**`history_state`** (method)

```python
def history_state(self) -> object | None
```

Return the current history state mapping, or `None`.

**`push_url`** (method)

```python
def push_url(self, path: str, state: dict[str, Any] | None = None) -> None
```

Emit a `["nav", "push", url, state]` instruction through `_dom_port`.

**Args:**

- `path`: App-internal destination path.
- `state`: Optional history state mapping.

**`refresh_from_window`** (method)

```python
def refresh_from_window(self) -> None
```

Refresh the reactive path signal from the latest stored host location.

**`replace_url`** (method)

```python
def replace_url(self, path: str, state: dict[str, Any] | None = None) -> None
```

Emit a `["nav", "replace", url, state]` instruction through `_dom_port`.

**Args:**

- `path`: App-internal destination path.
- `state`: Optional history state mapping.

### RemoteHostPort

```python
class RemoteHostPort(HostPort):
    def __init__(
        self,
        dom_port: RemoteDOMPort,
        transport: RemoteTransport | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._host:RemoteHostPort` · Exports: `from webcompy.ports._remote import RemoteHostPort`, `from webcompy.ports._remote import WorkerHostPort`

Worker-side `HostPort` bridging timers, window events, clipboard, and downloads.

**Args:**

- `dom_port`: Owning `RemoteDOMPort` used to register window event listeners onto the `"__win__"` remote target.
- `transport`: Optional control transport; defaults to `dom_port._transport` when omitted.

#### Members

**`add_window_event_listener`** (method)

```python
def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]
```

Register a window listener over the remote `"__win__"` target.

**Args:**

- `event_type`: Window event name (e.g. `"resize"`, `"scroll"`).
- `handler`: Callback invoked when the host forwards the event.

**Returns:** Cleanup callable emitting `off` for the window listener.

**`clear_interval`** (method)

```python
def clear_interval(self, timer_id: int) -> None
```

Cancel a repeating timer scheduled via `set_interval`.

**Args:**

- `timer_id`: Identifier returned by `set_interval`.

**`clear_timeout`** (method)

```python
def clear_timeout(self, timer_id: int) -> None
```

Cancel a timer scheduled via `set_timeout`.

**Args:**

- `timer_id`: Identifier returned by `set_timeout`.

**`create_js_global_getter`** (method)

```python
def create_js_global_getter(
    self,
    name: str,
    *,
    wrapper: Callable[[Any | None], Any] | None = None,
    default: Any = None,
) -> Callable[[], Any]
```

Return a proxy getter for supported worker globals such as `navigator` and `document`.

**Args:**

- `name`: Global property name.
- `wrapper`: Optional transform invoked with the resolved value.
- `default`: Fallback value returned when the global is unsupported.

**Returns:** Zero-argument callable returning the bridged global or fallback.

**`dispose`** (method)

```python
def dispose(self) -> None
```

Cancel all worker timers and reject pending clipboard requests.

**`resolve_clipboard_ack`** (method)

```python
def resolve_clipboard_ack(self, req_id: int, ok: bool, error: str | None = None) -> None
```

Complete an in-flight `clipboard_write` request from `clipboard_ack`.

**Args:**

- `req_id`: Request identifier matching the outbound `clipboard_write`.
- `ok`: Whether the host clipboard write succeeded.
- `error`: Optional error description when `ok` is `False`.

**`schedule_macro_task`** (method)

```python
def schedule_macro_task(self, callback: Callable[..., Any]) -> None
```

Schedule `callback` on the active event loop or run immediately if none exists.

**Args:**

- `callback`: Zero-argument callback to defer.

**`set_interval`** (method)

```python
def set_interval(self, callback: Callable[..., Any], interval_ms: float) -> int
```

Schedule a repeating worker timer executing `callback` every `interval_ms`.

**Args:**

- `callback`: Callback invoked on each interval tick.
- `interval_ms`: Interval period in milliseconds.

**Returns:** Interval identifier that can be passed to `clear_interval`.

**`set_timeout`** (method)

```python
def set_timeout(self, callback: Callable[..., Any], delay_ms: float) -> int
```

Schedule a one-shot worker timer executing `callback` after `delay_ms`.

**Args:**

- `callback`: Callback invoked when the timeout expires.
- `delay_ms`: Delay in milliseconds before execution.

**Returns:** Timer identifier that can be passed to `clear_timeout`.

**`trigger_download`** (method)

```python
def trigger_download(
    self,
    data: bytes | memoryview,
    filename: str,
    mime_type: str = 'application/octet-stream',
) -> None
```

Transfer binary bytes to the main thread to trigger a file download.

**Args:**

- `data`: Binary file content as `bytes` or `memoryview`.
- `filename`: Suggested download filename passed to `<a download>`.
- `mime_type`: MIME type for the constructed host `Blob`.

**Raises:**

- `WebComPyException`: When no control transport is attached to this port.

### RemoteMediaQueryPort

```python
class RemoteMediaQueryPort(MediaQueryPort):
    def __init__(self, *, dark: bool = False, reduced_motion: bool = False) -> None
```

Key: `webcompy.ports._remote._media_query:RemoteMediaQueryPort` · Exports: `from webcompy.ports._remote import RemoteMediaQueryPort`

Remote `MediaQueryPort` backed by snapshot state and live `media_ev` updates.

Backed by reactive signals internally so calls inside computed expressions or reactive effects track changes automatically when the host pushes updated media-query preferences over the control channel.

**Args:**

- `dark`: Initial dark-scheme preference.
- `reduced_motion`: Initial reduced-motion preference.

#### Members

**`prefers_dark`** (method)

```python
def prefers_dark(self) -> bool
```

Return whether the user prefers a dark color scheme.

**`prefers_reduced_motion`** (method)

```python
def prefers_reduced_motion(self) -> bool
```

Return whether the user prefers reduced motion.

**`update`** (method)

```python
def update(
    self,
    *,
    prefers_dark: bool | None = None,
    prefers_reduced_motion: bool | None = None,
) -> None
```

Update media-query preferences from a host `media_ev` payload.

**Args:**

- `prefers_dark`: Updated dark color-scheme preference, when provided.
- `prefers_reduced_motion`: Updated reduced-motion preference, when provided.

### RemoteResourcePort

```python
class RemoteResourcePort(ResourcePort):
    def __init__(self, base_url: str, *, resource_version: str | None = None) -> None
```

Key: `webcompy.ports._remote._stubs:RemoteResourcePort` · Exports: `from webcompy.ports._remote import RemoteResourcePort`

Worker-hosted `ResourcePort` resolving transfer payloads and HTTP fetches.

**Args:**

- `base_url`: Application base URL prefix.
- `resource_version`: Optional version hash appended as `?v=<version>`.

#### Members

**`load_bytes`** (async_method)

```python
async def load_bytes(self, path: str) -> bytes
```

Load a resource as raw bytes from transfer data or via `FetchPort`.

**Args:**

- `path`: Package-relative POSIX resource path.

**Returns:** Raw byte payload.

**`load_text`** (async_method)

```python
async def load_text(self, path: str) -> str
```

Load a resource as UTF-8 text from transfer data or via `FetchPort`.

**Args:**

- `path`: Package-relative POSIX resource path.

**Returns:** Decoded UTF-8 text string.

**`preload`** (async_method)

```python
async def preload(self, paths: Iterable[str]) -> None
```

Warm caches for `paths` without raising on individual failures.

**Args:**

- `paths`: Package-relative POSIX resource paths to preload.

### RemoteStoragePort

```python
class RemoteStoragePort(StoragePort):
    def __init__(
        self,
        dom_port: RemoteDOMPort,
        transport: RemoteTransport,
        *,
        initial_local: Mapping[str, str] | None = None,
        initial_session: Mapping[str, str] | None = None,
        storage_unavailable: bool | Mapping[str, bool] | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._storage:RemoteStoragePort` · Exports: `from webcompy.ports._remote import RemoteStoragePort`

Remote `StoragePort` synchronizing worker state with host Web Storage.

Reads are served synchronously from snapshot-seeded in-memory dictionaries for `"local"` and `"session"` areas. Writes update the local mirror and emit `st_set` / `st_rm` patch instructions over the paired `RemoteDOMPort`. Cross-tab updates received via `storage_ev` control messages update the mirror and dispatch local-storage listeners.

**Args:**

- `dom_port`: Worker shadow DOM port used to emit storage mutations.
- `transport`: Peer transport used to toggle `storage_listen`.
- `initial_local`: Initial `localStorage` snapshot mapping.
- `initial_session`: Initial `sessionStorage` snapshot mapping.
- `storage_unavailable`: Boolean or area mapping indicating that browser storage access was blocked (e.g. `SecurityError`).

#### Members

**`apply_storage_event`** (method)

```python
def apply_storage_event(
    self,
    key: str | None,
    new_value: str | None,
    *,
    area: StorageArea = 'local',
) -> None
```

Apply an inbound `storage_ev` notification and notify local subscribers.

**Args:**

- `key`: Changed key name, or `None` when `Storage.clear()` fired.
- `new_value`: Updated string value, or `None` on removal/clear.
- `area`: Storage area reported by the browser (defaults to `"local"`).

**`dispose`** (method)

```python
def dispose(self) -> None
```

Clear all registered subscribers and disable host storage forwarding.

**`get_item`** (method)

```python
def get_item(self, area: StorageArea, key: str) -> str | None
```

Read a stored string value from the shadow storage mirror.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**Returns:** Stored string, or `None` when absent or when the host reported storage access as unavailable.

**`remove_item`** (method)

```python
def remove_item(self, area: StorageArea, key: str) -> None
```

Delete a key from the shadow mirror and emit a host `st_rm` instruction.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**`set_item`** (method)

```python
def set_item(self, area: StorageArea, key: str, value: str) -> None
```

Update the shadow mirror and emit a host `st_set` instruction.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.
- `value`: String payload to write.

**`subscribe_storage`** (method)

```python
def subscribe_storage(
    self,
    key: str,
    callback: Callable[[str | None], None],
) -> Callable[[], None]
```

Subscribe to cross-tab host `"storage"` events for `key`.

**Args:**

- `key`: Local storage key name to watch.
- `callback`: Handler receiving the raw `newValue` or `None`.

**Returns:** Idempotent unsubscribe callable disabling host listening when the final subscriber is removed.

### RemoteTransitionPort

```python
class RemoteTransitionPort(TransitionPort):
    def __init__(
        self,
        dom_port: RemoteDOMPort | None = None,
        transport: RemoteTransport | None = None,
    ) -> None
```

Key: `webcompy.ports._remote._transition:RemoteTransitionPort` · Exports: `from webcompy.ports._remote import RemoteTransitionPort`

Worker-side `TransitionPort` bridging double-rAF frames and computed styles.

**Args:**

- `dom_port`: Optional `RemoteDOMPort` flushed before scheduling animation frames or querying computed styles. When omitted, operates as a disabled baseline stub for isolated unit checks.
- `transport`: Optional `RemoteTransport` carrying `raf2` and `q_style` control messages. Defaults to `dom_port._transport` when `dom_port` is provided.

#### Members

**`dispose`** (method)

```python
def dispose(self) -> None
```

Cancel pending animation frames, fallback timers, and style queries.

**`enabled`** (property)

```python
@property
def enabled(self) -> bool
```

Return whether transitions can animate over an attached host transport.

**`get_computed_style`** (method)

```python
def get_computed_style(self, node: DOMNode) -> TransitionStyle
```

Return an empty fallback style for synchronous callers.

**`handle_q_style_res`** (method)

```python
def handle_q_style_res(self, req_id: int, style: Mapping[str, Any] | None) -> None
```

Complete an in-flight computed-style query upon receiving `q_style_res`.

**Args:**

- `req_id`: Request identifier echoed by the host.
- `style`: Dictionary of CSS property strings reported by the host.

**`handle_raf2_done`** (method)

```python
def handle_raf2_done(self, req_id: int) -> None
```

Invoke the callback registered for `req_id` upon host `raf2_done`.

**Args:**

- `req_id`: Request identifier echoed by the main thread.

**`resolve_computed_style`** (async_method)

```python
async def resolve_computed_style(self, node: DOMNode) -> TransitionStyle
```

Flush pending DOM patches and query host computed styles via `q_style`.

**Args:**

- `node`: Target shadow DOM node whose computed CSS values are inspected.

**Returns:** Resolved `TransitionStyle` wrapper populated from `q_style_res`.

**`schedule_next_frame`** (method)

```python
def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]
```

Flush DOM patches and request a host double-`requestAnimationFrame` tick.

**Args:**

- `callback`: Callable executed when `raf2_done` arrives.

**Returns:** Idempotent cancel function suppressing execution if canceled first.

**`schedule_timeout`** (method)

```python
def schedule_timeout(
    self,
    callback: Callable[[], Any],
    delay_ms: float,
) -> Callable[[], None]
```

Schedule a fallback timeout on the worker asyncio event loop.

**Args:**

- `callback`: Callable invoked when `delay_ms` elapses.
- `delay_ms`: Delay duration in milliseconds.

**Returns:** Idempotent cancellation callable.

### RemoteTransport

```python
class RemoteTransport(Protocol)
```

Key: `webcompy.ports._remote._transport:RemoteTransport` · Exports: `from webcompy.ports import RemoteTransport`, `from webcompy.ports._remote import RemoteTransport`

Bidirectional control transport between an App Worker and host renderer.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Close the transport and release attached listeners or handles.

**`on_control`** (method)

```python
def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]
```

Register a listener invoked for each inbound control envelope.

**Args:**

- `callback`: Callable receiving `(message_dict, transferred)`, where `transferred` carries any accompanying transferred `MessagePort` or connection handle.

**Returns:** Idempotent cleanup callable detaching `callback`.

**`send_control`** (method)

```python
def send_control(
    self,
    message: dict[str, Any],
    *,
    transfer: Sequence[Any] | None = None,
) -> None
```

Send an outbound control envelope to the host renderer.

**Args:**

- `message`: Control dictionary (e.g. `patch`, `hydrated`, `wc_peer_request`).
- `transfer`: Optional sequence of transferable JS objects (such as `ArrayBuffer` or `MessagePort`) passed to `postMessage`.

### RESERVED_TARGET_IDS

```python
RESERVED_TARGET_IDS: Final[frozenset[str]] = ...
```

Key: `webcompy.ports._remote._protocol:RESERVED_TARGET_IDS` · Exports: `from webcompy.ports._remote import RESERVED_TARGET_IDS`

Frozen set of reserved remote target identifiers.

### resolve_all

```python
def resolve_all(
    root: DOMNode,
    selector: str,
    *,
    include_root: bool = False,
) -> list[DOMNode]
```

Key: `webcompy.ports._remote._selector:resolve_all` · Exports: `from webcompy.ports._remote import resolve_all`

Return all elements matching `selector` in depth-first document order.

**Args:**

- `root`: Document or subtree root node to search within.
- `selector`: CSS selector string from the supported core subset.
- `include_root`: When `True`, include `root` itself if it matches; otherwise search only descendants of `root`.

**Returns:** Ordered list of matching `DOMNode` objects.

### resolve_first

```python
def resolve_first(
    root: DOMNode,
    selector: str,
    *,
    include_root: bool = False,
) -> DOMNode | None
```

Key: `webcompy.ports._remote._selector:resolve_first` · Exports: `from webcompy.ports._remote import resolve_first`

Return the first element matching `selector` in depth-first document order.

**Args:**

- `root`: Document or subtree root node to search within.
- `selector`: CSS selector string from the supported core subset.
- `include_root`: When `True`, allow `root` itself to match; otherwise search only descendants of `root`.

**Returns:** The first matching `DOMNode`, or `None` if no node matches.

### RESOURCE_PORT_KEY

```python
RESOURCE_PORT_KEY: InjectKey[ResourcePort] = InjectKey('webcompy-port-resource')
```

Key: `webcompy.ports._keys:RESOURCE_PORT_KEY` · Exports: `from webcompy.ports import RESOURCE_PORT_KEY`

Injection key for the `ResourcePort` implementation.

### ResourceNotFoundError

```python
class ResourceNotFoundError(Exception):
    def __init__(self, path: str, context: str, reason: str = '') -> None
```

Key: `webcompy.ports._resource:ResourceNotFoundError` · Exports: `from webcompy.ports import ResourceNotFoundError`

Raised when a resource cannot be loaded by a `ResourcePort` implementation.

The message includes the requested package-relative path and the implementation context (e.g., `"server"` or `"browser"`).

**Args:**

- `path`: Requested package-relative resource path.
- `context`: Implementation context the load failed in.
- `reason`: Reason the resource could not be loaded.

**Attributes:**

- `path`: Requested package-relative resource path.
- `context`: Implementation context the load failed in. `reason` is consumed only while building the message and is not kept as an attribute.

### ResourcePort

```python
class ResourcePort(ABC)
```

Key: `webcompy.ports._resource:ResourcePort` · Exports: `from webcompy.ports import ResourcePort`

Abstract async port for accessing application package resources.

Resources are identified by package-relative POSIX-style paths (forward slashes, no leading slash, no `..` segments). Implementations resolve the path to content (text or bytes) appropriate for the runtime environment and raise `ResourceNotFoundError` when the resource cannot be obtained.

#### Members

**`load_bytes`** (async_method)

```python
async def load_bytes(self, path: str) -> bytes
```

Load a resource as raw bytes.

**`load_text`** (async_method)

```python
async def load_text(self, path: str) -> str
```

Load a resource as UTF-8 text.

**`preload`** (async_method)

```python
async def preload(self, paths: Iterable[str]) -> None
```

Prime client-side caches for the given resource paths.

**Args:**

- `paths`: Package-relative POSIX resource paths to preload.

### Response

```python
class Response:
    text: str
    headers: dict[str, str]
    status_code: int
    status_text: str
    ok: bool
    content: bytes = b''
```

Key: `webcompy.ports._fetch:Response` · Exports: `from webcompy.ports import Response`

A buffered HTTP response returned by `FetchPort.fetch`.

**Args:**

- `text`: Response body decoded as text.
- `headers`: Response headers.
- `status_code`: HTTP status code.
- `status_text`: HTTP status text.
- `ok`: Whether the response is successful.
- `content`: Raw response body as bytes.

**Attributes:**

- `text`: Response body decoded as text.
- `headers`: Response headers.
- `status_code`: HTTP status code.
- `status_text`: HTTP status text.
- `ok`: Whether the response is successful.
- `content`: Raw response body as bytes.

#### Members

**`json`** (method)

```python
def json(self, **kwargs: Any) -> Any
```

Decode the response body as JSON.

**Args:**

- `**kwargs`: Extra keyword arguments forwarded to `json.loads`.

**Returns:** The decoded JSON value.

**`raise_for_status`** (method)

```python
def raise_for_status(self) -> None
```

Raise an exception when the response is not successful.

**Raises:**

- `Exception`: If the response status is not successful.

### run_app_worker

```python
def run_app_worker(
    app: WebComPyApp,
    *,
    worker_global: Any = None,
    js_mod: Any = None,
    to_js: Any = None,
    create_proxy: Any = None,
) -> None
```

Key: `webcompy.ports._remote._boot:run_app_worker` · Exports: `from webcompy.ports._remote import run_app_worker`

Register the App Worker initialization listener and serve `boot_app` requests.

Must run inside a PyScript Pyodide Web Worker runtime (or in tests supplying `worker_global`). Listens once for the `wc_init` control handshake carrying the transferred host `MessagePort`, wraps the port in `webcompy.ports._remote._transport.MessagePortRemoteTransport`, subscribes to inbound `boot_app` envelopes before signaling `{"type": "__webcompy_ready__"}`, boots `WorkerAppRenderContext`, and reports uncaught startup errors via `{"type": "worker_error"}`.

**Args:**

- `app`: Application instance hosted inside the Pyodide App Worker.
- `worker_global`: Optional worker global target overriding `xworker` / `js.self` (intended for CPython unit tests).
- `js_mod`: Optional `js` namespace override for testing.
- `to_js`: Optional `pyodide.ffi.to_js` override for testing.
- `create_proxy`: Optional `pyodide.ffi.create_proxy` override for testing.

**Raises:**

- `WebComPyException`: If called outside a PyScript Web Worker runtime without an explicit `worker_global` override.

### ServerAsyncSchedulerPort

```python
class ServerAsyncSchedulerPort(AsyncSchedulerPort):
    def __init__(self) -> None
```

Key: `webcompy_server.ports._async_scheduler:ServerAsyncSchedulerPort` · Exports: `from webcompy_server.ports import ServerAsyncSchedulerPort`

Server-side async task scheduler for SSR.

Tracks scheduled tasks and drains them during `await_pending`.

#### Members

**`await_pending`** (async_method)

```python
async def await_pending(self, *, only_render: bool = False) -> None
```

Wait for pending scheduled tasks to complete.

**Args:**

- `only_render`: If `True`, wait only for render-scoped tasks.

**Returns:** `None`.

**`schedule`** (method)

```python
def schedule(
    self,
    coro: Coroutine[Any, Any, Any],
    *,
    render: bool = False,
) -> asyncio.Task[Any]
```

Schedule a coroutine for execution.

**Args:**

- `coro`: Coroutine to schedule.
- `render`: Whether the task is render-scoped.

**Returns:** Created `asyncio.Task`.

### ServerBlobUrlPort

```python
class ServerBlobUrlPort(BlobUrlPort)
```

Key: `webcompy_server.ports._blob_url:ServerBlobUrlPort` · Exports: `from webcompy_server.ports import ServerBlobUrlPort`

Server-side `BlobUrlPort` that degrades to a marked no-op during SSR/SSG.

**Attributes:**

- `noop`: Always `True` so callers skip Object URL creation during SSR/SSG.

#### Members

**`create_object_url`** (method)

```python
def create_object_url(
    self,
    data: bytes | bytearray | memoryview,
    mime_type: str = 'application/octet-stream',
) -> str
```

Return an empty string without creating a Blob URL.

**Args:**

- `data`: Ignored binary payload.
- `mime_type`: Ignored MIME type.

**Returns:** Always `""`.

**`revoke_object_url`** (method)

```python
def revoke_object_url(self, url: str) -> None
```

Ignore Object URL revocation on the server.

**Args:**

- `url`: Ignored Object URL string.

### ServerCookiePort

```python
class ServerCookiePort(CookiePort):
    def __init__(self, cookie_header: str = '') -> None
```

Key: `webcompy_server.ports._cookie:ServerCookiePort` · Exports: `from webcompy_server.ports import ServerCookiePort`

Server-side cookie storage backed by request headers and pending writes.

**Args:**

- `cookie_header`: Raw `Cookie` header value from the request.

#### Members

**`delete`** (method)

```python
def delete(self, name: str, path: str = '/') -> None
```

Delete a cookie and record a clearing `Set-Cookie` header.

**Args:**

- `name`: Cookie name.
- `path`: Cookie path.

**Returns:** `None`.

**`get`** (method)

```python
def get(self, name: str) -> str | None
```

Return the value of `name` if present.

**Args:**

- `name`: Cookie name.

**Returns:** Cookie value or `None` when not set.

**`get_all`** (method)

```python
def get_all(self) -> dict[str, str]
```

Return a copy of all cookies.

**Returns:** Mapping of cookie names to values.

**`get_pending_set_cookie_headers`** (method)

```python
def get_pending_set_cookie_headers(self) -> list[str]
```

Build pending `Set-Cookie` header strings.

**Returns:** List of serialized `Set-Cookie` header values.

**`set`** (method)

```python
def set(
    self,
    name: str,
    value: str,
    *,
    max_age: int | None = None,
    expires: datetime | None = None,
    path: str = '/',
    domain: str | None = None,
    secure: bool = False,
    httponly: bool = False,
    samesite: str | None = None,
) -> None
```

Set a cookie and record a pending `Set-Cookie` header.

**Args:**

- `name`: Cookie name.
- `value`: Cookie value.
- `max_age`: Max-Age in seconds.
- `expires`: Expiration datetime.
- `path`: Cookie path.
- `domain`: Cookie domain.
- `secure`: Whether to set the `Secure` flag.
- `httponly`: Whether to set the `HttpOnly` flag.
- `samesite`: `SameSite` attribute value.

**Returns:** `None`.

### ServerCustomElementPort

```python
class ServerCustomElementPort(CustomElementPort)
```

Key: `webcompy_server.ports._custom_element:ServerCustomElementPort` · Exports: `from webcompy_server.ports import ServerCustomElementPort`

Server-side no-op custom element port.

#### Members

**`bind`** (method)

```python
def bind(
    self,
    node: DOMNode,
    *,
    observed_attributes: tuple[str, ...],
    on_connected: Callable[[], None],
    on_disconnected: Callable[[], None],
    on_attribute_changed: Callable[[str, str | None], None],
) -> CustomElementBinding
```

Bind lifecycle callbacks to `node`.

**Args:**

- `node`: DOM node to bind.
- `observed_attributes`: Attributes to observe.
- `on_connected`: Callback when the element connects.
- `on_disconnected`: Callback when the element disconnects.
- `on_attribute_changed`: Callback for attribute changes.

**Returns:** Binding handle whose `dispose` disconnects the callbacks.

**`ensure_defined`** (method)

```python
def ensure_defined(
    self,
    name: str,
    observed_attributes: tuple[str, ...],
    definition_key: str,
) -> None
```

Ensure a custom element definition is registered.

**Args:**

- `name`: Tag name of the custom element.
- `observed_attributes`: Attributes to observe.
- `definition_key`: Deduplication key for the definition.

**Returns:** `None`.

**`is_document_connected`** (method)

```python
def is_document_connected(self, node: DOMNode) -> bool
```

Return whether `node` is connected to the document.

**Args:**

- `node`: Node to check.

**Returns:** `False` on the server.

### ServerDOMPort

```python
class ServerDOMPort(DOMPort):
    def __init__(self) -> None
```

Key: `webcompy_server.ports._dom:ServerDOMPort` · Exports: `from webcompy_server.ports import ServerDOMPort`

Server-side DOM port that creates virtual nodes and serializes HTML.

#### Members

**`add_document_event_listener`** (method)

```python
def add_document_event_listener(
    self,
    event_type: str,
    handler: Any,
    *,
    capture: bool = False,
) -> Callable[[], None]
```

Add a document-level event listener.

**Args:**

- `event_type`: Event type.
- `handler`: Event handler.
- `capture`: Ignored on the server; accepted for interface parity with the browser port.

**Returns:** Callable that removes the listener.

**`create_comment`** (method)

```python
def create_comment(self, data: str) -> DOMNode
```

Create a comment node.

**Args:**

- `data`: Comment data.

**Returns:** New virtual comment node.

**`create_element`** (method)

```python
def create_element(self, tag: str) -> DOMNode
```

Create an element node for `tag`.

**Args:**

- `tag`: Tag name.

**Returns:** New virtual element node.

**`create_event`** (method)

```python
def create_event(
    self,
    event_type: str,
    *,
    bubbles: bool = False,
    cancelable: bool = False,
) -> DOMEvent
```

Create a virtual DOM event.

**Args:**

- `event_type`: Event type name.
- `bubbles`: Whether the event bubbles.
- `cancelable`: Whether the event is cancelable.

**Returns:** New virtual event.

**`create_text_node`** (method)

```python
def create_text_node(self, text: str) -> DOMNode
```

Create a text node.

**Args:**

- `text`: Text content.

**Returns:** New virtual text node.

**`get_element_by_id`** (method)

```python
def get_element_by_id(self, element_id: str) -> DOMNode | None
```

Return the element with `element_id`.

**Args:**

- `element_id`: Element ID.

**Returns:** `None` on the server.

**`query_bounding_client_rect`** (async_method)

```python
async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect
```

Return a zeroed bounding rectangle on the server virtual DOM.

**Args:**

- `node`: Virtual DOM node.

**Returns:** `BoundingClientRect` with all coordinate fields set to `0.0`.

**`query_selector`** (method)

```python
def query_selector(self, selector: str) -> DOMNode | None
```

Query the attached document tree for `selector`.

**Args:**

- `selector`: CSS selector from the supported subset.

**Returns:** First matching node, or `None` when nothing matches or no document tree has been attached yet.

**Raises:**

- `ValueError`: When the selector uses unsupported syntax.

**`query_selector_all`** (method)

```python
def query_selector_all(self, selector: str, *, root: DOMNode | None = None) -> list[DOMNode]
```

Query for all matching nodes, scoped to `root` when given.

**Args:**

- `selector`: CSS selector string.
- `root`: Optional subtree root.

**Returns:** Matching element nodes in document order.

**`render_html`** (method)

```python
def render_html(self, node: DOMNode) -> str
```

Serialize `node` to HTML.

**Args:**

- `node`: Virtual DOM node to serialize.

**Returns:** HTML string for `node`.

**`set_title`** (method)

```python
def set_title(self, title: str) -> None
```

Set the document title.

**Args:**

- `title`: Title to set.

**Returns:** `None`.

### ServerDownloadPort

```python
class ServerDownloadPort(DownloadPort)
```

Key: `webcompy_server.ports._download:ServerDownloadPort` · Exports: `from webcompy_server.ports import ServerDownloadPort`

Server-side `DownloadPort` that degrades to a marked no-op during SSR/SSG.

**Attributes:**

- `noop`: Always `True` so callers skip downloads during SSR/SSG.

#### Members

**`trigger_download`** (method)

```python
def trigger_download(
    self,
    data: bytes | bytearray | memoryview | str,
    filename: str,
    mime_type: str = 'application/octet-stream',
) -> None
```

Perform no I/O during SSR/SSG.

**Args:**

- `data`: Ignored payload.
- `filename`: Ignored filename.
- `mime_type`: Ignored MIME type.

### ServerEventSourcePort

```python
class ServerEventSourcePort(EventSourcePort)
```

Key: `webcompy_server.ports._event_source:ServerEventSourcePort` · Exports: `from webcompy_server.ports import ServerEventSourcePort`

Server-side no-op `EventSourcePort`.

`noop = True` marks this port as a pure no-op: `use_event_source` uses it as the signal that SSR/SSG degradation (warning + empty closed handle) applies, rather than opening a connection through the port.

#### Members

**`open`** (method)

```python
def open(
    self,
    url: str,
    *,
    events: tuple[str, ...],
    on_open: Callable[[], None],
    on_message: Callable[[str, str, str], None],
    on_error: Callable[[], None],
    on_close: Callable[[], None],
) -> Callable[[], None]
```

Open an event source connection.

**Args:**

- `url`: Event source URL.
- `events`: Event types to listen for.
- `on_open`: Callback when the connection opens.
- `on_message`: Callback for incoming messages.
- `on_error`: Callback for errors.
- `on_close`: Callback when the connection closes.

**Returns:** Callable that closes the connection.

### ServerFetchPort

```python
class ServerFetchPort(FetchPort):
    def __init__(self, external_client: httpx.AsyncClient | None = None) -> None
```

Key: `webcompy_server.ports._fetch:ServerFetchPort` · Exports: `from webcompy_server import ServerFetchPort`, `from webcompy_server.ports import ServerFetchPort`

Server-side `FetchPort`.

`noop = True` marks this port as a pure no-op for realtime connections: `use_event_source` (non-GET) uses it as the signal that SSR/SSG degradation (warning + empty closed handle) applies, rather than issuing a fetch request through the port. The port itself remains fully functional for ordinary `fetch()` calls during SSR/SSG.

#### Members

**`clear_cache`** (method)

```python
def clear_cache(self) -> None
```

Clear the response cache.

**Returns:** `None`.

**`close`** (async_method)

```python
async def close(self) -> None
```

Close underlying HTTP clients.

**Returns:** `None`.

**`configure`** (method)

```python
def configure(
    self,
    asgi_app: ASGIApp,
    blocked_paths: list[str] | None = None,
    base_url: str | None = None,
    mount_prefixes: list[str] | None = None,
    *,
    embedded: bool = False,
) -> None
```

Configure the ASGI app and routing for self-site fetches.

**Args:**

- `asgi_app`: ASGI application handling self-site requests.
- `blocked_paths`: Page routes blocked during SSR to avoid recursion.
- `base_url`: Base URL prefix for resolving relative paths.
- `mount_prefixes`: Mount prefixes considered self-site.
- `embedded`: Whether the app is embedded under a host app.

**Returns:** `None`.

**Raises:**

- `WebComPyException`: If the port is already configured.

**`fetch`** (async_method)

```python
async def fetch(
    self,
    url: str,
    *,
    method: str = 'GET',
    headers: dict[str, str] | None = None,
    body: str | bytes | None = None,
) -> Response
```

Fetch `url` via external client or in-process ASGI transport.

**Args:**

- `url`: Target URL.
- `method`: HTTP method.
- `headers`: Optional request headers.
- `body`: Optional request body as text or bytes.

**Returns:** HTTP `Response`.

**`get_transfer_data`** (method)

```python
def get_transfer_data(self) -> dict[str, TransferFetchEntry]
```

Collect cache entries eligible for hydration transfer.

**Returns:** Mapping of cache keys to transfer entries for self-site responses.

**`is_self_site_url`** (method)

```python
def is_self_site_url(self, url: str) -> bool
```

Return whether `url` targets the same site.

**Args:**

- `url`: URL to check.

**Returns:** `True` for relative URLs starting with `/` or `.`.

**`stream_bytes`** (async_method)

```python
async def stream_bytes(
    self,
    url: str,
    *,
    method: str = 'GET',
    headers: dict[str, str] | None = None,
    body: str | bytes | None = None,
) -> ByteFetchStream
```

Open an incremental binary streaming request via `httpx`.

**Args:**

- `url`: Target URL.
- `method`: HTTP method.
- `headers`: Optional request headers.
- `body`: Optional request body as text or bytes.

**Returns:** A `ByteFetchStream` yielding raw `bytes` chunks.

### ServerFFIPort

```python
class ServerFFIPort(FFIPort)
```

Key: `webcompy_server.ports._ffi:ServerFFIPort` · Exports: `from webcompy_server.ports import ServerFFIPort`

Server-side no-op FFI port.

#### Members

**`assign`** (method)

```python
def assign(self, target: Any, source: Any) -> None
```

Assign properties from `source` to `target`.

**Args:**

- `target`: Target object.
- `source`: Source object.

**Returns:** `None`.

**`create_proxy`** (method)

```python
def create_proxy(self, obj: Any) -> Any
```

Create a proxy for `obj`.

**Args:**

- `obj`: Object to wrap.

**Returns:** `obj` unchanged on the server.

**`destroy_proxy`** (method)

```python
def destroy_proxy(self, proxy: Any) -> None
```

Destroy a previously created proxy.

**Args:**

- `proxy`: Proxy to destroy.

**Returns:** `None`.

**`is_none`** (method)

```python
def is_none(self, obj: Any) -> bool
```

Return whether `obj` is `None`.

**Args:**

- `obj`: Value to check.

**Returns:** `True` if `obj` is `None`.

**`to_js`** (method)

```python
def to_js(self, obj: Any) -> Any
```

Convert `obj` to a JavaScript value.

**Args:**

- `obj`: Value to convert.

**Returns:** `obj` unchanged on the server.

### ServerFilePort

```python
class ServerFilePort(FilePort)
```

Key: `webcompy_server.ports._file:ServerFilePort` · Exports: `from webcompy_server.ports import ServerFilePort`

Server-side `FilePort` that degrades to a marked no-op during SSR/SSG.

**Attributes:**

- `noop`: Always `True` so callers skip file extraction during SSR/SSG.

#### Members

**`extract_files`** (method)

```python
def extract_files(self, event: DOMEvent) -> list[LocalFile]
```

Return an empty list during SSR/SSG.

**Args:**

- `event`: Ignored DOM event.

**Returns:** Always `[]`.

**`has_file_payload`** (method)

```python
def has_file_payload(self, event: DOMEvent) -> bool
```

Return `False` during SSR/SSG.

**Args:**

- `event`: Ignored DOM event.

**Returns:** Always `False`.

### ServerHistoryPort

```python
class ServerHistoryPort(HistoryPort):
    def __init__(self, *, mode: Literal['hash', 'history'], initial_path: str = '/') -> None
```

Key: `webcompy_server.ports._history:ServerHistoryPort` · Exports: `from webcompy_server.ports import ServerHistoryPort`

Server-side history port without browser navigation.

**Args:**

- `mode`: Routing mode.
- `initial_path`: Initial path.

#### Members

**`current_search`** (method)

```python
def current_search(self) -> str
```

Return the current search string.

**Returns:** Empty string on the server.

**`history_state`** (method)

```python
def history_state(self) -> object | None
```

Return the current history state.

**Returns:** Current state object.

**`refresh_from_window`** (method)

```python
def refresh_from_window(self) -> None
```

Sync history state from the window.

**Returns:** `None`.

### ServerHostPort

```python
class ServerHostPort(HostPort)
```

Key: `webcompy_server.ports._host:ServerHostPort` · Exports: `from webcompy_server.ports import ServerHostPort`

Server-side host port with synchronous task execution.

#### Members

**`add_window_event_listener`** (method)

```python
def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]
```

Add a window event listener.

**Args:**

- `event_type`: Event type.
- `handler`: Event handler.

**Returns:** Callable that removes the listener.

**`create_js_global_getter`** (method)

```python
def create_js_global_getter(
    self,
    name: str,
    *,
    wrapper: Callable[[Any | None], Any] | None = None,
    default: Any = None,
) -> Callable[[], Any]
```

Create a getter for a JavaScript global.

**Args:**

- `name`: Global name.
- `wrapper`: Optional wrapper for the global value.
- `default`: Default value when the global is absent.

**Returns:** Callable that returns the global value or `default`.

**`schedule_macro_task`** (method)

```python
def schedule_macro_task(self, callback: Callable[..., Any]) -> None
```

Schedule `callback` as a macro task.

**Args:**

- `callback`: Callback to execute.

**Returns:** `None`.

**`trigger_download`** (method)

```python
def trigger_download(
    self,
    data: bytes | memoryview,
    filename: str,
    mime_type: str = 'application/octet-stream',
) -> None
```

No-op download handler on the server host port.

**Args:**

- `data`: Raw binary file payload.
- `filename`: Suggested download filename.
- `mime_type`: MIME type for the download.

### ServerIndexedDBPort

```python
class ServerIndexedDBPort(IndexedDBPort)
```

Key: `webcompy_server.ports._indexed_db:ServerIndexedDBPort` · Exports: `from webcompy_server.ports import ServerIndexedDBPort`

Server-side `IndexedDBPort` that degrades to a marked no-op during SSR/SSG.

#### Members

**`clear`** (async_method)

```python
async def clear(self, prefix: str = '') -> None
```

No-op clear on the server.

**Args:**

- `prefix`: Key prefix filter (ignored).

**`delete`** (async_method)

```python
async def delete(self, key: str) -> None
```

No-op delete on the server.

**Args:**

- `key`: Storage key name (ignored).

**`get`** (async_method)

```python
async def get(self, key: str) -> bytes | None
```

Return `None` on the server without performing storage I/O.

**Args:**

- `key`: Storage key name (ignored).

**Returns:** Always `None`.

**`keys`** (async_method)

```python
async def keys(self, prefix: str = '') -> list[str]
```

Return an empty key list on the server.

**Args:**

- `prefix`: Key prefix filter (ignored).

**Returns:** Always `[]`.

**`put`** (async_method)

```python
async def put(self, key: str, value: BufferLike) -> None
```

No-op binary write on the server.

**Args:**

- `key`: Storage key name (ignored).
- `value`: Binary payload (ignored).

### ServerMediaQueryPort

```python
class ServerMediaQueryPort(MediaQueryPort)
```

Key: `webcompy_server.ports._media_query:ServerMediaQueryPort` · Exports: `from webcompy_server.ports import ServerMediaQueryPort`

Server-side media query port returning defaults.

#### Members

**`prefers_dark`** (method)

```python
def prefers_dark(self) -> bool
```

Return whether the user prefers a dark theme.

**Returns:** `False` on the server.

**`prefers_reduced_motion`** (method)

```python
def prefers_reduced_motion(self) -> bool
```

Return whether the user prefers reduced motion.

**Returns:** `False` on the server.

### ServerResourcePort

```python
class ServerResourcePort(ResourcePort):
    def __init__(
        self,
        app_package_path: Path,
        allow_list: frozenset[str],
        *,
        cache: bool = False,
        _shared_cache: dict[str, bytes] | None = None,
    ) -> None
```

Key: `webcompy_server.ports._resource:ServerResourcePort` · Exports: `from webcompy_server import ServerResourcePort`, `from webcompy_server.ports import ServerResourcePort`

Server-side resource loader that reads files from an app or public directory.

**Args:**

- `app_package_path`: Filesystem root for relative resource resolution.
- `allow_list`: Set of allowed package-relative POSIX paths.
- `cache`: Whether to share loaded byte payloads across `.fresh()` clones. When `False` (default), every load reads directly from disk.
- `_shared_cache`: Internal shared cache passed across `.fresh()` clones.

**Attributes:**

- `cache`: Whether cross-request byte caching is enabled.

#### Members

**`fresh`** (method)

```python
def fresh(self) -> ServerResourcePort
```

Create a per-request clone with an empty recorded-resource buffer.

**Returns:** New `ServerResourcePort` with isolated per-request recording state.

**`get_recorded_resources`** (method)

```python
def get_recorded_resources(self) -> dict[str, bytes]
```

Return recorded resource contents for the current request context.

**Returns:** Mapping of loaded relative paths to raw byte contents.

**`load_bytes`** (async_method)

```python
async def load_bytes(self, path: str) -> bytes
```

Load a binary resource.

**Args:**

- `path`: Relative POSIX resource path.

**Returns:** Binary content of the resource.

**Raises:**

- `ResourceNotFoundError`: If the resource is missing, unreadable, or outside the allow-list.

**`load_text`** (async_method)

```python
async def load_text(self, path: str) -> str
```

Load a UTF-8 text resource.

**Args:**

- `path`: Relative POSIX resource path.

**Returns:** Decoded UTF-8 text content of the resource.

**Raises:**

- `ResourceNotFoundError`: If the resource is missing, unreadable, invalid UTF-8, or outside the allow-list.

### ServerStoragePort

```python
class ServerStoragePort(StoragePort)
```

Key: `webcompy_server.ports._storage:ServerStoragePort` · Exports: `from webcompy_server.ports import ServerStoragePort`

Server-side `StoragePort` performing no storage I/O.

#### Members

**`get_item`** (method)

```python
def get_item(self, area: StorageArea, key: str) -> str | None
```

Return `None` on the server without accessing browser storage.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**Returns:** Always `None` on the server.

**`remove_item`** (method)

```python
def remove_item(self, area: StorageArea, key: str) -> None
```

No-op storage removal on the server.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**`set_item`** (method)

```python
def set_item(self, area: StorageArea, key: str, value: str) -> None
```

No-op storage write on the server.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.
- `value`: String payload (ignored).

**`subscribe_storage`** (method)

```python
def subscribe_storage(
    self,
    key: str,
    callback: Callable[[str | None], None],
) -> Callable[[], None]
```

Return a no-op unsubscribe callable without registering listeners.

**Args:**

- `key`: Local storage key name (ignored).
- `callback`: Handler callback (ignored).

**Returns:** A no-op callable.

### ServerTransitionPort

```python
class ServerTransitionPort(TransitionPort)
```

Key: `webcompy_server.ports._transition:ServerTransitionPort` · Exports: `from webcompy_server.ports import ServerTransitionPort`

Server-side no-op transition port.

**Attributes:**

- `enabled`: Always `False` on the server, so transitions degrade to immediate mount/removal.

#### Members

**`enabled`** (property)

```python
@property
def enabled(self) -> bool
```

Return whether transitions are enabled.

**Returns:** `False` on the server.

**`get_computed_style`** (method)

```python
def get_computed_style(self, node: DOMNode) -> TransitionStyle
```

Return computed style for `node`.

**Args:**

- `node`: DOM node.

**Returns:** Empty transition style on the server.

**`schedule_next_frame`** (method)

```python
def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]
```

Schedule `callback` for the next frame.

**Args:**

- `callback`: Callback to schedule.

**Returns:** Callable that cancels the schedule.

**`schedule_timeout`** (method)

```python
def schedule_timeout(
    self,
    callback: Callable[[], Any],
    delay_ms: float,
) -> Callable[[], None]
```

Schedule `callback` after a delay.

**Args:**

- `callback`: Callback to schedule.
- `delay_ms`: Delay in milliseconds.

**Returns:** Callable that cancels the schedule.

### ServerWebSocketPort

```python
class ServerWebSocketPort(WebSocketPort)
```

Key: `webcompy_server.ports._websocket:ServerWebSocketPort` · Exports: `from webcompy_server.ports import ServerWebSocketPort`

Server-side no-op `WebSocketPort`.

`noop = True` marks this port as a pure no-op: `use_websocket` uses it as the signal that SSR/SSG degradation (warning + empty closed handle) applies, rather than opening a connection through the port.

#### Members

**`open`** (method)

```python
def open(
    self,
    url: str,
    *,
    protocols: tuple[str, ...] = (),
    on_open: Callable[[], None],
    on_message: Callable[[str], None],
    on_binary: Callable[[bytes], None] | Callable[[], None],
    on_error: Callable[[], None],
    on_close: Callable[[int, str, bool], None],
) -> WebSocketConnection
```

Open a websocket connection.

**Args:**

- `url`: WebSocket URL.
- `protocols`: Optional subprotocols.
- `on_open`: Callback when the connection opens.
- `on_message`: Callback for incoming text messages.
- `on_binary`: Callback for incoming binary messages.
- `on_error`: Callback for errors.
- `on_close`: Callback when the connection closes.

**Returns:** No-op connection.

### ServerWorkerPort

```python
class ServerWorkerPort(WorkerPort)
```

Key: `webcompy_server.ports._worker:ServerWorkerPort` · Exports: `from webcompy_server.ports import ServerWorkerPort`

Server-side no-op `WorkerPort`.

**Attributes:**

- `noop`: Always `True` for SSR no-op ports.

#### Members

**`bridge_peer`** (method)

```python
def bridge_peer(
    self,
    caller: WorkerConnection,
    target: WorkerConnection,
    *,
    req_id: int,
    lease_id: str | None = None,
) -> None
```

Perform no operation for peer bridging during SSR.

**Args:**

- `caller`: Connected handle to the requesting worker.
- `target`: Connected handle to the target worker.
- `req_id`: Request correlation identifier originating on `caller`.
- `lease_id`: Optional broker lease identifier.

**`spawn`** (async_method)

```python
async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection
```

Return a closed no-op connection without spawning a worker.

**Args:**

- `worker`: Worker descriptor.

**Returns:** No-op `ServerWorkerConnection`.

### STORAGE_PORT_KEY

```python
STORAGE_PORT_KEY: InjectKey[StoragePort] = InjectKey('webcompy-port-storage')
```

Key: `webcompy.ports._keys:STORAGE_PORT_KEY` · Exports: `from webcompy.ports import STORAGE_PORT_KEY`

Injection key for the `StoragePort` implementation.

### StorageArea

```python
StorageArea = Literal['local', 'session']
```

Key: `webcompy.ports._storage:StorageArea` · Exports: `from webcompy.ports import StorageArea`

Web Storage backend selector: `"local"` or `"session"`.

### StoragePort

```python
class StoragePort(ABC)
```

Key: `webcompy.ports._storage:StoragePort` · Exports: `from webcompy.ports import StoragePort`

Port abstracting browser `localStorage` and `sessionStorage` access.

Implementations provide synchronous read/write/removal for both areas plus cross-tab `storage` event subscriptions for local storage. Server implementations set `noop = True` and perform no storage I/O.

**Attributes:**

- `noop`: `True` on server/no-op ports so callers skip storage reads, writes, and cross-tab subscriptions.

#### Members

**`dispose`** (method)

```python
def dispose(self) -> None
```

Release any registered event listeners or resources held by this port.

**`get_item`** (method)

```python
def get_item(self, area: StorageArea, key: str) -> str | None
```

Read a serialized item string from the specified storage area.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**Returns:** Stored string value, or `None` when absent or unavailable.

**`remove_item`** (method)

```python
def remove_item(self, area: StorageArea, key: str) -> None
```

Remove an item from the specified storage area.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.

**`set_item`** (method)

```python
def set_item(self, area: StorageArea, key: str, value: str) -> None
```

Write a serialized item string to the specified storage area.

**Args:**

- `area`: Target storage area (`"local"` or `"session"`).
- `key`: Storage key name.
- `value`: String payload to persist.

**`subscribe_storage`** (method)

```python
def subscribe_storage(
    self,
    key: str,
    callback: Callable[[str | None], None],
) -> Callable[[], None]
```

Subscribe to cross-tab updates affecting `key` in local storage.

**Args:**

- `key`: Local storage key to watch.
- `callback`: Handler invoked with `newValue` or `None`.

**Returns:** Idempotent unsubscribe callable.

### StorageQuotaError

```python
class StorageQuotaError(WebComPyException)
```

Key: `webcompy.ports._indexed_db:StorageQuotaError` · Exports: `from webcompy import StorageQuotaError`, `from webcompy.ports import StorageQuotaError`, `from webcompy.storage import StorageQuotaError`

Raised when an IndexedDB write exceeds the origin or configured quota.

### TARGET_BODY

```python
TARGET_BODY: Final[str] = '__body__'
```

Key: `webcompy.ports._remote._protocol:TARGET_BODY` · Exports: `from webcompy.ports._remote import TARGET_BODY`

Reserved node identifier addressing `document.body`.

### TARGET_DOCUMENT

```python
TARGET_DOCUMENT: Final[str] = '__doc__'
```

Key: `webcompy.ports._remote._protocol:TARGET_DOCUMENT` · Exports: `from webcompy.ports._remote import TARGET_DOCUMENT`

Reserved target identifier addressing `document`.

### TARGET_HEAD

```python
TARGET_HEAD: Final[str] = '__head__'
```

Key: `webcompy.ports._remote._protocol:TARGET_HEAD` · Exports: `from webcompy.ports._remote import TARGET_HEAD`

Reserved node identifier addressing `document.head`.

### TARGET_WINDOW

```python
TARGET_WINDOW: Final[str] = '__win__'
```

Key: `webcompy.ports._remote._protocol:TARGET_WINDOW` · Exports: `from webcompy.ports._remote import TARGET_WINDOW`

Reserved target identifier addressing `window`.

### TRANSITION_PORT_KEY

```python
TRANSITION_PORT_KEY: InjectKey[TransitionPort] = InjectKey('webcompy-port-transition')
```

Key: `webcompy.ports._keys:TRANSITION_PORT_KEY` · Exports: `from webcompy.ports import TRANSITION_PORT_KEY`

Injection key for the `TransitionPort` implementation.

### TransitionPort

```python
class TransitionPort(ABC)
```

Key: `webcompy.ports._transition:TransitionPort` · Exports: `from webcompy.ports import TransitionPort`

Timing and computed-style surface for CSS class transitions.

Owns the browser APIs required by `TransitionElement`: next-frame scheduling (double `requestAnimationFrame`), real-time timeouts with cancellation, and computed-style reads. The server port reports `enabled == False` so transitions degrade to immediate mount/removal.

**Attributes:**

- `enabled`: Whether class sequences can run in this environment; `False` on the server port, where transitions are skipped.

#### Members

**`enabled`** (property)

```python
@property
def enabled(self) -> bool
```

Return whether class sequences can run in this environment.

**`get_computed_style`** (method)

```python
def get_computed_style(self, node: DOMNode) -> TransitionStyle
```

Return a read-only view of `node`'s computed style.

**Args:**

- `node`: The DOM node whose computed style is requested.

**Returns:** A style view exposing `get_property_value(name)`.

**`resolve_computed_style`** (async_method)

```python
async def resolve_computed_style(self, node: DOMNode) -> TransitionStyle
```

Asynchronously resolve `node`'s computed style when required.

**Args:**

- `node`: The DOM node whose computed style is requested.

**Returns:** A style view exposing `get_property_value(name)`.

**`schedule_next_frame`** (method)

```python
def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]
```

Run `callback` after the next animation frame.

**Args:**

- `callback`: Zero-argument callable to execute.

**Returns:** A cancel function; calling it prevents `callback` from running.

**`schedule_timeout`** (method)

```python
def schedule_timeout(
    self,
    callback: Callable[[], Any],
    delay_ms: float,
) -> Callable[[], None]
```

Run `callback` after `delay_ms` milliseconds.

**Args:**

- `callback`: Zero-argument callable to execute.
- `delay_ms`: Delay in milliseconds.

**Returns:** A cancel function; calling it prevents `callback` from running.

### VALID_OPCODES

```python
VALID_OPCODES: Final[frozenset[str]] = ...
```

Key: `webcompy.ports._remote._protocol:VALID_OPCODES` · Exports: `from webcompy.ports._remote import VALID_OPCODES`

Closed set of allowed UI IR JSONL opcodes (intentionally excluding `innerHTML`).

### VirtualDOMEvent

```python
class VirtualDOMEvent:
    def __init__(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> None
```

Key: `webcompy_server.ports._virtual_dom:VirtualDOMEvent` · Exports: `from webcompy_server.ports import VirtualDOMEvent`, `from webcompy_testing import VirtualDOMEvent`

Virtual DOM event for server-side testing and rendering.

**Args:**

- `event_type`: Event type name.
- `bubbles`: Whether the event bubbles.
- `cancelable`: Whether the event is cancelable.

**Attributes:**

- `type`: Event type name.
- `bubbles`: Whether the event bubbles.
- `cancelable`: Whether the event is cancelable.
- `target`: Node the event was dispatched to, or `None`.
- `currentTarget`: Node whose listener is processing the event, or `None`.
- `defaultPrevented`: Whether `preventDefault()` was called.
- `eventPhase`: Current phase of the event flow.
- `timeStamp`: Creation time of the event in milliseconds.

#### Members

**`bubbles`** (property)

```python
@property
def bubbles(self) -> bool
```

Return whether the event bubbles.

**`cancelable`** (property)

```python
@property
def cancelable(self) -> bool
```

Return whether the event is cancelable.

**`currentTarget`** (property)

```python
@property
def currentTarget(self) -> DOMNode | None
```

Return the current event target.

**`defaultPrevented`** (property)

```python
@property
def defaultPrevented(self) -> bool
```

Return whether `preventDefault` was called.

**`eventPhase`** (property)

```python
@property
def eventPhase(self) -> int
```

Return the current event phase.

**`preventDefault`** (method)

```python
def preventDefault(self) -> None
```

Prevent the default action if the event is cancelable.

**Returns:** `None`.

**`stopPropagation`** (method)

```python
def stopPropagation(self) -> None
```

Stop event propagation.

**Returns:** `None`.

**`target`** (property)

```python
@property
def target(self) -> DOMNode | None
```

Return the event target.

**`timeStamp`** (property)

```python
@property
def timeStamp(self) -> int
```

Return the event timestamp.

**`type`** (property)

```python
@property
def type(self) -> str
```

Return the event type.

### VirtualDOMNode

```python
class VirtualDOMNode:
    def __init__(
        self,
        tag_name: str,
        *,
        node_type: int = 1,
        text_content: str | None = None,
    ) -> None
```

Key: `webcompy_server.ports._virtual_dom:VirtualDOMNode` · Exports: `from webcompy_server.ports import VirtualDOMNode`

Virtual DOM node used for server-side rendering.

**Args:**

- `tag_name`: Tag name or `#text`/`#comment` marker.
- `node_type`: DOM node type.
- `text_content`: Initial text content for text/comment nodes.

**Attributes:**

- `__webcompy_node__`: Marker flag identifying framework-created nodes; always `True` on virtual nodes.
- `__webcompy_prerendered_node__`: Marker flag for nodes adopted from pre-rendered markup; always `False` on virtual nodes.
- `nodeName`: Uppercased tag name, or `#text`/`#comment` for text and comment nodes.
- `nodeType`: DOM node type number.
- `textContent`: Concatenated descendant text content; assignment replaces all children of an element node.
- `childNodes`: Child nodes of this node.
- `parentNode`: Parent node, or `None` when unattached.
- `isConnected`: Whether the node is attached to a root document.

#### Members

**`addEventListener`** (method)

```python
def addEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Add an event listener.

**Args:**

- `event_type`: Event type.
- `handler`: Event handler.
- `options_or_capture`: Options or capture flag.

**Returns:** `None`.

**`appendChild`** (method)

```python
def appendChild(self, child: DOMNode) -> None
```

Append `child` as the last child.

**Args:**

- `child`: Node to append.

**Returns:** `None`.

**`childNodes`** (property)

```python
@property
def childNodes(self) -> DOMNodeList
```

Return the child node list.

**`dispatchEvent`** (method)

```python
def dispatchEvent(self, event: DOMEvent) -> bool
```

Dispatch `event` to this node and its ancestors.

**Args:**

- `event`: Event to dispatch.

**Returns:** `False` when `preventDefault` was called.

**`getAttribute`** (method)

```python
def getAttribute(self, name: str) -> str | None
```

Return the value of attribute `name`.

**Args:**

- `name`: Attribute name.

**Returns:** Attribute value or `None` when not present.

**`getAttributeNames`** (method)

```python
def getAttributeNames(self) -> list[str]
```

Return a list of attribute names.

**Returns:** Attribute name list.

**`hasAttribute`** (method)

```python
def hasAttribute(self, name: str) -> bool
```

Return whether attribute `name` exists.

**Args:**

- `name`: Attribute name.

**Returns:** `True` if the attribute exists.

**`insertBefore`** (method)

```python
def insertBefore(self, new_node: DOMNode, ref_node: DOMNode) -> None
```

Insert `new_node` before `ref_node`.

**Args:**

- `new_node`: Node to insert.
- `ref_node`: Reference child node.

**Returns:** `None`.

**Raises:**

- `ValueError`: If `ref_node` is not a child of this node.

**`isConnected`** (property)

```python
@property
def isConnected(self) -> bool
```

Return whether the node is connected to the document.

**`nodeName`** (property)

```python
@property
def nodeName(self) -> str
```

Return the node name.

**`nodeType`** (property)

```python
@property
def nodeType(self) -> int
```

Return the DOM node type.

**`parentNode`** (property)

```python
@property
def parentNode(self) -> DOMNode | None
```

Return the parent node.

**`remove`** (method)

```python
def remove(self) -> None
```

Remove this node from its parent.

**Returns:** `None`.

**`removeAttribute`** (method)

```python
def removeAttribute(self, name: str) -> None
```

Remove attribute `name`.

**Args:**

- `name`: Attribute name.

**Returns:** `None`.

**`removeChild`** (method)

```python
def removeChild(self, child: DOMNode) -> None
```

Remove `child` from this node.

**Args:**

- `child`: Child to remove.

**Returns:** `None`.

**Raises:**

- `ValueError`: If `child` is not a child of this node.

**`removeEventListener`** (method)

```python
def removeEventListener(
    self,
    event_type: str,
    handler: Any,
    options_or_capture: Any = False,
) -> None
```

Remove an event listener.

**Args:**

- `event_type`: Event type.
- `handler`: Event handler.
- `options_or_capture`: Options or capture flag.

**Returns:** `None`.

**`replaceChild`** (method)

```python
def replaceChild(self, new_node: DOMNode, old_node: DOMNode) -> None
```

Replace `old_node` with `new_node`.

**Args:**

- `new_node`: Replacement node.
- `old_node`: Node to replace.

**Returns:** `None`.

**Raises:**

- `ValueError`: If `old_node` is not a child of this node.

**`setAttribute`** (method)

```python
def setAttribute(self, name: str, value: str | None) -> None
```

Set attribute `name` to `value`.

**Args:**

- `name`: Attribute name.
- `value`: Attribute value or `None` for boolean attributes.

**Returns:** `None`.

**`textContent`** (property)

```python
@property
def textContent(self) -> str | None
```

Return the concatenated text content.

### WEBSOCKET_PORT_KEY

```python
WEBSOCKET_PORT_KEY: InjectKey[WebSocketPort] = InjectKey('webcompy-port-websocket')
```

Key: `webcompy.ports._keys:WEBSOCKET_PORT_KEY` · Exports: `from webcompy.ports import WEBSOCKET_PORT_KEY`

Injection key for the `WebSocketPort` implementation.

### WebSocketConnection

```python
class WebSocketConnection(ABC)
```

Key: `webcompy.ports._websocket:WebSocketConnection` · Exports: `from webcompy.ports import WebSocketConnection`

Handle for an open WebSocket connection.

Implementations wrap a single native (or fake) socket and expose the send and close operations. `send` writes one text or binary frame; `close` closes the socket and removes its listeners. The port has no component knowledge.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Close the connection and remove its listeners.

**`send`** (method)

```python
def send(self, data: str | bytes) -> None
```

Send one text or binary frame.

**Args:**

- `data`: Text (`str`) or binary (`bytes`) payload of the frame to send.

### WebSocketPort

```python
class WebSocketPort(ABC)
```

Key: `webcompy.ports._websocket:WebSocketPort` · Exports: `from webcompy.ports import WebSocketPort`

Port for WebSocket connections (callback surface).

Implementations open a connection for the given URL and optional subprotocols and deliver lifecycle transitions and received frames to the supplied callbacks. The returned handle exposes send/close. All subscriber fan-out is owned by the caller.

#### Members

**`open`** (method)

```python
def open(
    self,
    url: str,
    *,
    protocols: tuple[str, ...] = (),
    on_open: Callable[[], None],
    on_message: Callable[[str], None],
    on_binary: Callable[[bytes], None] | Callable[[], None],
    on_error: Callable[[], None],
    on_close: Callable[[int, str, bool], None],
) -> WebSocketConnection
```

Open a WebSocket connection for `url` and `protocols`.

### WORKER_PORT_KEY

```python
WORKER_PORT_KEY: InjectKey[WorkerPort] = InjectKey('webcompy-port-worker')
```

Key: `webcompy.ports._keys:WORKER_PORT_KEY` · Exports: `from webcompy.ports import WORKER_PORT_KEY`

Injection key for the `WorkerPort` implementation.

### WorkerAsyncSchedulerPort

```python
class WorkerAsyncSchedulerPort(AsyncSchedulerPort):
    def __init__(self) -> None
```

Key: `webcompy.ports._remote._async_scheduler:WorkerAsyncSchedulerPort` · Exports: `from webcompy.ports._remote import WorkerAsyncSchedulerPort`

`AsyncSchedulerPort` scheduling tasks on the active asyncio loop.

Honors `render=True` versus `render=False` scoping so initial hydration only awaits render tasks without blocking on background event-stream or WebSocket pumps.

#### Members

**`await_pending`** (async_method)

```python
async def await_pending(self, *, only_render: bool = False) -> None
```

Drain currently tracked tasks, optionally filtering to `render=True` tasks.

**Args:**

- `only_render`: When `True`, await only tasks scheduled with `render=True` and return without waiting on non-render tasks.

**`schedule`** (method)

```python
def schedule(
    self,
    coro: Coroutine[Any, Any, Any],
    *,
    render: bool = False,
) -> asyncio.Task[Any]
```

Schedule `coro` as an `asyncio.Task` and track its render flag.

**Args:**

- `coro`: Coroutine to schedule on the active event loop.
- `render`: Whether this task participates in `await_pending(only_render=True)`.

**Returns:** Created `asyncio.Task` handle.

### WorkerConnection

```python
class WorkerConnection(ABC)
```

Key: `webcompy.ports._worker:WorkerConnection` · Exports: `from webcompy.ports import WorkerConnection`

Active bidirectional messaging handle to a spawned Web Worker.

Frames consist of a serialized control string paired with an ordered tuple of detached binary buffers transferred alongside the frame.

**Attributes:**

- `noop`: Whether this connection is an SSR no-op placeholder.
- `ready`: Whether the connection is ready to exchange messages.

#### Members

**`close`** (async_method)

```python
async def close(self) -> None
```

Terminate or detach the connection and release its listeners.

**`noop`** (property)

```python
@property
def noop(self) -> bool
```

Whether this connection is an SSR no-op placeholder.

**Returns:** `True` for server no-op connections, `False` otherwise.

**`on_error`** (method)

```python
def on_error(self, callback: Callable[[Exception], None]) -> None
```

Register the callback invoked when the worker reports a fatal error.

**Args:**

- `callback`: Callable receiving the error instance.

**`on_message`** (method)

```python
def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None
```

Register the callback invoked for each inbound worker frame.

**Args:**

- `callback`: Callable receiving `(payload, buffers)` tuples.

**`on_peer_release`** (method)

```python
def on_peer_release(self, handler: Callable[[str], None]) -> None
```

Register a handler invoked when a worker releases a peer lease.

**Args:**

- `handler`: Callback receiving the released `lease_id` string.

**`on_peer_request`** (method)

```python
def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None
```

Register a handler invoked for inbound peer channel requests.

**Args:**

- `handler`: Callback receiving each `PeerChannelRequest` from the connected worker.

**`ready`** (property)

```python
@property
def ready(self) -> bool
```

Whether the worker connection is ready to exchange messages.

**Returns:** `True` while connected and open, `False` once closed.

**`reject_peer_request`** (method)

```python
def reject_peer_request(self, req_id: int, error: str) -> None
```

Notify the connected worker that a peer channel request failed.

**Args:**

- `req_id`: Request correlation identifier from the originating `PeerChannelRequest`.
- `error`: Failure message reported to the requesting worker.

**`send`** (method)

```python
def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None
```

Send an encoded frame paired with optional transferable buffers.

**Args:**

- `payload`: Serialized JSON frame payload string.
- `buffers`: Ordered binary buffers referenced by the payload.

### WorkerDescriptor

```python
class WorkerDescriptor(Protocol)
```

Key: `webcompy.ports._worker:WorkerDescriptor` · Exports: `from webcompy.ports import WorkerDescriptor`

Minimal structural description of a Web Worker target.

Allows port implementations to spawn workers without importing concrete worker definition classes from the worker runtime subpackage. Custom implementations may optionally expose a boolean `inherit_config` attribute (defaulting to `True` when omitted).

**Attributes:**

- `name`: Logical unique name identifying the worker.
- `script`: Worker entry script URL or path, if configured.
- `entrypoint`: Dotted import specification of the worker handler module.
- `config`: Optional PyScript worker configuration mapping.

#### Members

**`config`** (property)

```python
@property
def config(self) -> Mapping[str, Any] | None
```

Return the optional PyScript configuration mapping.

**`entrypoint`** (property)

```python
@property
def entrypoint(self) -> str
```

Return the worker entrypoint module specification.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the logical unique name of the worker.

**`script`** (property)

```python
@property
def script(self) -> str | None
```

Return the worker entry script URL or `None` if unset.

### WorkerFFIPort

```python
class WorkerFFIPort(FFIPort)
```

Key: `webcompy.ports._remote._ffi:WorkerFFIPort` · Exports: `from webcompy.ports._remote import WorkerFFIPort`

Pure-Python `FFIPort` pass-through used inside worker render contexts.

#### Members

**`assign`** (method)

```python
def assign(self, target: Any, source: Any) -> None
```

Update `target` mapping with entries from `source`.

**Args:**

- `target`: Destination mapping.
- `source`: Source mapping.

**`create_proxy`** (method)

```python
def create_proxy(self, obj: Any) -> Any
```

Return `obj` unchanged because worker shadow DOM stores Python callables directly.

**Args:**

- `obj`: Python callable or object.

**Returns:** `obj` unchanged.

**`destroy_proxy`** (method)

```python
def destroy_proxy(self, proxy: Any) -> None
```

No-op because worker shadow DOM does not allocate FFI event proxies.

**Args:**

- `proxy`: Previously returned callable or proxy object.

**`is_none`** (method)

```python
def is_none(self, obj: Any) -> bool
```

Return whether `obj` is `None`.

**Args:**

- `obj`: Value to inspect.

**Returns:** `True` when `obj is None`.

**`to_js`** (method)

```python
def to_js(self, obj: Any) -> Any
```

Return `obj` unchanged inside the worker FFI port.

**Args:**

- `obj`: Python object.

**Returns:** `obj` unchanged.

### WorkerPort

```python
class WorkerPort(ABC)
```

Key: `webcompy.ports._worker:WorkerPort` · Exports: `from webcompy.ports import WorkerPort`

Port interface for spawning Web Worker connections.

**Attributes:**

- `noop`: Whether this port operates as an SSR no-op placeholder.

#### Members

**`bridge_peer`** (method)

```python
def bridge_peer(
    self,
    caller: WorkerConnection,
    target: WorkerConnection,
    *,
    req_id: int,
    lease_id: str | None = None,
) -> None
```

Bridge a direct peer channel between `caller` and `target`.

**Args:**

- `caller`: Connected handle to the worker requesting peer access.
- `target`: Connected handle to the destination target worker.
- `req_id`: Correlation identifier originating on `caller`.
- `lease_id`: Optional broker lease identifier for dedicated channels.

**Raises:**

- `NotImplementedError`: When a concrete port does not support peer-to-peer channel bridging.

**`spawn`** (async_method)

```python
async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection
```

Spawn or connect to a worker described by `worker`.

**Args:**

- `worker`: Descriptor specifying worker identity, script, and config.

**Returns:** An open `WorkerConnection` ready for messaging.

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Server guides: [CLI Reference](/documents/server/cli-reference), [Project Configuration](/documents/server/project-configuration), [ASGI Integration](/documents/server/asgi-integration), and [Serving Modes](/documents/server/serving-modes).
- Advanced guides: [Middleware](/documents/advanced/middleware), [RPC Contracts](/documents/advanced/rpc-contracts), [RPC](/documents/advanced/rpc), [SSR & SSG](/documents/advanced/ssr-and-ssg), [Hydration & Data Transfer](/documents/advanced/hydration-and-transfer), and [Progressive Web App](/documents/advanced/pwa).
<!-- author:end:see-also -->
