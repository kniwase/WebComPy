# Resource Port

## Purpose

The ResourcePort provides an async, injectable abstraction for reading application resource files (HTML, CSS, Markdown, images, fonts, etc.) in both server (SSR/SSG build) and browser (CSR/initial hydration) environments. Resources are identified by package-relative POSIX paths. The browser port prefers content embedded in the hydration payload and falls back to fetching from a server endpoint.

## Requirements

### Requirement: A `ResourcePort` ABC provides async access to application resource files

The framework SHALL provide a `ResourcePort` abstract base class in `webcompy/ports/_resource.py`. The class SHALL expose two asynchronous methods:

```python
class ResourcePort(ABC):
    async def load_text(self, path: str) -> str: ...
    async def load_bytes(self, path: str) -> bytes: ...
```

`path` SHALL be a package-relative POSIX-style path (forward slashes, no leading slash, no `..` segments). Implementations SHALL raise `ResourceNotFoundError` when `path` is invalid or the resource does not exist.

#### Scenario: ABC cannot be instantiated directly
- **WHEN** a developer calls `ResourcePort()`
- **THEN** `TypeError` SHALL be raised due to the abstract `load_text` and `load_bytes` methods

#### Scenario: Successful text load returns UTF-8 decoded str
- **WHEN** `await port.load_text("templates/card.html")` is called on a port implementation with the resource available
- **THEN** the file's UTF-8 decoded text contents SHALL be returned as `str`

#### Scenario: Successful bytes load returns raw bytes
- **WHEN** `await port.load_bytes("assets/icons/star.png")` is called on a port implementation with the resource available
- **THEN** the file's raw bytes SHALL be returned as `bytes`
- **AND** no decoding SHALL be performed

#### Scenario: Resource not found
- **WHEN** `await port.load_text("missing.html")` is called and the resource does not exist
- **THEN** `ResourceNotFoundError` SHALL be raised with a message that includes the requested path

#### Scenario: Invalid path rejected
- **WHEN** `await port.load_text("/etc/passwd")` or `await port.load_text("../secret.txt")` is called
- **THEN** `ResourceNotFoundError` SHALL be raised before any filesystem, payload, or fetch access occurs

### Requirement: A `RESOURCE_PORT_KEY` is provided for DI lookup

`webcompy/ports/_keys.py` SHALL define `RESOURCE_PORT_KEY = InjectKey[ResourcePort]("webcompy-port-resource")`. The key SHALL be importable from `webcompy.ports` and SHALL be usable with both `inject()` and `provide()`.

#### Scenario: Key uniqueness
- **WHEN** `RESOURCE_PORT_KEY` is imported alongside the other port keys
- **THEN** it SHALL be a distinct `InjectKey` instance from the existing port keys

#### Scenario: Key injection
- **WHEN** `inject(RESOURCE_PORT_KEY)` is called in a `RenderContext` that has registered the port
- **THEN** the registered port instance SHALL be returned

### Requirement: `ServerResourcePort` reads resources from the application package directory on disk

`webcompy_server/ports/_resource.py` SHALL provide `class ServerResourcePort(ResourcePort)`. Its constructor SHALL accept `app_package_path: pathlib.Path`, `allow_list: frozenset[str]` (set of allow-listed package-relative paths), and `cache: bool = False`.

`async load_text(path)` SHALL resolve `path` against `app_package_path`, validate the resolved path stays inside the package directory via `realpath` containment, validate membership in the allow-list, and read with `Path.read_text(encoding="utf-8")` when `cache=False` (default) or reuse a shared in-memory byte cache across `.fresh()` clones when `cache=True`. `async load_bytes(path)` SHALL do the same with `Path.read_bytes()`.

`ServerResourcePort` SHALL additionally record every successful `(path, bytes)` read into a per-`RenderContext` accumulator exposed via a `get_recorded_resources() -> dict[str, bytes]` method (used by the SSR payload generator to populate the hydration `resources` field). Calling `.fresh()` SHALL always return a new `ServerResourcePort` with an empty per-request recording accumulator while preserving `app_package_path`, `allow_list`, and sharing the underlying read cache only when `cache=True`.

