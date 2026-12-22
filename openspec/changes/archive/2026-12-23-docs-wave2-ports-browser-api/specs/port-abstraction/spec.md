# Spec Delta

## ADDED Requirements

### Requirement: Port ABC definitions exist [REQ-PORT-001]

- **Boundary**: `contract`

The system SHALL provide `DOMPort`, `HostPort`, `FFIPort`, `FetchPort`, `CookiePort`, and `HistoryPort` ABCs in the `webcompy.ports` package, plus each additional port ABC named in later requirements. Each ABC SHALL declare abstract methods for its concern; `HistoryPort` SHALL extend `SignalBase[str]` to hold reactive path state.

#### Scenario: [Contract] Core ABCs are importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `DOMPort`, `HostPort`, `FFIPort`, `FetchPort`, `CookiePort`, `HistoryPort`, and `DOMNode` SHALL be accessible

#### Scenario: [Contract] ABCs cannot be instantiated directly

- **WHEN** a developer attempts to instantiate any core port ABC directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

### Requirement: Browser port implementations exist [REQ-PORT-002]

- **Boundary**: `contract`

The system SHALL provide Direct Pyodide browser implementations for the core ports in the `"browser-main"` environment, with network ports also available in `"browser-worker"`. `BrowserDOMPort` SHALL return native nodes satisfying `DOMNode`, `BrowserFFIPort` SHALL use Pyodide FFI, and `BrowserHistoryPort` popstate cleanup SHALL run from `__del__`.

#### Scenario: [Contract] BrowserDOMPort creates real DOM elements

- **WHEN** `BrowserDOMPort.create_element("div")` is called in the `"browser-main"` environment
- **THEN** a native browser `HTMLDivElement` SHALL be returned
- **AND** `create_text_node("hello")` SHALL return a native browser `Text` node satisfying `DOMNode` structurally

#### Scenario: [Contract] BrowserFFIPort uses Pyodide FFI

- **WHEN** `BrowserFFIPort.create_proxy(some_func)` is called
- **THEN** the Pyodide FFI `create_proxy` function SHALL be invoked with `some_func`

#### Scenario: [Contract] BrowserHistoryPort reads from window.location

- **WHEN** a `BrowserHistoryPort` is constructed in `"browser-main"` with `mode="history"`
- **THEN** its `value` SHALL equal the normalized current `window.location` path and search string

#### Scenario: [Contract] Discarded BrowserHistoryPort removes its popstate listener

- **WHEN** a `BrowserHistoryPort` becomes unreachable and `__del__` runs
- **THEN** the window `popstate` listener SHALL be removed and its proxy SHALL be destroyed

### Requirement: Server port implementations shall provide equivalent behavior [REQ-PORT-003]

- **Boundary**: `contract`

Server ports SHALL match browser port signatures and return types. `ServerDOMPort` SHALL build `VirtualDOMNode` trees, resolve `query_selector` against its attached document, return `None` from `get_element_by_id`, and make `set_title` a no-op. The server host port SHALL execute macro-task callbacks synchronously.

#### Scenario: [Contract] ServerDOMPort creates elements for virtual tree

- **WHEN** `ServerDOMPort.create_element("div")` is called on the server
- **THEN** a `VirtualDOMNode` SHALL be returned with `nodeName == "DIV"` and `nodeType == 1`

#### Scenario: [Contract] ServerDOMPort serializes virtual tree to HTML

- **WHEN** `ServerDOMPort.render_html(root)` is called on a virtual tree
- **THEN** an HTML string SHALL be returned with text escaped and void elements serialized without a closing tag

#### Scenario: [Contract] ServerDOMPort resolves selectors after document assembly

- **WHEN** a render context virtual document has been assembled and attached to the port and `query_selector("body")` is called
- **THEN** the body node of that document SHALL be returned, or `None` when no document is attached or nothing matches

#### Scenario: [Contract] ServerDOMPort raises for unsupported selector syntax

- **WHEN** `query_selector("div:hover")` is called on the server
- **THEN** `ValueError` SHALL be raised for the unsupported pseudo-class syntax

#### Scenario: [Contract] ServerFetchPort uses httpx

- **WHEN** `ServerFetchPort.fetch("https://example.com/api")` is called
- **THEN** an `httpx` request SHALL be sent and a `Response` object SHALL be returned

#### Scenario: [Contract] ServerHistoryPort stores path internally

- **WHEN** a `ServerHistoryPort` is constructed with `mode="history"` and `initial_path="/test"`
- **THEN** the port `value` SHALL be `"/test"`

#### Scenario: [Contract] Server host port macro tasks run synchronously

- **WHEN** `schedule_macro_task(callback)` is called on the server host port
- **THEN** `callback` SHALL have run before `schedule_macro_task` returns

### Requirement: ServerCookiePort shall emit Set-Cookie headers during SSR [REQ-PORT-004]

- **Boundary**: `contract`

`ServerCookiePort.set()` SHALL retain `max_age`, `expires`, `path`, `domain`, `secure`, `httponly`, and `samesite` for each write, accumulated per render context and emitted as `Set-Cookie` headers on the SSR HTML response. SSG writes SHALL be ignored with no error, and hash-mode cached shells SHALL NOT emit accumulated writes.

#### Scenario: [Contract] Cookie attributes are retained on the server

- **WHEN** `ServerCookiePort.set("session", "abc", max_age=3600, secure=True, samesite="Strict")` is called
- **THEN** the full attribute set SHALL be retained for `Set-Cookie` emission instead of being discarded

#### Scenario: [Contract] ServerCookiePort propagates attributes via Set-Cookie during SSR

- **WHEN** `set("session", "abc", max_age=3600, secure=True, samesite="Strict", httponly=True, path="/")` is called during SSR
- **THEN** the HTML page response SHALL include `Set-Cookie: session=abc` preserving `Max-Age=3600`, `Secure`, `SameSite=Strict`, `HttpOnly`, and `Path=/`

#### Scenario: [Contract] Multiple cookie writes produce multiple Set-Cookie headers

- **WHEN** two different cookies are set during one SSR request
- **THEN** the response SHALL include one `Set-Cookie` header per write, with no writes leaking between concurrent render contexts

#### Scenario: [Contract] Cookie writes during SSG are ignored

- **WHEN** `ServerCookiePort.set(...)` is called while static generation renders a page
- **THEN** no error SHALL be raised and the generated static HTML SHALL be unaffected

