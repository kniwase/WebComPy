# Delta Specification: resource-port

## REMOVED Requirements

### Requirement: `BrowserResourcePort` reads resources from the hydration payload, then fetches from the resource endpoint
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: `RenderContext` provides the appropriate `ResourcePort` implementation
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: `BrowserResourcePort` reads resources from the hydration payload or fetches from the resource endpoint

`webcompy/ports/_browser/_resource.py` SHALL provide `class BrowserResourcePort(base_url: str, *, resource_version: str | None = None)` inheriting from `ResourcePort` and usable in a live client environment (`is_live_client() == True`). Both `load_text` and `load_bytes` SHALL:

1. Validate the path format (reject empty path, absolute path, `..` segments).
2. Read `RESOURCE_DATA_KEY` from the DI scope (`InjectKey[dict[str, str]]`, base64-encoded bytes keyed by package-relative path). If the path is present, decode and return the content (text or bytes based on the called method).
3. Return cached bytes from `_preloaded` when already fetched during the session.
4. Otherwise, fetch `GET {base_url}_webcompy-resource/{path}` (appending `?v={resource_version}` when `resource_version` is non-empty) via the active `FetchPort` (`BrowserFetchPort`), coalescing concurrent in-flight fetches for the same path into a single `FetchPort.fetch()` request. On HTTP success, cache the fetched bytes in `_preloaded` and return the response content (text or bytes based on the called method, using `response.content` for bytes).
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

#### Scenario: Live client environment required
- **WHEN** `BrowserResourcePort("/")` is instantiated when `is_live_client()` is `False`
- **THEN** `WebComPyException` SHALL be raised indicating the port requires a live client environment

### Requirement: `RenderContext` provides the appropriate `ResourcePort` across browser and server

`ServerRenderContext._register_ports` SHALL read `app._server_resource_port` (populated by `configure_server_context(app, *, resource_port=...)`); when non-`None`, it SHALL invoke `.fresh()` if available to isolate per-request resource recording, or wrap custom `ResourcePort` implementations lacking `.fresh()` or `get_recorded_resources()` in a per-request recording adapter so loaded resources are isolated per request and collected into the hydration payload. When `None` (e.g., test helpers that don't pass `resource_port`), the key is not provided and `inject(RESOURCE_PORT_KEY, default=None)` returns `None` cleanly. `BrowserRenderContext._register_ports` SHALL read the optional `meta[name="webcompy-resource-version"]` element's `content` attribute via `DOMPort` (ignoring missing or whitespace-only values), provide `RESOURCE_PORT_KEY` with a `BrowserResourcePort(base_url, resource_version=version)` constructed with `self._config.base_url`, and populate `RESOURCE_DATA_KEY` from the hydration payload's `resources` field if available.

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
