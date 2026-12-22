# Spec Delta

## ADDED Requirements

### Requirement: A `ResourcePort` ABC provides async access to application resource files [REQ-RESPORT-001]

- **Boundary**: `contract`

`ResourcePort` SHALL define async `load_text(path) -> str` and async `load_bytes(path) -> bytes` for package-relative POSIX paths with no leading slash and no `..` segment. Implementations SHALL raise `ResourceNotFoundError` naming the path for invalid paths and unavailable resources.

#### Scenario: [Contract] ABC cannot be instantiated directly

- **WHEN** a developer calls `ResourcePort()`
- **THEN** `TypeError` SHALL be raised

#### Scenario: [Contract] Successful text load returns UTF-8 decoded str

- **WHEN** `await port.load_text("templates/card.html")` succeeds
- **THEN** the resource SHALL be returned as UTF-8 decoded `str`

#### Scenario: [Contract] Successful bytes load returns raw bytes

- **WHEN** `await port.load_bytes("assets/icons/star.png")` succeeds
- **THEN** the raw bytes SHALL be returned with no decoding

#### Scenario: [Contract] Resource not found

- **WHEN** `await port.load_text("missing.html")` targets a missing resource
- **THEN** `ResourceNotFoundError` SHALL be raised with the requested path in the message

#### Scenario: [Contract] Invalid path rejected

- **WHEN** a port receives `"/etc/passwd"` or `"../secret.txt"`
- **THEN** `ResourceNotFoundError` SHALL be raised before payload, fetch, or filesystem access

### Requirement: A `RESOURCE_PORT_KEY` is provided for DI lookup [REQ-RESPORT-002]

- **Boundary**: `api`

`RESOURCE_PORT_KEY` SHALL be an `InjectKey[ResourcePort]` importable from `webcompy.ports`, distinct from every other port key, and usable with `inject()` and `provide()` to resolve the registered `ResourcePort` instance.

#### Scenario: [API] Key uniqueness

- **WHEN** `RESOURCE_PORT_KEY` is imported alongside the other port keys
- **THEN** it SHALL be a distinct `InjectKey` instance from every other port key

#### Scenario: [API] Key injection

- **WHEN** `inject(RESOURCE_PORT_KEY)` runs in a scope that provided a port
- **THEN** the registered port instance SHALL be returned

### Requirement: `ServerResourcePort` reads resources from the application package directory on disk [REQ-RESPORT-003]

- **Boundary**: `contract`

`ServerResourcePort(app_package_path, allow_list, cache=False)` SHALL reject empty, absolute, backslash, `..`, non-allow-listed, and root-escaping paths with `ResourceNotFoundError`; read allow-listed files from `app_package_path` as UTF-8 text or raw bytes; record successful reads; and return a recording-isolated `fresh()` clone sharing cached bytes only when `cache=True`.

#### Scenario: [Contract] Reading a server-side resource

- **WHEN** `load_text("templates/card.html")` runs on a server port whose `app_package_path` contains that file and whose allow-list includes it
- **THEN** the file contents SHALL be returned as UTF-8 decoded text

#### Scenario: [Contract] Reading outside the allow-list raises

- **WHEN** a server port receives a path absent from its allow-list
- **THEN** `ResourceNotFoundError` SHALL be raised without filesystem access

#### Scenario: [Contract] Path traversal rejected

- **WHEN** a server port receives `"../escape.txt"`
- **THEN** `ResourceNotFoundError` SHALL be raised before filesystem access

#### Scenario: [Contract] Reads are not cached by default

- **WHEN** a `cache=False` server port reads one path twice and the file changes between reads
- **THEN** the second read SHALL return the updated contents

#### Scenario: [Contract] Opt-in cache shares bytes across fresh clones with isolated recordings

- **WHEN** a `cache=True` port caches `"a.html"`, a `fresh()` clone later reads `"b.html"`, and the clone is asked for `"a.html"`
- **THEN** the clone SHALL return `"a.html"` from the shared cache
- **AND** the clone recordings SHALL contain only resources loaded through the clone

#### Scenario: [Contract] Successful loads are recorded

- **WHEN** `load_text` and `load_bytes` succeed on one server port instance
- **THEN** `get_recorded_resources()` SHALL map both paths to their raw bytes

#### Scenario: [Contract] Failed loads are not recorded

- **WHEN** a load raises `ResourceNotFoundError` on a server port instance
- **THEN** `get_recorded_resources()` SHALL NOT contain the failed path

### Requirement: `load_text` and `load_bytes` are public async helpers exported from `webcompy` [REQ-RESPORT-004]

- **Boundary**: `api`

`load_text(source)` and `load_bytes(source)` SHALL accept a `str` or relative `pathlib.Path`, normalize a relative `Path` to POSIX form, reject absolute `Path` values, `..` segments, and unsupported source types with `WebComPyException`, and delegate to the `ResourcePort` resolved by `RESOURCE_PORT_KEY`, raising `WebComPyException` when none is in scope. Both SHALL be importable from `webcompy`.