#### Scenario: [Contract] Cookie writes are not emitted in hash mode

- **WHEN** `ServerCookiePort.set(...)` is called during the hash-mode pre-render
- **THEN** the cached shell response SHALL NOT include a `Set-Cookie` header

#### Scenario: [Contract] ServerCookiePort.delete emits an expiring Set-Cookie during SSR

- **WHEN** `ServerCookiePort.delete("session", path="/")` is called during SSR
- **THEN** the response SHALL include a `Set-Cookie` header for `session` with `Max-Age=0` and `get()` SHALL return `None`

### Requirement: CookiePort.set() shall support expires and domain attributes [REQ-PORT-005]

- **Boundary**: `contract`

`CookiePort.set()` SHALL accept keyword-only `expires: datetime | None = None` and `domain: str | None = None`; omitting both SHALL preserve prior behavior. `BrowserCookiePort` SHALL serialize `expires` as a UTC date string, and `ServerCookiePort` SHALL retain both for `Set-Cookie` emission.

#### Scenario: [Contract] Backward compatibility for existing call sites

- **WHEN** `CookiePort.set(name, value, max_age=3600)` is called without `expires` or `domain`
- **THEN** behavior SHALL be identical to calls without those parameters

#### Scenario: [Contract] Browser port applies expires and domain

- **WHEN** `BrowserCookiePort.set("session", "abc", expires=dt, domain="example.com")` is called in the browser
- **THEN** the `document.cookie` write SHALL include `expires` as a UTC date string and `domain=example.com`

#### Scenario: [Contract] Set-Cookie preserves Expires and Domain during SSR

- **WHEN** `ServerCookiePort.set("session", "abc", expires=dt, domain="example.com")` is called during SSR
- **THEN** the `Set-Cookie` header SHALL preserve the `Expires` and `Domain` attributes

### Requirement: DI keys are defined [REQ-PORT-006]

- **Boundary**: `api`

The system SHALL define a distinct `InjectKey` for each port ABC and for the fetch middleware registry, exported from `webcompy.ports` for use with `provide()` and `inject()` in browser and server contexts.

#### Scenario: [API] Keys are importable and unique

- **WHEN** the core port keys are imported from `webcompy.ports`
- **THEN** each key SHALL be a distinct `InjectKey` instance usable with `inject()` and `provide()`

### Requirement: DOMNode Protocol methods are available [REQ-PORT-007]

- **Boundary**: `contract`

The `DOMNode` protocol SHALL structurally expose tree manipulation, attribute accessors, event listener registration, `dispatchEvent`, content properties (`textContent`, `childNodes`, `parentNode`, `nodeName`, `nodeType`), and the `__webcompy_node__` and `__webcompy_prerendered_node__` markers.

#### Scenario: [Contract] Raw JS nodes satisfy DOMNode Protocol

- **WHEN** a raw `document.createElement("div")` value is returned from `BrowserDOMPort.create_element()`
- **THEN** it SHALL satisfy `DOMNode` structurally, including `appendChild`, `setAttribute`, and `addEventListener`, with no nominal inheritance required

#### Scenario: [Contract] DOMNodeList provides length and indexing

- **WHEN** code accesses `node.childNodes` on a `DOMNode`
- **THEN** a `DOMNodeList` SHALL be returned supporting `.length` as `int` and `[index]` access returning `DOMNode`

### Requirement: Port responsibilities are scoped by browser API surface [REQ-PORT-008]

- **Boundary**: `contract`

Ports SHALL be scoped to one browser API surface: `DOMPort` to `document` operations, `HostPort` to general `window` operations, and each distinct sub-API or non-`document`/non-`window` surface to its own port. An existing port SHALL NOT absorb a surface outside its scope.

#### Scenario: [Contract] Document operations belong to DOMPort

- **WHEN** a framework operation interacts with `document` for element creation, selector queries, title, or document listeners
- **THEN** it SHALL use `DOMPort`

#### Scenario: [Contract] Window operations belong to HostPort

- **WHEN** a framework operation interacts with `window` for JS globals or `setTimeout`
- **THEN** it SHALL use `HostPort`

#### Scenario: [Contract] Specific document or window sub-APIs get their own ports

- **WHEN** a sub-API has sufficient scope to warrant independent abstraction, such as `document.cookie` or `window.location` with `window.history`
- **THEN** a dedicated port SHALL be introduced and the general port SHALL NOT absorb it

#### Scenario: [Contract] APIs outside document/window get their own ports

- **WHEN** a browser API surface belongs to neither `document` nor `window`, such as `fetch()`
- **THEN** a dedicated port SHALL be introduced for that surface

#### Scenario: [Contract] Non-web-platform concerns get their own ports

- **WHEN** a concern is a runtime bridge rather than a web platform API, such as the Python-to-JavaScript FFI bridge
- **THEN** it MAY have its own dedicated port

#### Scenario: [Contract] Scope creep is rejected

- **WHEN** a need arises for a surface that does not fit an existing port scope
- **THEN** a new port SHALL be introduced rather than extending an existing port ABC outside its scope

### Requirement: DOMPort shall provide an event factory method [REQ-PORT-009]

- **Boundary**: `contract`

`DOMPort.create_event(event_type, *, bubbles=False, cancelable=False)` SHALL return a `DOMEvent`. The browser port SHALL return a native JavaScript `Event` with the requested type and flags; the server port SHALL return a `VirtualDOMEvent` with the same type, `bubbles`, and `cancelable` values.

#### Scenario: [Contract] BrowserDOMPort creates a native JS event

- **WHEN** `BrowserDOMPort.create_event("click", bubbles=True, cancelable=True)` is called in the browser
- **THEN** a native JS `Event` SHALL be returned with `type == "click"`, `bubbles is True`, and `cancelable is True`

#### Scenario: [Contract] ServerDOMPort creates a VirtualDOMEvent

- **WHEN** `ServerDOMPort.create_event("change", bubbles=False, cancelable=False)` is called on the server
- **THEN** a `VirtualDOMEvent` SHALL be returned with `type == "change"`, `bubbles is False`, and `cancelable is False`

### Requirement: DOMPort shall provide a comment-node factory method [REQ-PORT-010]

- **Boundary**: `contract`

`DOMPort.create_comment(data)` SHALL return a comment node carrying `data`. The browser port SHALL return a native `Comment` node; the server and testing-fake ports SHALL return nodes with `nodeName == "#comment"`, `nodeType == 8`, and the data readable via `textContent`.