#### Scenario: Reading a server-side resource
- **WHEN** `await ServerResourcePort(app_package_path=Path("/srv/myapp"), allow_list=frozenset({"templates/card.html"})).load_text("templates/card.html")` is called
- **AND** the file `/srv/myapp/templates/card.html` exists
- **THEN** the file's UTF-8 decoded contents SHALL be returned

#### Scenario: Reading outside the allow-list raises
- **WHEN** `await port.load_text("secrets/webcompy_config.py")` is called
- **AND** `secrets/webcompy_config.py` is not in the allow-list
- **THEN** `ResourceNotFoundError` SHALL be raised without touching the filesystem

#### Scenario: Path traversal rejected
- **WHEN** `await port.load_text("../escape.txt")` is called
- **THEN** `ResourceNotFoundError` SHALL be raised before any filesystem access

#### Scenario: Reads are not cached
- **WHEN** `ServerResourcePort(..., cache=False)` (default) reads the same path twice and the file is modified on disk between calls
- **THEN** the second call SHALL return the updated contents (no internal cache layer)

#### Scenario: Opt-in cache shares bytes across fresh request clones while isolating recorded payloads
- **WHEN** a `ServerResourcePort(..., cache=True)` instance reads `"a.html"` during request 1, and request 2 uses `port.fresh()` after `"a.html"` is cached and reads `"b.html"`
- **THEN** request 2's `.fresh()` clone SHALL return `"a.html"` from the shared cache without re-reading disk if requested
- **AND** request 2's `get_recorded_resources()` SHALL contain only `"b.html"` and SHALL NOT include `"a.html"` from request 1

#### Scenario: Successful loads are recorded
- **WHEN** `await port.load_text("a.html")` and `await port.load_bytes("b.png")` succeed
- **THEN** `port.get_recorded_resources()` SHALL return a dict containing both keys mapped to their raw bytes

#### Scenario: Failed loads are not recorded
- **WHEN** `await port.load_text("missing.html")` raises `ResourceNotFoundError`
- **THEN** `port.get_recorded_resources()` SHALL NOT contain `missing.html`

### Requirement: `BrowserResourcePort` reads resources from the hydration payload, then fetches from the resource endpoint

`webcompy/ports/_browser/_resource.py` SHALL provide `class BrowserResourcePort(base_url: str, *, resource_version: str | None = None)` inheriting from `ResourcePort` and usable in any live client environment (`is_live_client() == True`, covering both main-thread `pyscript` and `WorkerAppRenderContext` in `micropython-worker` mode). Both `load_text` and `load_bytes` SHALL:

1. Validate the path format (reject empty path, absolute path, `..` segments).
2. Read `RESOURCE_DATA_KEY` from the DI scope (`InjectKey[dict[str, str]]`, base64-encoded bytes keyed by package-relative path). If the path is present, decode and return the content (text or bytes based on the called method).
3. Return cached bytes from `_preloaded` when already fetched during the session.
4. Otherwise, fetch `GET {base_url}_webcompy-resource/{path}` (appending `?v={resource_version}` when `resource_version` is non-empty) via the active `FetchPort` (`BrowserFetchPort` or `WorkerFetchPort`), coalescing concurrent in-flight fetches for the same path into a single `FetchPort.fetch()` request. On HTTP success, cache the fetched bytes in `_preloaded` and return the response content (text or bytes based on the called method, using `response.content` for bytes).
5. On HTTP non-2xx, missing payload entry, or fetch error, raise `ResourceNotFoundError` with a message identifying the path and the steps attempted without leaving a stale entry in `_inflight`.

#### Scenario: Embedded resource returned from payload
- **WHEN** `BrowserResourcePort(base_url)` is constructed inside a `RenderContext` where `RESOURCE_DATA_KEY` is provided with `{"templates/card.html": base64("...")}`
- **AND** `await port.load_text("templates/card.html")` is called
- **THEN** the embedded decoded content SHALL be returned
- **AND** no fetch SHALL be issued

#### Scenario: Embedded bytes returned from payload
- **WHEN** `RESOURCE_DATA_KEY` is provided with `{"icons/star.png": base64(raw_bytes)}`
- **AND** `await port.load_bytes("icons/star.png")` is called
- **THEN** the decoded raw bytes SHALL be returned