#### Scenario: [API] Helper with str path

- **WHEN** `await load_text("templates/card.html")` runs with a configured `ResourcePort`
- **THEN** the port `load_text` method SHALL be called with `"templates/card.html"` and its result returned

#### Scenario: [API] Helper with relative pathlib.Path

- **WHEN** `await load_text(Path("templates") / "card.html")` runs
- **THEN** the port SHALL receive the POSIX path `"templates/card.html"`

#### Scenario: [API] Helper with absolute pathlib.Path is rejected

- **WHEN** `await load_text(Path("/etc/templates/card.html"))` runs
- **THEN** `WebComPyException` SHALL be raised before the port is contacted

#### Scenario: [API] Missing ResourcePort raises WebComPyException

- **WHEN** `await load_text("templates/card.html")` runs with no `RESOURCE_PORT_KEY` in scope
- **THEN** `WebComPyException` SHALL be raised with a message identifying the missing key

#### Scenario: [API] Usage with template rendering in async setup

- **WHEN** a component awaits `load_text("templates/card.html")` in async setup before calling `render_template`
- **THEN** the helper SHALL resolve the text before rendering and SHALL return the file contents

#### Scenario: [API] Top-level export accessible

- **WHEN** a developer imports `load_text` and `load_bytes` from `webcompy`
- **THEN** both imports SHALL succeed as async helpers

### Requirement: Resource paths SHALL resolve identically across server and browser [REQ-RESPORT-005]

- **Boundary**: `contract`

The same package-relative POSIX path SHALL identify the same logical resource on `ServerResourcePort` and `BrowserResourcePort`. When the resource is available in both environments, text results SHALL be equal `str` values and bytes results SHALL be equal `bytes` values.

#### Scenario: [Contract] Same path, same content

- **WHEN** the server port and the browser port (from its hydration payload) load `"a/b.html"`
- **THEN** both ports SHALL return `"<p>hi</p>"` as text and the same bytes via `load_bytes`

#### Scenario: [Contract] Backslash path rejected on the server

- **WHEN** the server port receives a path containing a backslash separator
- **THEN** `ResourceNotFoundError` SHALL be raised

### Requirement: `ResourcePort` shall provide a `preload()` operation for browser cache priming [REQ-RESPORT-006]

- **Boundary**: `contract`

`ResourcePort.preload(paths)` SHALL be async. The base implementation and the server ports SHALL complete without I/O, raising, or recording. The browser port SHALL prime payload or fetched bytes for each valid path without raising on individual failures, and concurrent preload and load calls for one path SHALL coalesce into one fetch.

#### Scenario: [Contract] Browser preload primes the cache

- **WHEN** browser `preload(["documents/a.md"])` completes and a later `load_text("documents/a.md")` runs
- **THEN** the content SHALL come from the payload or primed cache with no new fetch

#### Scenario: [Contract] Concurrent preload and load coalesce into one network request

- **WHEN** a browser preload for `"documents/a.md"` is in flight and `load_text` for the same path starts
- **THEN** exactly one fetch SHALL be issued for that path and both callers SHALL receive the content

#### Scenario: [Contract] Server preload is a no-op

- **WHEN** `await port.preload(["documents/a.md"])` runs on a server port
- **THEN** it SHALL complete without I/O and recordings SHALL be unaffected

#### Scenario: [Contract] Preload failure is non-fatal

- **WHEN** browser `preload(["documents/missing.md"])` targets a path whose fetch fails
- **THEN** `preload()` SHALL NOT raise and a later `load_text("documents/missing.md")` SHALL raise `ResourceNotFoundError`

### Requirement: `InMemoryServerResourcePort` serves embedded prebuild resources without filesystem access [REQ-RESPORT-007]

- **Boundary**: `contract`

`InMemoryServerResourcePort(resources, allow_list)` SHALL apply the same path validation as `ServerResourcePort`, serve allow-listed embedded bytes with no filesystem access, raise `ResourceNotFoundError` for missing keys, non-allow-listed paths, and UTF-8 decode failures, record successful loads per instance, and return a `fresh()` clone sharing the embedded bytes with empty recordings.

#### Scenario: [Contract] Embedded bytes served with isolated per-request recordings

- **WHEN** two `fresh()` clones share embedded entries `"a.html"` and `"b.html"` and each loads a different entry
- **THEN** both loads SHALL succeed with no filesystem access and each clone recordings SHALL contain only its own load

### Requirement: `BrowserResourcePort` reads resources from the hydration payload or fetches from the resource endpoint [REQ-RESPORT-008]

- **Boundary**: `contract`

`BrowserResourcePort(base_url, resource_version=None)` SHALL require a live client (`WebComPyException` otherwise), reject empty, absolute, and `..` paths, return base64 payload entries and cached bytes before fetching, and otherwise GET `{base_url}_webcompy-resource/{path}` plus `?v={resource_version}` when set, coalescing concurrent fetches and raising `ResourceNotFoundError` on fetch failure.

