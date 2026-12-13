# Spec Delta

## MODIFIED Requirements

### Requirement: `BrowserResourcePort` reads resources from the hydration payload, then fetches from the resource endpoint

`webcompy/ports/_browser/_resource.py` SHALL provide `class BrowserResourcePort(base_url: str, *, resource_version: str | None = None)` inheriting from `ResourcePort` and usable in any live client environment (`is_live_client() == True`, covering both main-thread `pyscript` and `WorkerAppRenderContext` in `micropython-worker` mode). Both `load_text` and `load_bytes` SHALL:

1. Validate the path format (reject empty path, absolute path, `..` segments).
2. Read `RESOURCE_DATA_KEY` from the DI scope (`InjectKey[dict[str, str]]`, base64-encoded bytes keyed by package-relative path). If the path is present, decode and return the content (text or bytes based on the called method).
3. Return cached bytes from `_preloaded` when already fetched during the session.
4. Otherwise, fetch `GET {base_url}_webcompy-resource/{path}` (appending `?v={resource_version}` when `resource_version` is non-empty) via the active `FetchPort` (`BrowserFetchPort` or `WorkerFetchPort`), coalescing concurrent in-flight fetches for the same path into a single `FetchPort.fetch()` request. On HTTP success, cache the fetched bytes in `_preloaded` and return the response content (text or bytes based on the called method, using `response.content` for bytes).
5. On HTTP non-2xx, missing payload entry, or fetch error, raise `ResourceNotFoundError` with a message identifying the path and the steps attempted without leaving a stale entry in `_inflight`.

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

#### Scenario: Browser and hybrid worker render contexts forward meta resource version and payload resources
- **WHEN** `<meta name="webcompy-resource-version" content="a1b2c3d4">` is present in `<head>` and hydration `resources` are embedded
- **AND** either `BrowserRenderContext` or `WorkerAppRenderContext` initializes its ports
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `BrowserResourcePort` configured with `resource_version="a1b2c3d4"`
- **AND** `inject(RESOURCE_DATA_KEY)` SHALL return the embedded resource mapping from the hydration payload
