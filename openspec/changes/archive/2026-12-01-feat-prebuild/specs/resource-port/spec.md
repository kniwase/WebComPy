# Spec Delta

## MODIFIED Requirements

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

### Requirement: `RenderContext` provides the appropriate `ResourcePort` implementation

`ServerRenderContext._register_ports` SHALL read `app._server_resource_port` (populated by `configure_server_context(app, *, resource_port=...)`); when non-`None`, it SHALL invoke `.fresh()` if available to isolate per-request resource recording, or wrap custom `ResourcePort` implementations lacking `.fresh()` or `get_recorded_resources()` in a per-request recording adapter so loaded resources are isolated per request and collected into the hydration payload. When `None` (e.g., test helpers that don't pass `resource_port`), the key is not provided and `inject(RESOURCE_PORT_KEY, default=None)` returns `None` cleanly. `BrowserRenderContext._register_ports` SHALL read the optional `meta[name="webcompy-resource-version"]` element's `content` attribute via `DOMPort` (ignoring missing or whitespace-only values), provide `RESOURCE_PORT_KEY` with a `BrowserResourcePort(base_url, resource_version=version)` constructed with the context's `self._config.base_url`, and populate `RESOURCE_DATA_KEY` from the hydration payload's `resources` field if available.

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

## ADDED Requirements

### Requirement: `InMemoryServerResourcePort` serves embedded prebuild resources without filesystem access

`webcompy_server/ports/_resource.py` SHALL provide `class InMemoryServerResourcePort(ResourcePort)` initialized with an immutable mapping `resources: Mapping[str, bytes]` and `allow_list: frozenset[str]`. `load_text()` and `load_bytes()` SHALL validate paths identically to `ServerResourcePort` (POSIX relative path, no `..`, membership in `allow_list`), decode UTF-8 for `load_text()` (raising `ResourceNotFoundError` on decode errors or missing keys), record loaded bytes per instance into `get_recorded_resources()`, perform zero filesystem operations, and return a fresh isolated instance with shared read-only mappings on `.fresh()`.

#### Scenario: InMemoryServerResourcePort serves embedded bytes and isolates per-request recordings
- **WHEN** two requests use `.fresh()` clones of `InMemoryServerResourcePort({"a.html": b"<p>a</p>", "b.html": b"<p>b</p>"}, frozenset({"a.html", "b.html"}))`
- **THEN** request 1 loading `"a.html"` and request 2 loading `"b.html"` SHALL succeed without filesystem I/O
- **AND** each clone's `get_recorded_resources()` SHALL contain only the resource read during its request