#### Scenario: [Contract] BrowserDOMPort creates a native comment node

- **WHEN** `BrowserDOMPort.create_comment("webcompy-teleport-anchor")` is called in `"browser-main"`
- **THEN** a native `Comment` node SHALL be returned with that data, satisfying `DOMNode` structurally

#### Scenario: [Contract] ServerDOMPort creates a virtual comment node

- **WHEN** `ServerDOMPort.create_comment("webcompy-teleport-anchor")` is called on the server
- **THEN** a `VirtualDOMNode` SHALL be returned with `nodeName == "#comment"` and `nodeType == 8`

#### Scenario: [Contract] Testing fakes provide comment-node parity

- **WHEN** `create_comment(data)` is called on a testing fake DOM port
- **THEN** a `DOMNode` SHALL be returned reporting `nodeName == "#comment"` with data readable via `textContent`

### Requirement: DOMNode Protocol shall include dispatchEvent [REQ-PORT-011]

- **Boundary**: `contract`

`DOMNode.dispatchEvent(event)` SHALL return `bool`. On a native browser node it SHALL delegate to the native `dispatchEvent`; on `VirtualDOMNode` it SHALL invoke at-target handlers synchronously and bubble to ancestors unless propagation is stopped.

#### Scenario: [Contract] dispatchEvent is callable on any DOMNode via Protocol

- **WHEN** code calls `node.dispatchEvent(event)` through the `DOMNode` protocol
- **THEN** a native browser node SHALL delegate to native dispatch and a `VirtualDOMNode` SHALL run handlers synchronously, returning `False` only after `preventDefault()`

### Requirement: DOMEvent Protocol shall be defined with the port DOM types [REQ-PORT-012]

- **Boundary**: `api`

`DOMEvent` SHALL be defined with `DOMNode` and `DOMPort` in the ports package and re-exported from the elements package. The protocol SHALL expose `type`, `bubbles`, `cancelable`, `target`, `currentTarget`, `defaultPrevented`, `eventPhase`, and `timeStamp`, plus `preventDefault()` and `stopPropagation()`.

#### Scenario: [API] DOMEvent is importable from the ports package

- **WHEN** `DOMEvent` is imported from the ports package and from the elements package re-export
- **THEN** the same `DOMEvent` protocol SHALL be available from both import locations

### Requirement: AsyncSchedulerPort shall be a port ABC in the port hierarchy [REQ-PORT-013]

- **Boundary**: `contract`

`AsyncSchedulerPort` SHALL be an ABC in `webcompy.ports` defining `schedule(coro, *, render=False)` returning `asyncio.Task` and `await_pending(*, only_render=False)` as abstract methods, following the pattern of the other port ABCs.

#### Scenario: [Contract] AsyncSchedulerPort ABC definition

- **WHEN** the port hierarchy is inspected
- **THEN** `AsyncSchedulerPort` SHALL be present in `webcompy.ports` with `schedule` and `await_pending` as abstract methods

### Requirement: BrowserAsyncSchedulerPort and ServerAsyncSchedulerPort shall implement AsyncSchedulerPort [REQ-PORT-014]

- **Boundary**: `contract`

`BrowserAsyncSchedulerPort` SHALL construct only when `ENVIRONMENT` is `"browser-main"` and SHALL raise `WebComPyException` in any other environment. `ServerAsyncSchedulerPort` SHALL implement `AsyncSchedulerPort` for server environments.

#### Scenario: [Contract] Browser port instantiation

- **WHEN** `BrowserAsyncSchedulerPort()` is constructed with `ENVIRONMENT == "browser-main"`
- **THEN** the instance SHALL be created successfully

#### Scenario: [Contract] Browser port instantiation outside browser

- **WHEN** `BrowserAsyncSchedulerPort()` is constructed when `ENVIRONMENT` is not `"browser-main"`
- **THEN** `WebComPyException` SHALL be raised

### Requirement: MarkdownPort ABC shall exist [REQ-PORT-015]

- **Boundary**: `contract`

`MarkdownPort` SHALL be an ABC in `webcompy.ports` with abstract `render(source: str) -> str`. Browser and server render contexts SHALL provide a default `MarkdownPort` under `MARKDOWN_PORT_KEY`, replaceable through `provide()`.

#### Scenario: [Contract] MarkdownPort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `MarkdownPort` SHALL be accessible

#### Scenario: [Contract] MarkdownPort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `MarkdownPort` directly
- **THEN** `TypeError` SHALL be raised due to abstract method `render`

#### Scenario: [Contract] BrowserRenderContext provides default MarkdownPort

- **WHEN** a browser render context is created and `MARKDOWN_PORT_KEY` is injected
- **THEN** a `DefaultMarkdownParser` instance SHALL be returned

#### Scenario: [Contract] ServerRenderContext provides default MarkdownPort

- **WHEN** a server render context is created and `MARKDOWN_PORT_KEY` is injected
- **THEN** a `DefaultMarkdownParser` instance SHALL be returned

#### Scenario: [Contract] Custom parser injection

- **WHEN** a user calls `app.provide(MARKDOWN_PORT_KEY, CustomParser())` and injects `MARKDOWN_PORT_KEY`
- **THEN** the custom parser instance SHALL be returned

### Requirement: HistoryPort shall expose a navigation-classification hook [REQ-PORT-016]

- **Boundary**: `contract`

`HistoryPort.set_scroll_manager(manager)` SHALL accept `None` or an object with `on_push(from_path, to_path)` and `on_pop(from_path, to_path)`. An effective `navigate()` SHALL call `on_push` exactly once after the value change, and popstate handling SHALL call `on_pop` exactly once per popstate navigation on both dispatch paths.

#### Scenario: [Contract] Push classification

- **WHEN** a scroll manager is registered and `navigate("/b")` changes the path from `"/a"`
- **THEN** `on_push("/a", "/b")` SHALL be called exactly once

#### Scenario: [Contract] Pop classification

- **WHEN** a scroll manager is registered and a popstate event moves the path from `"/b"` to `"/a"`
- **THEN** `on_pop("/b", "/a")` SHALL be called exactly once

#### Scenario: [Contract] Same-value navigation does not notify

- **WHEN** `navigate()` is called with the current path and identical state
- **THEN** neither `on_push` nor `on_pop` SHALL be called

#### Scenario: [Contract] No manager registered

- **WHEN** navigations occur with no manager registered
- **THEN** `HistoryPort` behavior SHALL be unchanged

