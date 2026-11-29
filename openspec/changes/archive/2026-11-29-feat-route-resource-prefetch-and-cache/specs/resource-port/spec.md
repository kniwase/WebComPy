# Spec Delta

## MODIFIED Requirements

### Requirement: `BrowserResourcePort` reads resources from the hydration payload, then fetches from the resource endpoint

`webcompy/ports/_browser/_resource.py` SHALL provide `class BrowserResourcePort(base_url: str, *, resource_version: str | None = None)` inheriting from `ResourcePort`. Both `load_text` and `load_bytes` SHALL:

1. Validate the path format (reject empty path, absolute path, `..` segments).
2. Read `RESOURCE_DATA_KEY` from the DI scope (`InjectKey[dict[str, str]]`, base64-encoded bytes keyed by package-relative path). If the path is present, decode and return the content (text or bytes based on the called method).
3. Return cached bytes from `_preloaded` when already fetched during the session.
4. Otherwise, fetch `GET {base_url}_webcompy-resource/{path}` (appending `?v={resource_version}` when `resource_version` is non-empty) via the existing `FetchPort` (URL prefix comes from `WebComPyAppConfig.base_url`), coalescing concurrent in-flight fetches for the same path into a single `FetchPort.fetch()` request. On HTTP success, cache the fetched bytes in `_preloaded` and return the response content (text or bytes based on the called method, using `response.content` for bytes).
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
- **WHEN** `BrowserResourcePort()` is instantiated outside a PyScript/Emscripten environment (`ENVIRONMENT != "pyscript"`)
- **THEN** a clear exception SHALL be raised indicating the port is browser-only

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

### Requirement: `RenderContext` provides the appropriate `ResourcePort` implementation

`ServerRenderContext._register_ports` SHALL read `app._server_resource_port` (an optional attribute populated by `configure_server_context(app, *, resource_port=...)`); when non-`None`, it SHALL provide it via `RESOURCE_PORT_KEY`. When `None` (e.g., test helpers that don't pass `resource_port`), the key is not provided and `inject(RESOURCE_PORT_KEY, default=None)` returns `None` cleanly. `BrowserRenderContext._register_ports` SHALL read the optional `meta[name="webcompy-resource-version"]` element's `content` attribute via `DOMPort` (ignoring missing or whitespace-only values), provide `RESOURCE_PORT_KEY` with a `BrowserResourcePort(base_url, resource_version=version)` constructed with the context's `self._config.base_url`, and populate `RESOURCE_DATA_KEY` from the hydration payload's `resources` field if available.

#### Scenario: Server render context injection
- **WHEN** a component runs inside `ServerRenderContext`
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `ServerResourcePort`

#### Scenario: Browser render context injection
- **WHEN** a component runs inside `BrowserRenderContext`
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `BrowserResourcePort`
- **AND** `inject(RESOURCE_DATA_KEY)` SHALL return the embedded resource dict from the hydration payload

#### Scenario: Browser render context forwards meta resource version
- **WHEN** `<meta name="webcompy-resource-version" content="a1b2c3d4">` is present in the document head
- **AND** `BrowserRenderContext` initializes its ports
- **THEN** the provided `BrowserResourcePort` SHALL be configured with `resource_version="a1b2c3d4"`
