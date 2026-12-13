# Spec Delta

## MODIFIED Requirements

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

`ServerRenderContext._register_ports` SHALL read `app._server_resource_port` (populated by `configure_server_context(app, *, resource_port=...)`); when non-`None`, it SHALL invoke `.fresh()` if available to isolate per-request resource recording, or wrap custom `ResourcePort` implementations lacking `.fresh()` or `get_recorded_resources()` in a per-request recording adapter so loaded resources are isolated per request and collected into the hydration payload. When `None`, the key is not provided and `inject(RESOURCE_PORT_KEY, default=None)` returns `None` cleanly. Both `BrowserRenderContext._register_ports` and `WorkerAppRenderContext._register_ports` SHALL read the optional `meta[name="webcompy-resource-version"]` element's `content` attribute via `DOMPort` (from the live document or `<head>` Plan Beta snapshot, ignoring missing or whitespace-only values), provide `RESOURCE_PORT_KEY` with a `BrowserResourcePort(base_url, resource_version=version)` constructed with `self._config.base_url`, and populate `RESOURCE_DATA_KEY` from the hydration payload's `resources` field if available.

#### Scenario: Server render context injection
- **WHEN** a component runs inside `ServerRenderContext` configured with a `resource_port`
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