#### Scenario: Resource not in payload triggers fetch
- **WHEN** `RESOURCE_DATA_KEY` does not contain `"templates/late.html"`
- **AND** `await port.load_text("templates/late.html")` is called
- **THEN** a GET request SHALL be issued to `{base_url}_webcompy-resource/templates/late.html` (or `{base_url}_webcompy-resource/templates/late.html?v={resource_version}` when `resource_version` is set)
- **AND** on HTTP 200, the response body SHALL be returned as text

#### Scenario: Versioned resource URL appends cache-busting query string
- **WHEN** `BrowserResourcePort("/", resource_version="a1b2c3d4")` fetches `"documents/guide.md"` not present in `RESOURCE_DATA_KEY`
- **THEN** `FetchPort.fetch()` SHALL be requested with `"/_webcompy-resource/documents/guide.md?v=a1b2c3d4"`

#### Scenario: Fetch failure raises ResourceNotFoundError
- **WHEN** the fetched endpoint returns HTTP 404 or the fetch raises
- **THEN** `ResourceNotFoundError` SHALL be raised
- **AND** the message SHALL indicate both the payload miss and the fetch failure

#### Scenario: Browser environment required
- **WHEN** `BrowserResourcePort()` is instantiated when `is_live_client()` is `False` (non-browser runtime without an active `WorkerAppRenderContext`)
- **THEN** a clear exception SHALL be raised indicating the port is browser-only

#### Scenario: Embedded resource returned from payload in main-thread and hybrid worker contexts
- **WHEN** `BrowserResourcePort(base_url)` is constructed inside a `BrowserRenderContext` or `WorkerAppRenderContext` where `RESOURCE_DATA_KEY` is provided with `{"templates/card.html": base64("...")}`
- **AND** `await port.load_text("templates/card.html")` is called
- **THEN** the embedded decoded content SHALL be returned
- **AND** no network fetch SHALL be issued

#### Scenario: Resource not in payload triggers versioned fetch directly from the active client context
- **WHEN** `BrowserResourcePort("/", resource_version="a1b2c3d4")` fetches `"documents/guide.md"` not present in `RESOURCE_DATA_KEY` inside `BrowserRenderContext` or `WorkerAppRenderContext`
- **THEN** `FetchPort.fetch()` SHALL be requested with `"/_webcompy-resource/documents/guide.md?v=a1b2c3d4"` directly from that context with zero main-thread relay
- **AND** on HTTP 200, the response body SHALL be cached and returned

#### Scenario: Live client environment required
- **WHEN** `BrowserResourcePort("/")` is instantiated when `is_live_client()` is `False` (non-browser server runtime without an active `WorkerAppRenderContext`)
- **THEN** `WebComPyException` SHALL be raised indicating the port requires a live client environment

### Requirement: `RenderContext` provides the appropriate `ResourcePort` implementation