### Requirement: HistoryPort shall own browser URL updates [REQ-PORT-017]

- **Boundary**: `contract`

`HistoryPort.push_url(path, state)` and `replace_url(path, state)` SHALL be no-ops in the base class. `BrowserHistoryPort` SHALL implement them via `history.pushState` and `history.replaceState`, applying the `#` prefix in hash mode and the `base_url` prefix in history mode, passing non-JSON-serializable `state` as `None` with a logged warning.

#### Scenario: [Contract] History-mode URL building

- **WHEN** a `BrowserHistoryPort` in history mode with `base_url="/myapp"` receives `push_url("/about", None)`
- **THEN** the browser history SHALL receive the URL `/myapp/about/`

#### Scenario: [Contract] Hash-mode URL building

- **WHEN** a `BrowserHistoryPort` in hash mode receives `push_url("/about", None)`
- **THEN** the browser history SHALL receive the URL `#/about/`

#### Scenario: [Contract] Server no-op

- **WHEN** `push_url` is called on a server history port during SSR or SSG
- **THEN** no browser API SHALL be accessed and no error SHALL occur

#### Scenario: [Contract] Redirect uses replace

- **WHEN** the navigation pipeline commits a redirect
- **THEN** `replace_url` SHALL be called instead of `push_url`

#### Scenario: [Contract] Testing fakes record URL updates

- **WHEN** `push_url` and `replace_url` are called on a testing fake history port
- **THEN** both invocations SHALL be recorded for assertions

### Requirement: CustomElementPort ABC shall exist in the port hierarchy [REQ-PORT-018]

- **Boundary**: `contract`

`CustomElementPort` SHALL be an ABC in `webcompy.ports` defining `ensure_defined`, `bind`, and `is_document_connected` for custom-element registration and per-node binding. It SHALL NOT import any component class; lifecycle and attribute callbacks SHALL be supplied as callables at bind time.

#### Scenario: [Contract] CustomElementPort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `CustomElementPort` SHALL be accessible

#### Scenario: [Contract] CustomElementPort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `CustomElementPort` directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: [Contract] Browser implementation creates native custom elements

- **WHEN** the browser `CustomElementPort` ensures a named element is defined
- **THEN** it SHALL register an `HTMLElement` subclass through `customElements.define` or a host registration function, or reuse a compatible definition
- **AND** binding a node SHALL forward lifecycle and observed-attribute reactions to the supplied callbacks

#### Scenario: [Contract] Port does not depend on the component module

- **WHEN** the custom-element port module is imported
- **THEN** it SHALL NOT import any component class

### Requirement: CustomElementPort shall expose registry conflict behavior [REQ-PORT-019]

- **Boundary**: `contract`

When a custom-element name is already defined, the browser `CustomElementPort` SHALL reuse the existing definition only when its stored definition key matches the requested definition key. A foreign or incompatible definition SHALL raise `WebComPyComponentException` and SHALL NOT be replaced.

#### Scenario: [Contract] Reusing a compatible definition

- **WHEN** two requests define the same custom element name with the same definition key
- **THEN** the existing browser definition SHALL be reused without registering a second definition

#### Scenario: [Contract] Rejecting an incompatible definition

- **WHEN** a custom element name is already defined by another library or with a different definition key
- **THEN** `WebComPyComponentException` SHALL be raised and the existing definition SHALL remain unchanged

### Requirement: EventSourcePort ABC shall exist in the port hierarchy [REQ-PORT-020]

- **Boundary**: `contract`

`EventSourcePort` SHALL be an ABC in `webcompy.ports` defining `open(url, *, events, on_open, on_message, on_error, on_close)` returning a cleanup callable. It SHALL NOT import any component class; all subscriber knowledge SHALL be supplied as callables at open time.

#### Scenario: [Contract] EventSourcePort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `EventSourcePort` SHALL be accessible

#### Scenario: [Contract] EventSourcePort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `EventSourcePort` directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: [Contract] Browser implementation wraps native EventSource

- **WHEN** the browser `EventSourcePort` opens a connection
- **THEN** it SHALL construct a native `EventSource` for the URL, register listeners for the requested event types, and forward events to the supplied callbacks
- **AND** the returned cleanup SHALL close the connection and remove the listeners

#### Scenario: [Contract] Port does not depend on the component module

- **WHEN** the event-source port module is imported
- **THEN** it SHALL NOT import any component class

### Requirement: WebSocketPort ABC shall exist in the port hierarchy [REQ-PORT-021]

- **Boundary**: `contract`

`WebSocketPort.open(url, *, protocols=(), on_open, on_message, on_binary, on_error, on_close)` SHALL return a `WebSocketConnection` exposing `send(data)` and `close()`, without importing component classes. The browser port SHALL set `binaryType` to `"arraybuffer"`, convert binary frames to `bytes`, and send `bytes` as binary frames.

#### Scenario: [Contract] WebSocketPort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `WebSocketPort` SHALL be accessible

#### Scenario: [Contract] WebSocketPort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `WebSocketPort` directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: [Contract] Browser implementation wraps native WebSocket

- **WHEN** the browser `WebSocketPort` opens a connection
- **THEN** it SHALL construct a native `WebSocket` with `binaryType == "arraybuffer"`, forward text, binary `bytes`, close, and error events, send `str` as text and `bytes` as binary, and remove listeners and destroy proxies on `close()`

#### Scenario: [Contract] Port does not depend on the component module

- **WHEN** the websocket port module is imported
- **THEN** it SHALL NOT import any component class

### Requirement: FetchPort shall provide a streaming request capability [REQ-PORT-022]

- **Boundary**: `contract`

`FetchPort.stream(url, *, method="GET", headers=None, body=None)` SHALL return a `FetchStream` exposing `status_code`, `headers`, and `ok` before body consumption. Iteration SHALL yield text chunks concatenating to the full body and finish with `StopAsyncIteration`; `close()` SHALL be idempotent. The default `stream()` SHALL delegate to `fetch()` as a single chunk.

#### Scenario: [Contract] Response metadata is available before body consumption

- **WHEN** `fetch_port.stream("/data")` returns a `FetchStream`
- **THEN** `status_code`, `headers`, and `ok` SHALL be readable before any iteration step

#### Scenario: [Contract] Chunks concatenate to the full body