#### Scenario: [Contract] Embedded resource returned from payload

- **WHEN** the payload contains a base64 entry for `"templates/card.html"` and `load_text` runs
- **THEN** the decoded content SHALL be returned and no fetch SHALL be issued

#### Scenario: [Contract] Embedded bytes returned from payload

- **WHEN** the payload contains a base64 entry for `"icons/star.png"` and `load_bytes` runs
- **THEN** the decoded raw bytes SHALL be returned and no fetch SHALL be issued

#### Scenario: [Contract] Resource not in payload triggers fetch

- **WHEN** the payload lacks `"templates/late.html"` and `load_text` runs
- **THEN** a GET SHALL be issued for `{base_url}_webcompy-resource/templates/late.html` and a successful response SHALL be returned as text

#### Scenario: [Contract] Versioned resource URL appends cache-busting query string

- **WHEN** a port with `resource_version="a1b2c3d4"` fetches `"documents/guide.md"` absent from the payload
- **THEN** the fetch SHALL target `"/_webcompy-resource/documents/guide.md?v=a1b2c3d4"` for base URL `"/"`

#### Scenario: [Contract] Fetch failure raises ResourceNotFoundError

- **WHEN** the resource fetch returns a non-success status or raises
- **THEN** `ResourceNotFoundError` SHALL be raised with the path and both the payload miss and fetch failure identified

#### Scenario: [Contract] Live client environment required

- **WHEN** `BrowserResourcePort` is constructed outside a live client
- **THEN** `WebComPyException` SHALL be raised

### Requirement: `RenderContext` provides the appropriate `ResourcePort` across browser and server [REQ-RESPORT-009]

- **Boundary**: `contract`

Server rendering SHALL provide a per-request isolated `ResourcePort` from the configured server port (`fresh()` clone when available, else a recording wrapper) and no port when none is configured. Browser rendering SHALL provide a `BrowserResourcePort` for the app base URL with the host resource version when present, else a non-empty meta version, plus payload resources when present.

#### Scenario: [Contract] Server render context injection

- **WHEN** a component runs inside a server render context with a configured resource port
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a request-isolated `ResourcePort` instance

#### Scenario: [Contract] Custom ResourcePort without fresh or recording methods remains isolated across SSR requests

- **WHEN** a host configures a minimal `ResourcePort` implementing only `load_text` and `load_bytes`, and two requests load `"a.html"` and `"b.html"` respectively
- **THEN** each request hydration payload SHALL contain only the resource loaded in that request

#### Scenario: [Contract] Browser render context injection

- **WHEN** a component runs inside a browser render context
- **THEN** `inject(RESOURCE_PORT_KEY)` SHALL return a `BrowserResourcePort` and `inject(RESOURCE_DATA_KEY)` SHALL return the payload resource mapping

#### Scenario: [Contract] Browser render context forwards meta resource version

- **WHEN** a `webcompy-resource-version` meta element holds `"a1b2c3d4"`, no host resource version is present, and browser ports initialize
- **THEN** the provided `BrowserResourcePort` SHALL be configured with `resource_version="a1b2c3d4"`

## REMOVED Requirements

### Requirement: A `ResourcePort` ABC provides async access to application resource files
**Reason**: Refreshed in place with requirement ID, boundary, and scenario prefixes.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-001`).

### Requirement: A `RESOURCE_PORT_KEY` is provided for DI lookup
**Reason**: Refreshed in place with requirement ID, boundary, and scenario prefixes.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-002`).

### Requirement: `ServerResourcePort` reads resources from the application package directory on disk
**Reason**: Refreshed in place with requirement ID, boundary, scenario prefixes, and a shortened body.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-003`).

### Requirement: `load_text` and `load_bytes` are public async helpers exported from `webcompy`
**Reason**: Refreshed in place with requirement ID, boundary, and scenario prefixes.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-004`).

### Requirement: Resource paths SHALL resolve identically across server and browser
**Reason**: Refreshed in place with requirement ID, boundary, scenario prefixes, and the verified backslash rejection point.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-005`).

### Requirement: `ResourcePort` shall provide a `preload()` operation for browser cache priming
**Reason**: Refreshed in place with requirement ID, boundary, and scenario prefixes.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-006`).

### Requirement: `InMemoryServerResourcePort` serves embedded prebuild resources without filesystem access
**Reason**: Refreshed in place with requirement ID, boundary, scenario prefixes, and a shortened body.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-007`).

### Requirement: `BrowserResourcePort` reads resources from the hydration payload or fetches from the resource endpoint
**Reason**: Refreshed in place with requirement ID, boundary, scenario prefixes, and a shortened body.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-008`).

### Requirement: `RenderContext` provides the appropriate `ResourcePort` across browser and server
**Reason**: Refreshed in place with requirement ID, boundary, scenario prefixes, and the verified host version precedence.
**Migration**: See the ADDED requirement with the same title (`REQ-RESPORT-009`).