`ServerRenderContext._register_ports` SHALL read `app._server_resource_port` (populated by `configure_server_context(app, *, resource_port=...)`); when non-`None`, it SHALL invoke `.fresh()` if available to isolate per-request resource recording, or wrap custom `ResourcePort` implementations lacking `.fresh()` or `get_recorded_resources()` in a per-request recording adapter so loaded resources are isolated per request and collected into the hydration payload. When `None` (e.g., test helpers that don't pass `resource_port`), the key is not provided and `inject(RESOURCE_PORT_KEY, default=None)` returns `None` cleanly. Both `BrowserRenderContext._register_ports` and `WorkerAppRenderContext._register_ports` SHALL read the optional `meta[name="webcompy-resource-version"]` element's `content` attribute via `DOMPort` (from the live document or `<head>` Plan Beta snapshot, ignoring missing or whitespace-only values), provide `RESOURCE_PORT_KEY` with a `BrowserResourcePort(base_url, resource_version=version)` constructed with `self._config.base_url`, and populate `RESOURCE_DATA_KEY` from the hydration payload's `resources` field if available.

#### Scenario: Server render context injection
- **WHEN** a component runs inside `ServerRenderContext`
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a request-isolated `ResourcePort` instance

#### Scenario: Custom ResourcePort without fresh or recording methods remains isolated across SSR requests
- **WHEN** a host configures `create_prebuilt_asgi_app(..., resource_port=custom_port)` using a minimal `ResourcePort` subclass that only implements `load_text` and `load_bytes`
- **AND** request 1 loads `"a.html"` while concurrent or subsequent request 2 loads `"b.html"`
- **THEN** request 1's hydration payload SHALL contain `"a.html"` only and request 2's hydration payload SHALL contain `"b.html"` only

#### Scenario: Browser render context injection
- **WHEN** a component runs inside `BrowserRenderContext`
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `BrowserResourcePort`
- **AND** `inject(RESOURCE_DATA_KEY)` SHALL return the embedded resource dict from the hydration payload

#### Scenario: Browser render context forwards meta resource version
- **WHEN** `<meta name="webcompy-resource-version" content="a1b2c3d4">` is present in the document head
- **AND** `BrowserRenderContext` initializes its ports
- **THEN** the provided `BrowserResourcePort` SHALL be configured with `resource_version="a1b2c3d4"`

#### Scenario: Browser and hybrid worker render contexts forward meta resource version and payload resources
- **WHEN** `<meta name="webcompy-resource-version" content="a1b2c3d4">` is present in `<head>` and hydration `resources` are embedded
- **AND** either `BrowserRenderContext` or `WorkerAppRenderContext` initializes its ports
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `BrowserResourcePort` configured with `resource_version="a1b2c3d4"`
- **AND** `inject(RESOURCE_DATA_KEY)` SHALL return the embedded resource mapping from the hydration payload

### Requirement: `load_text` and `load_bytes` are public async helpers exported from `webcompy`

`webcompy.resources.load_text(source: str | pathlib.Path) -> str` and `webcompy.resources.load_bytes(source: str | pathlib.Path) -> bytes` SHALL be async helpers that:

1. Accept either a `str` (used as-is) or a `pathlib.Path` (converted to POSIX-style relative path via `.as_posix()` if the path is relative, or rejected if absolute).
2. Reject paths containing `..` segments before delegating to the port.
3. Internally `inject(RESOURCE_PORT_KEY)` to retrieve the port.
4. Call `await port.load_text(path)` / `await port.load_bytes(path)` and return the result.
5. Raise `WebComPyException` with a clear message if no `RESOURCE_PORT_KEY` is available in the current DI scope.

The functions SHALL also be re-exported from `webcompy` (top-level package) as `load_text` and `load_bytes` for convenience.

#### Scenario: Helper with str path
- **WHEN** `await load_text("templates/card.html")` is called from inside an async component setup with a configured `ResourcePort`
- **THEN** the equivalent of `await port.load_text("templates/card.html")` SHALL be executed
- **AND** the returned string SHALL be passed to `render_template` (the caller's responsibility)

#### Scenario: Helper with relative pathlib.Path
- **WHEN** `await load_text(Path("templates") / "card.html")` is called
- **THEN** the path SHALL be normalized to POSIX form `"templates/card.html"` before being passed to the port

#### Scenario: Helper with absolute pathlib.Path is rejected
- **WHEN** `await load_text(Path("/etc/templates/card.html"))` is called
- **THEN** `WebComPyException` SHALL be raised before contacting the port

#### Scenario: Missing ResourcePort raises WebComPyException
- **WHEN** `await load_text("templates/card.html")` is called outside a `RenderContext` (no `RESOURCE_PORT_KEY` in scope)
- **THEN** `WebComPyException` SHALL be raised with a message identifying the missing DI key

#### Scenario: Usage with render_template in async setup
- **WHEN** a component writes:
  ```python
  @define_component()
  async def Card(ctx):
      tpl = await load_text("templates/card.html")
      return render_template(tpl, locals())
  ```
- **THEN** `load_text` SHALL resolve the resource before `render_template` is called
- **AND** the resulting `Element` tree SHALL be returned identically to inline-string usage

#### Scenario: Top-level export accessible
- **WHEN** a developer writes `from webcompy import load_text, load_bytes`
- **THEN** the import SHALL succeed
- **AND** both functions SHALL be coroutines defined in `webcompy.resources`

### Requirement: Resource paths SHALL resolve identically across server and browser

The same `path: str` argument SHALL produce the same logical resource on `ServerResourcePort` and `BrowserResourcePort`. The server resolves against the configured `app_package_path`; the browser URL-fetches the same logical path. The two implementations SHOULD yield content-equal results for the same path under steady-state operation.

#### Scenario: Same path, same content
- **WHEN** `await ServerResourcePort(...).load_text("a/b.html")` returns `"<p>hi</p>"`
- **AND** `await BrowserResourcePort().load_text("a/b.html")` is called in a hydrated context where the same path is embedded in the payload
- **THEN** the browser port SHALL return `"<p>hi</p>"` (or its bytes representation)

#### Scenario: POSIX normalization
- **WHEN** a helper is called with backslash separators
- **THEN** the helper SHALL raise `WebComPyException` before reaching the port (paths are required to be POSIX-style)

### Requirement: `ResourcePort` shall provide a `preload()` operation for browser cache priming

`ResourcePort` SHALL provide an async `preload(paths)` operation that primes the client-side caches for the given resource paths without blocking rendering. In the browser, preloading SHALL resolve each resource (from the hydration payload when present, otherwise via the resource endpoint, joining any existing in-flight fetch for the same path rather than issuing a duplicate request) and retain it so that a later (or concurrent) `load_text`/`load_bytes` for the same path completes without issuing a duplicate network round trip. On the server, `preload()` SHALL be a no-op. Preload failures SHALL NOT raise to the caller; they SHALL be logged or silently dropped so that prefetching never breaks the app.

#### Scenario: Browser preload primes the cache
- **WHEN** `await port.preload(["documents/a.md"])` completes in the browser
- **AND** a component later calls `await load_text("documents/a.md")`
- **THEN** the content SHALL be served from the primed cache (or hydration payload)
- **AND** no new network request SHALL be issued at load time

#### Scenario: Concurrent preload and load coalesce into one network request
- **WHEN** `port.preload(["documents/a.md"])` is in flight in the browser and `await port.load_text("documents/a.md")` starts before the fetch completes
- **THEN** `FetchPort.fetch()` SHALL be called only once for `"documents/a.md"`
- **AND** both callers SHALL receive the completed response without duplicate network traffic

#### Scenario: Server preload is a no-op
- **WHEN** `await port.preload(["documents/a.md"])` is called during SSR
- **THEN** it SHALL complete successfully without performing I/O
- **AND** the render context's recorded resources SHALL be unaffected

#### Scenario: Preload failure is non-fatal
- **WHEN** `await port.preload(["documents/missing.md"])` is called in the browser and the resource endpoint returns an error
- **THEN** `preload()` SHALL NOT raise
- **AND** a subsequent `load_text("documents/missing.md")` SHALL raise the usual `ResourceNotFoundError`

### Requirement: `InMemoryServerResourcePort` serves embedded prebuild resources without filesystem access

`webcompy_server/ports/_resource.py` SHALL provide `class InMemoryServerResourcePort(ResourcePort)` initialized with an immutable mapping `resources: Mapping[str, bytes]` and `allow_list: frozenset[str]`. `load_text()` and `load_bytes()` SHALL validate paths identically to `ServerResourcePort` (POSIX relative path, no `..`, membership in `allow_list`), decode UTF-8 for `load_text()` (raising `ResourceNotFoundError` on decode errors or missing keys), record loaded bytes per instance into `get_recorded_resources()`, perform zero filesystem operations, and return a fresh isolated instance with shared read-only mappings on `.fresh()`.

#### Scenario: InMemoryServerResourcePort serves embedded bytes and isolates per-request recordings
- **WHEN** two requests use `.fresh()` clones of `InMemoryServerResourcePort({"a.html": b"<p>a</p>", "b.html": b"<p>b</p>"}, frozenset({"a.html", "b.html"}))`
- **THEN** request 1 loading `"a.html"` and request 2 loading `"b.html"` SHALL succeed without filesystem I/O
- **AND** each clone's `get_recorded_resources()` SHALL contain only the resource read during its request