- **WHEN** a `FetchStream` yields `"hel"`, `"lo wor"`, and `"ld"`
- **THEN** their concatenation SHALL equal `"hello world"` and the iterator SHALL then raise `StopAsyncIteration`

#### Scenario: [Contract] Default implementation degrades to a single chunk

- **WHEN** a `FetchPort` does not override `stream()` and `fetch()` returns body text `"abc"`
- **THEN** `stream()` SHALL yield exactly one chunk equal to `"abc"`

#### Scenario: [Contract] close aborts and is idempotent

- **WHEN** `close()` is called on a `FetchStream` mid-iteration and then called again
- **THEN** the underlying request SHALL be aborted, iteration SHALL finish with no further chunks, and the second call SHALL NOT raise

### Requirement: The browser FetchPort shall stream incrementally with abort support [REQ-PORT-023]

- **Boundary**: `contract`

The browser `FetchPort` SHALL override `stream()` to read the response `ReadableStream` incrementally with a streaming UTF-8 decoder, so a multi-byte character split across chunks reassembles correctly. `close()` SHALL abort via the abort controller and cancel the reader, passing method, headers, and body unchanged.

#### Scenario: [Contract] Multi-byte characters split across chunks are preserved

- **WHEN** the browser stream delivers the UTF-8 bytes of `"こんにちは"` split between two chunks inside a code point
- **THEN** the decoded chunks SHALL reassemble the string without corruption

#### Scenario: [Contract] close aborts the fetch and cancels the reader

- **WHEN** `close()` is called on a browser `FetchStream` while the body is still streaming
- **THEN** the fetch SHALL be aborted via its abort signal and the body reader SHALL be cancelled

### Requirement: FetchPort shall accept text and binary request bodies [REQ-PORT-024]

- **Boundary**: `contract`

`FetchPort.fetch()` and `FetchPort.stream()` SHALL accept `body` of type `str | bytes | None` and pass it to the underlying transport unchanged. Ports that cache responses SHALL derive deterministic cache keys from `bytes` body content rather than object identity.

#### Scenario: [Contract] Binary body reaches the transport unchanged

- **WHEN** `fetch_port.fetch(url, method="POST", body=b"--abc123\r\n...")` is called
- **THEN** the underlying transport SHALL receive the exact bytes passed as `body`

#### Scenario: [Contract] Text bodies continue to work

- **WHEN** `fetch_port.fetch(url, method="POST", body="hello")` is called
- **THEN** the text body SHALL reach the transport unchanged

#### Scenario: [Contract] Cache keys for bytes bodies are deterministic

- **WHEN** the same POST request with identical `bytes` body is issued twice against a caching port
- **THEN** both requests SHALL resolve to the same cache entry

### Requirement: FetchPort shall support middleware wrapping without semantic change [REQ-PORT-025]

- **Boundary**: `contract`

A concrete `FetchPort` SHALL be wrappable in a middleware chain that is itself a valid `FetchPort`, delegating `populate_from_transfer`, `get_transfer_data`, `clear_cache`, `close`, `is_self_site_url`, and the `noop` marker to the wrapped port. With no middleware registered, behavior SHALL equal the bare port.

#### Scenario: [Contract] Zero-middleware behavioral equivalence

- **WHEN** no fetch middlewares are registered and a request is issued through the installed wrapper
- **THEN** the result SHALL equal the bare port result, and a later registration SHALL affect subsequent requests

#### Scenario: [Contract] Wrapper preserves hydration transfer

- **WHEN** a wrapped server port serves self-site responses during SSR and `get_transfer_data` is called on the wrapper
- **THEN** the returned entries SHALL equal the entries the bare port would return

### Requirement: Fetch middleware DI keys shall live with port keys [REQ-PORT-026]

- **Boundary**: `contract`

`FETCH_MIDDLEWARE_KEY` and its registry type SHALL be defined with the other port keys and exported from `webcompy.ports`, so browser and server render contexts assemble fetch chains through the same registry mechanism without cross-package imports.

#### Scenario: [Contract] Browser and server parity

- **WHEN** a middleware registry is registered during render-context initialization in either context
- **THEN** both contexts SHALL assemble their chains through the same `FETCH_MIDDLEWARE_KEY` registry

### Requirement: DOMPort shall provide a static-element bulk creation hook with fallback [REQ-PORT-027]

- **Boundary**: `contract`

`DOMPort` SHALL provide a static-element creation hook whose default behavior declines the fast path, keeping custom implementations compatible. The browser port SHALL create single-text elements directly and clone cached template elements for multi-node subtrees; the server port SHALL create virtual nodes for the same hook.

#### Scenario: [Contract] Custom DOMPort without the hook falls back

- **WHEN** an element with a static subtree renders through a custom `DOMPort` that does not provide the static-element hook
- **THEN** standard child creation SHALL be used with no error

#### Scenario: [Contract] BrowserDOMPort caches templates per port instance

- **WHEN** two instances of the same multi-node static subtree render through one `BrowserDOMPort` instance
- **THEN** only one template element SHALL be parsed and stored in that instance bounded cache, the second instance SHALL clone it, and a higher spec identifier SHALL NOT collide with cached templates

#### Scenario: [Contract] BrowserDOMPort creates single-text static elements directly

- **WHEN** a static element with a single text child renders through `BrowserDOMPort`
- **THEN** the element SHALL be created directly with `textContent` assigned and no template element allocated or parsed

#### Scenario: [Contract] Server-side Emscripten uses ServerDOMPort

- **WHEN** a server-side Emscripten runtime with `ENVIRONMENT == "server"` renders a static-subtree element
- **THEN** `DOM_PORT_KEY` SHALL provide `ServerDOMPort` and virtual nodes SHALL be produced without browser DOM APIs

### Requirement: WorkerPort and WorkerConnection shall abstract worker messaging without UI imports [REQ-PORT-028]

- **Boundary**: `contract`

`webcompy.ports` SHALL define `WorkerDescriptor`, `PeerChannelRequest`, `WorkerConnection`, `WorkerPort`, and `WORKER_PORT_KEY` for spawning workers and brokering peer channels. `WorkerConnection` SHALL expose `noop`, `ready`, message/error callbacks, `send()`, `close()`, and peer hooks; `bridge_peer(caller, target, *, req_id, lease_id=None)` SHALL NOT import component modules.

#### Scenario: [Contract] Spawning and closing a WorkerConnection cleans up listeners

- **WHEN** `conn = await worker_port.spawn(worker_spec)` establishes a connection and `await conn.close()` is then called
- **THEN** `conn.ready` SHALL transition from `True` to `False` and attached callbacks and proxies SHALL be detached and destroyed

#### Scenario: [Contract] BrowserWorkerPort bridges a fresh MessageChannel

- **WHEN** a spawned connection receives a `wc_peer_request` control message and the pool calls `bridge_peer(caller_conn, target_conn, req_id=req_id, lease_id=lease_id)`
- **THEN** a new browser `MessageChannel` SHALL be allocated, `port2` transferred to the target via `wc_peer_attach`, and `port1` transferred to the caller via `wc_peer_ready` carrying `req_id` and `lease_id`

#### Scenario: [Contract] ServerWorkerPort acts as a no-op port during SSR

- **WHEN** `ServerWorkerPort.spawn(worker_spec)` is called on the server
- **THEN** port and connection `noop` SHALL be `True`, no worker SHALL be spawned, and `bridge_peer()` SHALL perform no operation

### Requirement: Network Web API browser ports shall support Pyodide Web Worker global scope [REQ-PORT-029]

- **Boundary**: `contract`

`BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` SHALL be instantiable and operational in `"browser-main"` and `"browser-worker"`, resolving their Web API constructors and FFI helpers from the worker global scope when main-thread globals are absent. In `"server"` they SHALL raise `WebComPyException`.

#### Scenario: [Contract] Browser network ports operate in a Pyodide Web Worker

- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed with `ENVIRONMENT == "browser-worker"`
- **THEN** construction SHALL succeed without accessing `window` or `document`, delegating to worker global `fetch`, `WebSocket`, and `EventSource` APIs

#### Scenario: [Contract] Server environment rejects browser network ports

- **WHEN** any of the three browser network ports is constructed with `ENVIRONMENT == "server"`
- **THEN** `WebComPyException` SHALL be raised

### Requirement: StoragePort ABC shall abstract Web Storage reads, writes, removals, and cross-tab events [REQ-PORT-030]

- **Boundary**: `contract`

`StoragePort` SHALL be an ABC exposing `noop: bool = False`, `get_item(area, key)`, `set_item(area, key, value)`, `remove_item(area, key)`, and `subscribe_storage(key, callback)` returning an unsubscribe callable, with `area` as `"local"` or `"session"`. The browser port SHALL delegate to Web Storage with one shared `storage` listener per instance; the server port SHALL be a marked no-op.

#### Scenario: [Contract] StoragePort ABC cannot be instantiated directly

- **WHEN** a developer calls `StoragePort()` directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: [Contract] ServerStoragePort operates as a marked no-op

- **WHEN** `ServerStoragePort` is queried or mutated during SSR or SSG
- **THEN** `noop` SHALL be `True`, `get_item("local", "theme")` SHALL return `None`, writes and removals SHALL perform no I/O, and `subscribe_storage` SHALL return a no-op unsubscribe callable

#### Scenario: [Contract] BrowserStoragePort notifies subscribers on storage events

- **WHEN** a `storage` event arrives with a null key on a browser storage port with subscribers
- **THEN** every subscribed callback SHALL be called with the event new value, and unsubscribe SHALL detach the shared listener when the last subscriber is removed

### Requirement: BlobUrlPort ABC shall abstract Object URL creation and revocation [REQ-PORT-031]

- **Boundary**: `contract`

`BlobUrlPort` SHALL expose `noop: bool = False`, `create_object_url(data, mime_type="application/octet-stream")`, and `revoke_object_url(url)` without importing component or signal modules. The browser port SHALL create a `Blob` Object URL in live `"browser-main"` or `"browser-worker"`, treating empty bytes as a valid zero-byte `Blob`; the server port SHALL return `""` as a marked no-op.

#### Scenario: [Contract] BlobUrlPort ABC cannot be instantiated directly

- **WHEN** `BlobUrlPort()` is called directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: [Contract] ServerBlobUrlPort acts as a marked SSR no-op

- **WHEN** `ServerBlobUrlPort` is invoked during SSR or SSG
- **THEN** `noop` SHALL be `True`, `create_object_url(b"abc", "image/png")` SHALL return `""`, and `revoke_object_url("blob:x")` SHALL NOT raise

### Requirement: IndexedDBPort ABC and ServerIndexedDBPort shall exist in the port hierarchy [REQ-PORT-032]

- **Boundary**: `contract`

`webcompy.ports` SHALL define `StorageQuotaError` and `IndexedDBPort` with `noop: bool = False`, async `get`, `put`, `delete`, `keys(prefix="")`, and `clear(prefix="")`, plus `close()`. `ServerIndexedDBPort` SHALL set `noop=True`, return `None` from `get` and `[]` from `keys`, and perform no-op mutations during SSR and SSG.

#### Scenario: [Contract] ServerIndexedDBPort degrades during SSR

- **WHEN** `ServerIndexedDBPort` methods `get`, `put`, `delete`, `keys`, and `clear` are awaited during SSR
- **THEN** `noop` SHALL be `True`, `get("k")` SHALL return `None`, `keys()` SHALL return `[]`, and mutating methods SHALL complete without error

### Requirement: FetchPort SHALL provide stream_bytes returning ByteFetchStream [REQ-PORT-033]

- **Boundary**: `contract`

`FetchPort.stream_bytes(url, *, method="GET", headers=None, body=None)` SHALL return a `ByteFetchStream` exposing `status_code`, `headers`, and `ok` before consumption, with idempotent `close()` and async iteration over raw `bytes`. The default SHALL delegate to `fetch()` as a single chunk; implementations MAY stream incrementally.

#### Scenario: [Contract] stream_bytes yields raw binary chunks and aborts on close

- **WHEN** `stream_bytes("/rpc", method="POST", body=b"...")` yields arbitrary binary chunks including invalid UTF-8 and `close()` is called mid-stream
- **THEN** chunks SHALL preserve exact raw `bytes` and `close()` SHALL abort the request idempotently

### Requirement: BrowserFetchPort fetch shall use single-pass binary read for non-textual responses [REQ-PORT-034]

- **Boundary**: `contract`

`BrowserFetchPort.fetch()` SHALL use a single-pass `arrayBuffer()` read for non-textual `Content-Type` responses, without calling `clone()` or `text()` on that path, setting `Response.text` to `""` and `Response.content` to the raw bytes.

#### Scenario: [Contract] Binary Content-Type responses use single-pass arrayBuffer

- **WHEN** `BrowserFetchPort.fetch()` receives `Content-Type: application/octet-stream` with non-UTF-8 bytes
- **THEN** `clone()` and `text()` SHALL NOT be called, `arrayBuffer()` SHALL be read once into `content`, and `text` SHALL be `""`

### Requirement: DOMPort shall provide an async bounding-client-rect measurement hook across browser and server [REQ-PORT-035]

- **Boundary**: `contract`

`DOMPort.query_bounding_client_rect(node)` SHALL be async and return a `BoundingClientRect` with float values for `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left`. The browser port SHALL read the live element rectangle; the server port SHALL return all-zero float values.

#### Scenario: [Contract] Querying bounding rect on browser DOM port

- **WHEN** `await dom_port.query_bounding_client_rect(node)` is awaited on a mounted browser node
- **THEN** a `BoundingClientRect` SHALL be returned with float values reflecting the live element layout box

#### Scenario: [Contract] Querying bounding rect on server DOM port

- **WHEN** `await dom_port.query_bounding_client_rect(node)` is awaited on a virtual node
- **THEN** a `BoundingClientRect` with every value equal to `0.0` SHALL be returned

### Requirement: FilePort ABC shall abstract browser DOM event file extraction and drag payload detection [REQ-PORT-036]

- **Boundary**: `contract`

`FilePort` SHALL expose `noop: bool = False`, `extract_files(event) -> list[LocalFile]`, and `has_file_payload(event) -> bool` without importing UI or component modules. The browser port SHALL inspect `dataTransfer` and target file lists, returning `[]` when absent; the server port SHALL return `[]` and `False` as a marked no-op.

#### Scenario: [Contract] BrowserFilePort extracts files from event dataTransfer or target

- **WHEN** `BrowserFilePort.extract_files(event)` is called with an event carrying `dataTransfer.files` or `target.files`
- **THEN** a list of `LocalFile` wrappers for each `File` handle SHALL be returned

#### Scenario: [Contract] ServerFilePort acts as a marked no-op

- **WHEN** `ServerFilePort.extract_files(event)` and `has_file_payload(event)` are called during SSR
- **THEN** `noop` SHALL be `True`, the result SHALL be `[]`, and `has_file_payload` SHALL return `False`

### Requirement: DownloadPort ABC shall abstract browser client-side file downloads with safe Object URL cleanup [REQ-PORT-037]

- **Boundary**: `contract`

`DownloadPort` SHALL expose `noop: bool = False` and `trigger_download(data, filename, mime_type="application/octet-stream")`. The browser port SHALL click an `<a download>` element and defer `URL.revokeObjectURL` via a 60,000 ms timer; the server port SHALL set `noop=True` and perform no I/O.

#### Scenario: [Contract] BrowserDownloadPort triggers delayed Object URL cleanup

- **WHEN** `BrowserDownloadPort().trigger_download("col1,col2\n1,2", "out.csv", "text/csv")` is called in the browser
- **THEN** an `<a download>` click SHALL be triggered and `URL.revokeObjectURL` SHALL be deferred by the timer instead of running synchronously

## REMOVED Requirements

### Requirement: Port ABC definitions exist
**Reason**: Refreshed with a REQ-PORT identifier, a single `contract` Boundary, and the additional port ABCs named in later requirements.
**Migration**: Replaced by REQ-PORT-001 in the ADDED Requirements of this delta.

### Requirement: Browser port implementations exist
**Reason**: Refreshed to Direct Pyodide with the current three-value `ENVIRONMENT` contract, and the verified destructor-based popstate cleanup is now documented.
**Migration**: Replaced by REQ-PORT-002 in the ADDED Requirements of this delta.

### Requirement: Server port implementations shall provide equivalent behavior
**Reason**: Split into two atomic contracts: server DOM, fetch, and history equivalence, and server cookie `Set-Cookie` emission during SSR, SSG, and hash-mode serving.
**Migration**: Replaced by REQ-PORT-003 and REQ-PORT-004 in the ADDED Requirements of this delta.

### Requirement: CookiePort.set() shall support expires and domain attributes
**Reason**: Refreshed under 400 characters with a single `contract` Boundary and unchanged compatibility intent.
**Migration**: Replaced by REQ-PORT-005 in the ADDED Requirements of this delta.

### Requirement: DI keys are defined
**Reason**: Refreshed as a public typing surface: distinct exported keys for every port ABC and the fetch middleware registry, with no source path reference.
**Migration**: Replaced by REQ-PORT-006 in the ADDED Requirements of this delta.

### Requirement: DOMNode Protocol methods are available
**Reason**: Refreshed under 400 characters; the unverifiable internal cast claim is removed and structural satisfaction is the stated contract.
**Migration**: Replaced by REQ-PORT-007 in the ADDED Requirements of this delta.

### Requirement: Port responsibilities are scoped by browser API surface
**Reason**: Refreshed under 400 characters as one organizing contract, with the per-surface examples retained in scenarios.
**Migration**: Replaced by REQ-PORT-008 in the ADDED Requirements of this delta.

### Requirement: DOMPort shall provide an event factory method
**Reason**: Refreshed under 400 characters with browser and server event values retained in scenarios.
**Migration**: Replaced by REQ-PORT-009 in the ADDED Requirements of this delta.

### Requirement: DOMPort shall provide a comment-node factory method
**Reason**: Refreshed under 400 characters with browser, server, and testing-fake parity retained.
**Migration**: Replaced by REQ-PORT-010 in the ADDED Requirements of this delta.

### Requirement: DOMNode Protocol shall include dispatchEvent
**Reason**: Corrected to the verified node kinds: native browser nodes delegate to native dispatch and virtual nodes run synchronous handlers; no separate browser node wrapper class is claimed.
**Migration**: Replaced by REQ-PORT-011 in the ADDED Requirements of this delta.

### Requirement: DOMEvent Protocol shall live in ports/_dom.py
**Reason**: Retitled without a source path; the protocol is now stated as defined with the port DOM types and re-exported from the elements package, as a single `api` Boundary.
**Migration**: Replaced by REQ-PORT-012 in the ADDED Requirements of this delta.

### Requirement: AsyncSchedulerPort shall be a port ABC in the port hierarchy
**Reason**: Refreshed with the verified `render` and `only_render` keyword parameters and no source path reference.
**Migration**: Replaced by REQ-PORT-013 in the ADDED Requirements of this delta.

### Requirement: BrowserAsyncSchedulerPort and ServerAsyncSchedulerPort shall implement AsyncSchedulerPort
**Reason**: Corrected the environment gate to the current three-value `ENVIRONMENT` contract (`"browser-main"`).
**Migration**: Replaced by REQ-PORT-014 in the ADDED Requirements of this delta.

### Requirement: MarkdownPort ABC shall exist
**Reason**: Refreshed under 400 characters; render-context defaults are stated as injected `DefaultMarkdownParser` instances.
**Migration**: Replaced by REQ-PORT-015 in the ADDED Requirements of this delta.

### Requirement: HistoryPort shall expose a navigation-classification hook
**Reason**: Refreshed under 400 characters with push, pop, same-value, and no-manager intents retained.
**Migration**: Replaced by REQ-PORT-016 in the ADDED Requirements of this delta.

### Requirement: HistoryPort shall own browser URL updates
**Reason**: Refreshed under 400 characters; testing-fake recording is retained as an explicit scenario.
**Migration**: Replaced by REQ-PORT-017 in the ADDED Requirements of this delta.

### Requirement: CustomElementPort ABC shall exist in the port hierarchy
**Reason**: Refreshed under 400 characters with the verified `ensure_defined`, `bind`, and `is_document_connected` method surface.
**Migration**: Replaced by REQ-PORT-018 in the ADDED Requirements of this delta.

### Requirement: CustomElementPort shall expose registry conflict behavior
**Reason**: Corrected the reuse condition to the verified stored definition key match.
**Migration**: Replaced by REQ-PORT-019 in the ADDED Requirements of this delta.

### Requirement: EventSourcePort ABC shall exist in the port hierarchy
**Reason**: Refreshed under 400 characters with the verified `open` callback surface and cleanup contract.
**Migration**: Replaced by REQ-PORT-020 in the ADDED Requirements of this delta.

### Requirement: WebSocketPort ABC shall exist in the port hierarchy
**Reason**: Refreshed under 400 characters with text, binary, close, and error forwarding retained.
**Migration**: Replaced by REQ-PORT-021 in the ADDED Requirements of this delta.

### Requirement: FetchPort shall provide a streaming request capability
**Reason**: Refreshed under 400 characters; metadata-before-body, chunk concatenation, default single-chunk, and idempotent close intents retained.
**Migration**: Replaced by REQ-PORT-022 in the ADDED Requirements of this delta.

### Requirement: The browser FetchPort shall stream incrementally with abort support
**Reason**: Refreshed under 400 characters with incremental decoding and abort intents retained.
**Migration**: Replaced by REQ-PORT-023 in the ADDED Requirements of this delta.

### Requirement: FetchPort shall accept text and binary request bodies
**Reason**: Refreshed under 400 characters with content-derived cache keys stated explicitly.
**Migration**: Replaced by REQ-PORT-024 in the ADDED Requirements of this delta.

### Requirement: FetchPort shall support middleware wrapping without semantic change
**Reason**: Refreshed under 400 characters; internal rebuild mechanics are stated only as observable subsequent-request behavior.
**Migration**: Replaced by REQ-PORT-025 in the ADDED Requirements of this delta.

### Requirement: Fetch middleware DI keys shall live with port keys
**Reason**: Refreshed with exported-from-the-ports-package wording and no source path reference.
**Migration**: Replaced by REQ-PORT-026 in the ADDED Requirements of this delta.

### Requirement: DOMPort shall provide an internal static-element bulk creation hook with fallback
**Reason**: Retitled without the private qualifier and restated without naming the private hook symbol; fallback, template-cache, single-text, and server-environment intents are retained behaviorally.
**Migration**: Replaced by REQ-PORT-027 in the ADDED Requirements of this delta.

### Requirement: WorkerPort and WorkerConnection shall abstract worker messaging without UI imports
**Reason**: Refreshed under 400 characters with spawn, close, peer-bridging, and server no-op intents retained.
**Migration**: Replaced by REQ-PORT-028 in the ADDED Requirements of this delta.

### Requirement: Network Web API browser ports shall support Pyodide Web Worker global scope
**Reason**: Corrected environment values to the current three-value `ENVIRONMENT` contract for main-thread, worker, and server rejection cases.
**Migration**: Replaced by REQ-PORT-029 in the ADDED Requirements of this delta.

### Requirement: StoragePort ABC shall abstract Web Storage reads, writes, removals, and cross-tab events
**Reason**: Refreshed under 400 characters with the shared-listener and null-key notification intents retained in a scenario.
**Migration**: Replaced by REQ-PORT-030 in the ADDED Requirements of this delta.

### Requirement: BlobUrlPort ABC shall abstract Object URL creation and revocation
**Reason**: Refreshed under 400 characters with live-environment gating stated in three-value `ENVIRONMENT` terms.
**Migration**: Replaced by REQ-PORT-031 in the ADDED Requirements of this delta.

### Requirement: IndexedDBPort ABC and ServerIndexedDBPort shall exist in the port hierarchy
**Reason**: Refreshed under 400 characters with the server degradation scenario retained.
**Migration**: Replaced by REQ-PORT-032 in the ADDED Requirements of this delta.

### Requirement: FetchPort SHALL provide stream_bytes returning ByteFetchStream and a single-pass binary fetch fast path
**Reason**: Split into two atomic contracts: `stream_bytes` with `ByteFetchStream`, and the browser single-pass binary fetch read for non-textual responses.
**Migration**: Replaced by REQ-PORT-033 and REQ-PORT-034 in the ADDED Requirements of this delta.

### Requirement: DOMPort shall provide an async bounding-client-rect measurement hook across browser and server
**Reason**: Refreshed under 400 characters with explicit browser live-rectangle and server all-zero scenarios.
**Migration**: Replaced by REQ-PORT-035 in the ADDED Requirements of this delta.

### Requirement: FilePort ABC shall abstract browser DOM event file extraction and drag payload detection
**Reason**: Refreshed under 400 characters with an explicit server no-op scenario added for the marked-no-op contract.
**Migration**: Replaced by REQ-PORT-036 in the ADDED Requirements of this delta.

### Requirement: DownloadPort ABC shall abstract browser client-side file downloads with safe Object URL cleanup
**Reason**: Refreshed under 400 characters; deferred revocation is stated as an exact timer contract with synchronous-revocation rejection in the scenario.
**Migration**: Replaced by REQ-PORT-037 in the ADDED Requirements of this delta.
