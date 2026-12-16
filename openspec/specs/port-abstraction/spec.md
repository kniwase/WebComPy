# Port Abstraction

## Purpose

Port ABCs provide a typed, injectable abstraction layer for browser and server runtime operations (DOM manipulation, window operations, FFI bridging, HTTP fetching, cookie management, and history navigation). They replace direct access to the monolithic `browser` object, enabling testable, swappable implementations via dependency injection. Ports are organized around distinct browser API surfaces: `DOMPort` for document-level operations, `HostPort` for general window-level operations, and dedicated ports for specific sub-APIs (`CookiePort`, `HistoryPort`, `FetchPort`) or non-web-platform concerns (`FFIPort`).

## Requirements

### Requirement: Port ABC definitions exist
The system SHALL provide abstract base classes for DOM, host (window), FFI, fetch, cookie, and history operations in the `webcompy.ports` package. Each ABC SHALL declare abstract methods for its specific concern. `HistoryPort` SHALL extend `SignalBase[str]` to enable reactive path state.

#### Scenario: All ABCs are importable
- **WHEN** a developer imports `webcompy.ports`
- **THEN** all 6 port ABCs (DOMPort, HostPort, FFIPort, FetchPort, CookiePort, HistoryPort) and DOMNode are accessible

#### Scenario: ABCs cannot be instantiated directly
- **WHEN** a developer attempts to instantiate any port ABC directly
- **THEN** Python raises TypeError due to abstract methods

### Requirement: Browser port implementations exist
The system SHALL provide browser implementations for all 6 ports using `pyscript.context` and `pyscript.ffi`. These SHALL be located in `webcompy.ports._browser`.

#### Scenario: BrowserDOMPort creates real DOM elements
- **WHEN** `BrowserDOMPort.create_element("div")` is called in a PyScript environment
- **THEN** a raw browser `HTMLDivElement` is returned
- **AND** `BrowserDOMPort.create_text_node("hello")` SHALL return a raw browser `Text` node
- **AND** both SHALL satisfy the `DOMNode` Protocol structurally (no nominal inheritance required)

#### Scenario: BrowserFFIPort uses pyscript.ffi
- **WHEN** `BrowserFFIPort.create_proxy(some_func)` is called
- **THEN** `pyscript.ffi.create_proxy(some_func)` is invoked

#### Scenario: BrowserHistoryPort reads from window.location
- **WHEN** a `BrowserHistoryPort` is constructed in a PyScript environment with mode="history"
- **THEN** its `value` property returns the current `window.location.pathname`

### Requirement: Server port implementations shall provide equivalent behavior
Server port implementations SHALL provide the same method signatures and return types as browser implementations. ServerDOMPort SHALL construct a virtual DOM tree via `VirtualDOMNode` instances instead of raising exceptions. `ServerDOMPort.create_element()` SHALL return a `VirtualDOMNode`. `ServerDOMPort.create_text_node()` SHALL return a virtual text node. `ServerDOMPort.query_selector()` SHALL resolve a documented CSS selector subset against the completed virtual document tree of its render context (returning the first depth-first match, or `None` when unmatched, unsupported syntax is supplied, or no document has been attached yet — see the virtual-dom capability for the resolution contract). `ServerDOMPort.get_element_by_id()` SHALL continue to return `None`. `ServerDOMPort.set_title()` SHALL be a no-op. `ServerDOMPort.schedule_macro_task()` SHALL execute the callback synchronously.

ServerDOMPort SHALL additionally provide `render_html(node: DOMNode) -> str` for serializing virtual trees to HTML strings.

`ServerCookiePort.set()` SHALL retain the full attribute set (`max_age`, `expires`, `path`, `domain`, `secure`, `httponly`, `samesite`) associated with each cookie write. Cookie writes performed during SSR SHALL be accumulated per render context and SHALL be emitted as `Set-Cookie` response headers on the HTML page response, preserving all attributes. In hash-mode serving, the HTML shell is pre-rendered once and cached; accumulated cookie writes SHALL NOT be emitted on hash-mode responses. During SSG (`webcompy generate`), cookie writes SHALL be silently ignored (a static artifact cannot carry response headers); this SHALL NOT be treated as an error. The read path (`get()`, request `Cookie` header parsing) SHALL remain unchanged.

#### Scenario: ServerDOMPort creates elements for virtual tree
- **WHEN** `ServerDOMPort.create_element("div")` is called on the server
- **THEN** a `VirtualDOMNode` SHALL be returned instead of raising an exception
- **AND** the node SHALL have `nodeName == "DIV"` and `nodeType == 1`

#### Scenario: ServerDOMPort serializes virtual tree to HTML
- **WHEN** `ServerDOMPort.render_html(root)` is called on a virtual tree
- **THEN** a valid HTML string SHALL be returned
- **AND** void elements SHALL be self-closing and text SHALL be escaped

#### Scenario: ServerDOMPort resolves selectors after document assembly
- **WHEN** a render context's virtual document has been assembled and attached to the port
- **AND** `query_selector("body")` is called
- **THEN** the body node of that context's document SHALL be returned

#### Scenario: ServerFetchPort uses httpx
- **WHEN** `ServerFetchPort.fetch("https://example.com/api")` is called
- **THEN** an httpx request is sent and a `Response` object is returned

#### Scenario: ServerHistoryPort stores path internally
- **WHEN** a `ServerHistoryPort` is constructed with mode="history"
- **THEN** the port's `value` property returns "/test"

#### Scenario: ServerCookiePort ignores Set-Cookie attributes (current limitation)
- **WHEN** `ServerCookiePort.set(name, value, max_age=3600, secure=True, samesite="Strict")` is called on the server
- **THEN** the previous limitation documented by this scenario (attributes discarded) SHALL be considered retired
- **AND** the full attribute set SHALL be retained and emitted via `Set-Cookie` response headers, as specified by the "ServerCookiePort propagates attributes via Set-Cookie during SSR" scenario

#### Scenario: ServerCookiePort propagates attributes via Set-Cookie during SSR
- **WHEN** `ServerCookiePort.set("session", "abc", max_age=3600, secure=True, samesite="Strict", httponly=True, path="/")` is called during SSR
- **THEN** the HTML page response SHALL include a `Set-Cookie` header for `session=abc`
- **AND** the header SHALL preserve `Max-Age=3600`, `Secure`, `SameSite=Strict`, `HttpOnly`, and `Path=/`

#### Scenario: Multiple cookie writes produce multiple Set-Cookie headers
- **WHEN** two different cookies are set during a single SSR request
- **THEN** the HTML page response SHALL include one `Set-Cookie` header per cookie write
- **AND** cookie writes from concurrent render contexts SHALL NOT leak into each other's responses

#### Scenario: Cookie writes during SSG are ignored
- **WHEN** `ServerCookiePort.set(...)` is called while `webcompy generate` renders a page
- **THEN** no error SHALL be raised
- **AND** the generated static HTML SHALL be unaffected

#### Scenario: Cookie writes are not emitted in hash mode
- **WHEN** `ServerCookiePort.set(...)` is called during the hash-mode pre-render
- **THEN** the cached shell response SHALL NOT include a `Set-Cookie` header

#### Scenario: ServerCookiePort.delete() emits an expiring Set-Cookie during SSR
- **WHEN** `ServerCookiePort.delete("session", path="/")` is called during SSR
- **THEN** the HTML page response SHALL include a `Set-Cookie` header for `session` with `Max-Age=0`
- **AND** the cookie SHALL be removed from the port's read path (`get()` returns `None`)

### Requirement: CookiePort.set() shall support expires and domain attributes
`CookiePort.set()` SHALL accept keyword-only `expires: datetime | None = None` and `domain: str | None = None` parameters in addition to the existing attributes. Calls omitting them SHALL behave exactly as before this change. `BrowserCookiePort.set()` SHALL apply `expires` (formatted as a UTC date string) and `domain` to `document.cookie` alongside the existing attributes. `ServerCookiePort.set()` SHALL retain both for `Set-Cookie` emission.

#### Scenario: Backward compatibility for existing call sites
- **WHEN** `CookiePort.set(name, value, max_age=3600)` is called without `expires` or `domain`
- **THEN** behavior SHALL be identical to before this change

#### Scenario: Browser port applies expires and domain
- **WHEN** `BrowserCookiePort.set("session", "abc", expires=dt, domain="example.com")` is called in the browser
- **THEN** the `document.cookie` write SHALL include the `expires` attribute as a UTC date string and `domain=example.com`

#### Scenario: Set-Cookie preserves Expires and Domain during SSR
- **WHEN** `ServerCookiePort.set("session", "abc", expires=dt, domain="example.com")` is called during SSR
- **THEN** the HTML page response's `Set-Cookie` header SHALL preserve the `Expires` and `Domain` attributes

### Requirement: DI keys are defined
The system SHALL define DI injection keys in `webcompy.ports._keys` for all 6 ports.

#### Scenario: Keys are importable and unique
- **WHEN** all 6 port keys are imported from `webcompy.ports._keys`
- **THEN** each key is a distinct `InjectKey` instance usable with `inject()` and `provide()`

### Requirement: DOMNode Protocol methods are available
The `DOMNode` Protocol SHALL expose tree manipulation (`appendChild`, `removeChild`, `insertBefore`, `replaceChild`, `remove`), attribute methods (`setAttribute`, `getAttribute`, `removeAttribute`, `hasAttribute`, `getAttributeNames`), event methods (`addEventListener`, `removeEventListener`), content properties (`textContent`, `childNodes` (returns `DOMNodeList`), `parentNode`, `nodeName`, `nodeType`), and WebComPy markers (`__webcompy_node__`, `__webcompy_prerendered_node__`). Any object — raw JS node or `VirtualDOMNode` — that structurally satisfies these members SHALL be accepted as a `DOMNode`.

#### Scenario: Raw JS nodes satisfy DOMNode Protocol
- **WHEN** a raw `document.createElement("div")` value is returned from `BrowserDOMPort.create_element()`
- **THEN** it SHALL satisfy the `DOMNode` Protocol structurally
- **AND** the elements layer SHALL operate on it without `cast` wrappers

#### Scenario: DOMNodeList provides length and indexing
- **WHEN** code accesses `node.childNodes` on a DOMNode
- **THEN** it SHALL return a `DOMNodeList` instance
- **AND** `DOMNodeList` SHALL support `.length` (int) and `[index]` access returning `DOMNode`

### Requirement: Port responsibilities are scoped by browser API surface
Ports SHALL be organized around distinct browser API surfaces rather than arbitrary groupings. `DOMPort` SHALL handle document-level operations (`document.createElement`, `document.querySelector`, `document.title`, `document.addEventListener`). `HostPort` SHALL handle general window-level operations (JS global object access via `getattr(window, name, None)`, `window.setTimeout` for macro-task scheduling, `window.addEventListener`/`window.removeEventListener` for window event listeners). Additional port ABCs SHALL be introduced when a new category of browser API surface is identified, following MDN's classification of browser features. This ensures each port has a clear, narrow responsibility and prevents ports from becoming monolithic catch-all abstractions.

Existing ports already demonstrate this principle:
- `CookiePort` is an independent port for `document.cookie`, separate from `DOMPort`'s broader document operations.
- `HistoryPort` is an independent port for `window.location` and `window.history`, separate from `HostPort`'s general window operations.
- `FetchPort` is an independent port for the global `fetch()` API, which belongs to neither document nor window.
- `FFIPort` is an independent port for the PyScript/Emscripten Python-to-JS bridge — not a web platform API at all, but its own distinct concern.

#### Scenario: Document operations belong to DOMPort
- **WHEN** a framework operation interacts with `document` (element creation, selector queries, title, document event listeners)
- **THEN** it SHALL use `DOMPort`

#### Scenario: Window operations belong to HostPort
- **WHEN** a framework operation interacts with `window` (JS globals, `setTimeout`)
- **THEN** it SHALL use `HostPort`

#### Scenario: Specific document or window sub-APIs get their own ports
- **WHEN** a browser API surface under `document` or `window` has sufficient scope to warrant independent abstraction (e.g., `document.cookie` → `CookiePort`, `window.location` + `window.history` → `HistoryPort`)
- **THEN** a dedicated port SHALL be introduced for that sub-API
- **AND** the general port (`DOMPort` or `HostPort`) SHALL NOT absorb it

#### Scenario: APIs outside document/window get their own ports
- **WHEN** a browser API surface does not belong to `document` or `window` (e.g., `fetch()` → `FetchPort`, `navigator` in the future)
- **THEN** a dedicated port SHALL be introduced for that API surface

#### Scenario: Non-web-platform concerns get their own ports
- **WHEN** a concern is not a web platform API but a runtime bridge or tooling abstraction (e.g., PyScript/Emscripten FFI → `FFIPort`)
- **THEN** it MAY have its own dedicated port

#### Scenario: Scope creep is rejected
- **WHEN** a need arises for a browser API surface that does not fit an existing port's scope
- **THEN** a new port SHALL be introduced rather than extending an existing port
- **AND** the existing port ABCs SHALL NOT be extended with methods outside their scope

### Requirement: DOMPort shall provide an event factory method
`DOMPort.create_event(event_type: str, *, bubbles: bool = False, cancelable: bool = False) -> DOMEvent` SHALL create a DOM event object satisfying the `DOMEvent` Protocol. `BrowserDOMPort.create_event()` SHALL create a native JavaScript `Event` (via `new Event(type, {bubbles, cancelable})` or equivalent). `ServerDOMPort.create_event()` SHALL return a `VirtualDOMEvent` with the given type, bubbles, and cancelable settings.

#### Scenario: BrowserDOMPort creates a native JS event
- **WHEN** `BrowserDOMPort.create_event("click", bubbles=True, cancelable=True)` is called in the browser
- **THEN** a native JS `Event` object SHALL be returned
- **AND** `event.type` SHALL be `"click"`
- **AND** `event.bubbles` SHALL be `True`
- **AND** `event.cancelable` SHALL be `True`

#### Scenario: ServerDOMPort creates a VirtualDOMEvent
- **WHEN** `ServerDOMPort.create_event("change", bubbles=False, cancelable=False)` is called on the server
- **THEN** a `VirtualDOMEvent` with `type == "change"` SHALL be returned
- **AND** `event.bubbles` SHALL be `False`
- **AND** `event.cancelable` SHALL be `False`

### Requirement: DOMPort shall provide a comment-node factory method

`DOMPort.create_comment(data: str) -> DOMNode` SHALL create a comment node carrying the given data, as part of `DOMPort`'s document-level node-creation concern. `BrowserDOMPort.create_comment()` SHALL return a raw browser `Comment` node created via `document.createComment`. `ServerDOMPort.create_comment()` SHALL return a virtual comment node. Testing fakes SHALL provide the same signature and return a node satisfying the `DOMNode` Protocol with comment-node properties.

#### Scenario: BrowserDOMPort creates a native comment node
- **WHEN** `BrowserDOMPort.create_comment("webcompy-teleport-anchor")` is called in a PyScript environment
- **THEN** a raw browser `Comment` node SHALL be returned
- **AND** the node's data SHALL be `"webcompy-teleport-anchor"`
- **AND** the node SHALL satisfy the `DOMNode` Protocol structurally

#### Scenario: ServerDOMPort creates a virtual comment node
- **WHEN** `ServerDOMPort.create_comment("webcompy-teleport-anchor")` is called on the server
- **THEN** a `VirtualDOMNode` with `nodeName == "#comment"` and `nodeType == 8` SHALL be returned

#### Scenario: Testing fakes provide comment-node parity
- **WHEN** `create_comment(data)` is called on a testing fake DOM port
- **THEN** a node satisfying the `DOMNode` Protocol SHALL be returned
- **AND** the node SHALL report `nodeName == "#comment"` and its data SHALL be readable via `textContent`

### Requirement: DOMNode Protocol shall include dispatchEvent
`DOMNode.dispatchEvent(event: DOMEvent) -> bool` SHALL be added to the `DOMNode` Protocol. In the browser, `BrowserDOMNode.dispatchEvent()` SHALL delegate to the native JS `node.dispatchEvent()`. On the server, `VirtualDOMNode.dispatchEvent()` SHALL execute at-target and bubbling phase handler invocation per standard DOM event semantics.

#### Scenario: dispatchEvent is callable on any DOMNode via Protocol
- **WHEN** code calls `node.dispatchEvent(event)` through the `DOMNode` Protocol
- **THEN** the operation SHALL work on both `BrowserDOMNode` (delegates to native JS) and `VirtualDOMNode` (synchronous Python handler invocation)

### Requirement: DOMEvent Protocol shall live in ports/_dom.py
The `DOMEvent` Protocol SHALL be moved from `packages/webcompy/src/webcompy/elements/_dom_objs.py` to `packages/webcompy/src/webcompy/ports/_dom.py`. `packages/webcompy/src/webcompy/elements/_dom_objs.py` SHALL re-export it for backwards compatibility. The Protocol SHALL define `type`, `bubbles`, `cancelable`, `target`, `currentTarget`, `defaultPrevented`, `eventPhase`, `timeStamp`, `preventDefault()`, and `stopPropagation()`.

#### Scenario: DOMEvent is importable from ports._dom
- **WHEN** `from webcompy.ports._dom import DOMEvent` is executed
- **THEN** the `DOMEvent` Protocol SHALL be available
- **AND** `webcompy.elements._dom_objs.DOMEvent` SHALL re-export the same Protocol

### Requirement: AsyncSchedulerPort shall be a port ABC in the port hierarchy

`AsyncSchedulerPort` SHALL be an abstract base class in `packages/webcompy/src/webcompy/ports/_async_scheduler.py`, following the same pattern as `DOMPort`, `FetchPort`, `HostPort`, and other existing ports. It SHALL define `schedule(coro: Coroutine[Any, Any, Any]) -> asyncio.Task[Any]` and `await_pending(self) -> Awaitable[None]` as abstract methods.

#### Scenario: AsyncSchedulerPort ABC definition
- **WHEN** the port hierarchy is inspected
- **THEN** `AsyncSchedulerPort` SHALL be present as an ABC in the `webcompy.ports` package
- **AND** it SHALL define `schedule` and `await_pending` as abstract methods

### Requirement: BrowserAsyncSchedulerPort and ServerAsyncSchedulerPort shall implement AsyncSchedulerPort

`BrowserAsyncSchedulerPort` SHALL be defined in `packages/webcompy/src/webcompy/ports/_browser/_async_scheduler.py` and SHALL only be instantiable when `ENVIRONMENT == "pyscript"`. `ServerAsyncSchedulerPort` SHALL be defined in `packages/webcompy-server/src/webcompy_server/ports/_async_scheduler.py` and SHALL only be used in server environments.

#### Scenario: Browser port instantiation
- **WHEN** `BrowserAsyncSchedulerPort()` is constructed in the pyscript environment
- **THEN** the instance SHALL be created successfully

#### Scenario: Browser port instantiation outside browser
- **WHEN** `BrowserAsyncSchedulerPort()` is constructed in a non-pyscript environment
- **THEN** a `WebComPyException` SHALL be raised

### Requirement: MarkdownPort ABC shall exist

The system SHALL provide a `MarkdownPort` abstract base class in `webcompy.ports` with a single abstract method `render(source: str) -> str` that converts Markdown text to HTML.

#### Scenario: MarkdownPort is importable
- **WHEN** a developer imports `webcompy.ports`
- **THEN** `MarkdownPort` SHALL be accessible

#### Scenario: MarkdownPort cannot be instantiated directly
- **WHEN** a developer attempts to instantiate `MarkdownPort` directly
- **THEN** Python SHALL raise `TypeError` due to abstract method `render`

#### Scenario: BrowserRenderContext provides default MarkdownPort
- **WHEN** a `BrowserRenderContext` is created
- **THEN** `MARKDOWN_PORT_KEY` SHALL be provided with a `DefaultMarkdownParser` instance

#### Scenario: ServerRenderContext provides default MarkdownPort
- **WHEN** a `ServerRenderContext` is created
- **THEN** `MARKDOWN_PORT_KEY` SHALL be provided with a `DefaultMarkdownParser` instance

#### Scenario: Custom parser injection
- **WHEN** a user calls `app.provide(MARKDOWN_PORT_KEY, CustomParser())`
- **THEN** `inject(MARKDOWN_PORT_KEY)` SHALL return the custom parser instance

### Requirement: HistoryPort shall expose a navigation-classification hook

`HistoryPort` SHALL provide `set_scroll_manager(manager | None)` accepting an object with `on_push(from_path, to_path)` and `on_pop(from_path, to_path)` methods (default `None`). `HistoryPort.navigate()` SHALL invoke `on_push` exactly once per effective navigation (after the value change; same-value early-return navigations SHALL NOT invoke it). `BrowserHistoryPort`'s popstate handling SHALL invoke `on_pop` exactly once per popstate-driven navigation, on both the default dispatch path and the `set_navigation_callback` override path. When no manager is registered, behavior SHALL be identical to before.

#### Scenario: Push classification
- **WHEN** a scroll manager is registered and `navigate("/b")` changes the path from `/a`
- **THEN** `on_push("/a", "/b")` SHALL be called exactly once

#### Scenario: Pop classification
- **WHEN** a scroll manager is registered and a popstate event moves the path from `/b` to `/a`
- **THEN** `on_pop("/b", "/a")` SHALL be called exactly once

#### Scenario: Same-value navigation does not notify
- **WHEN** `navigate()` is called with the current path and identical state
- **THEN** neither `on_push` nor `on_pop` SHALL be called

#### Scenario: No manager registered
- **WHEN** navigations occur with no manager registered
- **THEN** `HistoryPort` behavior SHALL be unchanged from before this capability existed

### Requirement: HistoryPort shall own browser URL updates

`HistoryPort` SHALL provide `push_url(path, state)` and `replace_url(path, state)` methods. The base implementations SHALL be no-ops (server environments perform no URL manipulation). `BrowserHistoryPort` SHALL implement them via `window.history.pushState` / `replaceState`, building the browser-visible URL from the app-internal path by applying the router mode (`#` prefix in hash mode) and the app `base_url` prefix in history mode; to support this, `BrowserHistoryPort` SHALL accept an optional `base_url` constructor parameter. Non-JSON-serializable `state` SHALL be passed as `None` to the browser with a logged warning. Testing fakes SHOULD record invocations for assertions.

#### Scenario: History-mode URL building
- **GIVEN** a `BrowserHistoryPort` in history mode with `base_url="/myapp"`
- **WHEN** `push_url("/about", None)` is called
- **THEN** the browser history SHALL receive the URL `/myapp/about/`

#### Scenario: Hash-mode URL building
- **GIVEN** a `BrowserHistoryPort` in hash mode
- **WHEN** `push_url("/about", None)` is called
- **THEN** the browser history SHALL receive the URL `#/about/`

#### Scenario: Server no-op
- **WHEN** `push_url` is called on a server history port during SSR/SSG
- **THEN** no browser API SHALL be accessed and no error SHALL occur

#### Scenario: Redirect uses replace
- **WHEN** the navigation pipeline commits a redirect
- **THEN** `replace_url` SHALL be called instead of `push_url`

### Requirement: CustomElementPort ABC shall exist in the port hierarchy

The framework SHALL provide a `CustomElementPort` abstract base class in `webcompy.ports` for custom-element registry and per-node binding operations. It SHALL define methods for ensuring a custom element is defined and for binding a DOM node to lifecycle and attribute callbacks. The port SHALL NOT import `Component`; component-specific callbacks SHALL be supplied as callables when binding.

#### Scenario: CustomElementPort is importable
- **WHEN** a developer imports `webcompy.ports`
- **THEN** `CustomElementPort` SHALL be accessible

#### Scenario: CustomElementPort cannot be instantiated directly
- **WHEN** a developer attempts to instantiate `CustomElementPort` directly
- **THEN** Python SHALL raise `TypeError` due to abstract methods

#### Scenario: Browser implementation creates native custom elements
- **WHEN** the browser `CustomElementPort` ensures a named element is defined
- **THEN** it SHALL register an `HTMLElement` subclass through `customElements.define` (or reuse a compatible existing definition)
- **AND** binding a node SHALL forward lifecycle and observed-attribute reactions to the supplied callbacks

#### Scenario: Port does not depend on the component module
- **WHEN** the custom-element port module is imported
- **THEN** it SHALL not import `webcompy.components._component` or any component class

### Requirement: CustomElementPort shall expose registry conflict behavior

When a custom element name is already defined, the browser `CustomElementPort` SHALL reuse the existing definition only when its WebComPy marker and observed-attribute metadata match. A non-WebComPy definition or an incompatible WebComPy definition SHALL raise `WebComPyComponentException` and SHALL not be replaced.

#### Scenario: Reusing a compatible definition
- **WHEN** two WebComPy definitions request the same custom element name with matching metadata
- **THEN** the second request SHALL reuse the existing browser definition
- **AND** no `customElements.define` call SHALL be issued for the duplicate

#### Scenario: Rejecting an incompatible definition
- **WHEN** a custom element name is already defined by another library or with different observed attributes
- **THEN** `WebComPyComponentException` SHALL be raised
- **AND** the existing browser definition SHALL remain unchanged

### Requirement: EventSourcePort ABC shall exist in the port hierarchy

The framework SHALL provide an `EventSourcePort` abstract base class in `webcompy.ports` for the Server-Sent Events browser API surface. It SHALL define a method for opening an SSE connection to a URL for a set of named event types, delivering received events and connection-lifecycle transitions to caller-supplied callbacks, and returning a cleanup function that closes the connection. The port SHALL be callback-based and SHALL NOT import `Component` or any component module; all knowledge of subscribers SHALL be supplied as callables at open time.

#### Scenario: EventSourcePort is importable
- **WHEN** a developer imports `webcompy.ports`
- **THEN** `EventSourcePort` SHALL be accessible

#### Scenario: EventSourcePort cannot be instantiated directly
- **WHEN** a developer attempts to instantiate `EventSourcePort` directly
- **THEN** Python SHALL raise `TypeError` due to abstract methods

#### Scenario: Browser implementation wraps native EventSource
- **WHEN** the browser `EventSourcePort` opens a connection
- **THEN** it SHALL construct a native `EventSource` for the given URL, register listeners for the requested event types, and forward events to the supplied callbacks
- **AND** the returned cleanup SHALL close the native connection and remove the listeners

#### Scenario: Port does not depend on the component module
- **WHEN** the event-source port module is imported
- **THEN** it SHALL not import `webcompy.components._component` or any component class

### Requirement: WebSocketPort ABC shall exist in the port hierarchy

`WebSocketPort` in `webcompy.ports` SHALL open connections for a URL and optional subprotocols, delivering lifecycle transitions, text frames (`on_message(str)`), and binary frames (`on_binary(bytes)`) to callbacks without importing component modules, and returning a `WebSocketConnection` exposing `send(data: str | bytes)` and `close()`. `BrowserWebSocketPort` SHALL configure `ws.binaryType = "arraybuffer"`, convert binary `ArrayBuffer` frames to `bytes`, and send `bytes` via `Uint8Array`.

#### Scenario: WebSocketPort is importable

- **WHEN** a developer imports `webcompy.ports`
- **THEN** `WebSocketPort` SHALL be accessible

#### Scenario: WebSocketPort cannot be instantiated directly

- **WHEN** a developer attempts to instantiate `WebSocketPort` directly
- **THEN** Python SHALL raise `TypeError` due to abstract methods

#### Scenario: Browser implementation wraps native WebSocket

- **WHEN** the browser `WebSocketPort` opens a connection
- **THEN** it SHALL construct a native `WebSocket` with `binaryType = "arraybuffer"` for the given URL and protocols, forward text (`on_message`), binary `bytes` (`on_binary`), close, and error events, send `str` as text frames and `bytes` via `Uint8Array` as binary frames, and remove listeners and destroy FFI proxies on `close()`

#### Scenario: Port does not depend on the component module

- **WHEN** the websocket port module is imported
- **THEN** it SHALL not import `webcompy.components._component` or any component class

### Requirement: FetchPort shall provide a streaming request capability

`FetchPort` SHALL provide a `stream(url, *, method="GET", headers=None, body=None)` method returning a `FetchStream` object. `FetchStream` SHALL expose `status_code: int`, `headers: dict[str, str]`, and `ok: bool`, each available without consuming the response body. `FetchStream` SHALL be an `AsyncIterator[str]` of text chunks: the concatenation of all yielded chunks SHALL equal the complete response body text, and iteration SHALL finish with `StopAsyncIteration` when the body is exhausted. `FetchStream` SHALL provide a `close()` method (idempotent) that aborts the underlying request; after `close()`, in-flight iteration SHALL finish and no further chunks SHALL be yielded. The base class SHALL provide a default `stream()` implementation that performs the ordinary `fetch()` and yields the entire response body as a single chunk, so existing port implementations remain functional without modification; implementations MAY override it for real incremental streaming.

#### Scenario: Response metadata is available before body consumption
- **WHEN** `fetch_port.stream("/data")` returns a `FetchStream`
- **THEN** `status_code`, `headers`, and `ok` SHALL be readable before any `__anext__` call

#### Scenario: Chunks concatenate to the full body
- **WHEN** a `FetchStream` yields chunks `"hel"`, `"lo wor"`, `"ld"`
- **THEN** their concatenation SHALL equal `"hello world"`
- **AND** the iterator SHALL then raise `StopAsyncIteration`

#### Scenario: Default implementation degrades to a single chunk
- **WHEN** a `FetchPort` implementation does not override `stream()` and its `fetch()` returns body text `"abc"`
- **THEN** `stream()` SHALL yield exactly one chunk equal to `"abc"`

#### Scenario: close aborts and is idempotent
- **WHEN** `close()` is called on a `FetchStream` mid-iteration
- **THEN** the underlying request SHALL be aborted and the iterator SHALL finish
- **AND** calling `close()` again SHALL NOT raise

### Requirement: The browser FetchPort shall stream incrementally with abort support

The browser `FetchPort` implementation SHALL override `stream()` to read the response body incrementally from the browser `ReadableStream` API. It SHALL decode bytes incrementally with a streaming UTF-8 decoder so a multi-byte character split across read chunks SHALL be reconstructed correctly. `close()` SHALL abort the underlying fetch via an abort controller and cancel the body reader. The implementation SHALL pass the request method, headers, and body to the underlying fetch call unchanged.

#### Scenario: Multi-byte characters split across chunks are preserved
- **WHEN** the browser stream delivers the UTF-8 bytes of `"こんにちは"` split between two chunks such that a code point boundary falls between them
- **THEN** the decoded chunks SHALL reassemble the string without corruption

#### Scenario: close aborts the fetch and cancels the reader
- **WHEN** `close()` is called on a browser `FetchStream` while the body is still streaming
- **THEN** the fetch SHALL be aborted via its abort signal
- **AND** the body reader SHALL be cancelled

### Requirement: FetchPort shall accept text and binary request bodies

`FetchPort.fetch()` and `FetchPort.stream()` SHALL accept a `body` parameter of type `str | bytes | None`. Implementations SHALL pass the body to their underlying transport unchanged, regardless of whether it is text or bytes. Port implementations that cache responses by request key SHALL derive deterministic cache keys from bytes bodies (e.g., via a content hash) rather than relying on object representation.

#### Scenario: Binary body reaches the transport unchanged
- **WHEN** `fetch_port.fetch(url, method="POST", headers={"Content-Type": "multipart/form-data; boundary=abc123"}, body=b"--abc123\r\n...")` is called
- **THEN** the underlying transport SHALL receive the exact bytes passed as `body`

#### Scenario: Text bodies continue to work
- **WHEN** `fetch_port.fetch(url, method="POST", body="hello")` is called
- **THEN** the behavior SHALL be identical to before this capability existed

#### Scenario: Cache keys for bytes bodies are deterministic
- **WHEN** the same POST request with identical bytes body is issued twice against an implementation with a response cache
- **THEN** both requests SHALL resolve to the same cache entry


### Requirement: FetchPort shall support middleware wrapping without semantic change

The fetch port system SHALL support wrapping a concrete `FetchPort` implementation in a middleware chain that is itself a valid `FetchPort`. The wrapper SHALL delegate internal lifecycle methods (`populate_from_transfer`, `get_transfer_data`, `clear_cache`, `close`, `is_self_site_url`, and the server-side `noop` marker) to the wrapped implementation. Middleware registration SHALL NOT alter behavior when no middleware is registered.

#### Scenario: Zero-middleware behavioral equivalence

- **WHEN** no fetch middlewares are registered
- **THEN** the installed chain wrapper delegates to the bare port with only a registry generation check, so behavior is equivalent to the unwrapped port and later registrations take effect on subsequent requests

#### Scenario: Wrapper preserves hydration transfer

- **WHEN** a wrapped server port serves self-site responses during SSR
- **THEN** `get_transfer_data` on the wrapper returns the same entries as the bare port would

### Requirement: Fetch middleware DI keys shall live with port keys

`FETCH_MIDDLEWARE_KEY` and its registry type SHALL be defined alongside the other port DI keys and exported from the ports package, so both browser and server contexts can resolve them without cross-package imports.

#### Scenario: Browser and server parity

- **WHEN** a middleware registry is registered during render-context initialization
- **THEN** both `BrowserRenderContext` and `ServerRenderContext` assemble their chains through the same mechanism

### Requirement: DOMPort shall provide an internal static-element bulk creation hook with fallback

`DOMPort` SHALL provide an internal `_create_static_element(tag, attrs, *, static_spec, belonging_component="") -> DOMNode | None` method defaulting to `None`, so existing or custom `DOMPort` implementations remain fully compatible without overriding it. When overridden by `BrowserDOMPort` (`ENVIRONMENT == "pyscript"`), elements carrying single plain-text children SHALL be created via `createElement(tag)` with `node.textContent = text`, whereas multi-node static subtrees SHALL reuse a per-instance bounded `OrderedDict` LRU cache (max entries bounded cleanly, skipping oversized templates above character caps) of `<template>` elements keyed by `(monotonic_spec_id, belonging_component)` and cloned in one call via `tpl.content.firstChild.cloneNode(True)` with root attributes applied on the cloned root and `webcompy-cid-{belonging_component}` present on non-`<br>` descendants. `ServerDOMPort` SHALL implement `_create_static_element` using `VirtualDOMNode` with lazy inner HTML attachment, and server-side Emscripten runtimes (`IS_EMSCRIPTEN == True`, `ENVIRONMENT == "other"`) SHALL resolve `ServerDOMPort` without touching browser DOM APIs.

#### Scenario: Custom DOMPort omitting override falls back safely
- **WHEN** an `Element` with a static subtree renders against a custom `DOMPort` subclass that does not override `_create_static_element()`
- **THEN** `_create_static_element()` SHALL return `None`
- **AND** the element layer SHALL fall back to standard child creation without error

#### Scenario: BrowserDOMPort caches `<template>` per port instance using monotonic spec ids
- **WHEN** `BrowserDOMPort._create_static_element()` renders two instances of the same multi-node static subtree (same `spec_id` and `belonging_component`)
- **THEN** only one `<template>` element SHALL be parsed and stored in that `BrowserDOMPort` instance's LRU cache (with zero module-level global cache state), and the second instance SHALL clone from the cached `<template>`
- **AND** if a cache or lexer reset allocates a new descriptor, its strictly higher monotonic `spec_id` SHALL prevent collisions with previously cached templates even if Python reuses memory addresses

#### Scenario: BrowserDOMPort creates single-text static elements directly via textContent
- **WHEN** `BrowserDOMPort._create_static_element()` renders an element with a single static text child
- **THEN** it SHALL create the element with `create_element(tag)` and assign `textContent` directly without allocating or parsing a `<template>` element

#### Scenario: Server-side Emscripten uses ServerDOMPort instead of BrowserDOMPort
- **WHEN** a server-side Emscripten runtime renders a static-subtree element (`IS_EMSCRIPTEN == True` and `ENVIRONMENT == "other"`)
- **THEN** `DOM_PORT_KEY` SHALL provide `ServerDOMPort` and `_create_static_element()` SHALL produce `VirtualDOMNode` instances without importing or invoking browser APIs

### Requirement: WorkerPort and WorkerConnection shall abstract worker messaging without UI imports

`webcompy.ports` SHALL define `WorkerDescriptor`, `PeerChannelRequest`, `WorkerConnection`, `WorkerPort` ABCs, and `WORKER_PORT_KEY` for spawning workers, exchanging messages with transferable buffers, and brokering direct peer-to-peer worker channels. `WorkerConnection` SHALL expose `noop` (`False` default), `on_message`/`on_error` callbacks, `send()`, `close()` cleanup, and transport-level peer brokering hooks (`on_peer_request`, `on_peer_release`, `reject_peer_request`), and `WorkerPort` SHALL expose `bridge_peer(caller, target, *, req_id, lease_id=None)` without importing components, `Signal`s, or `webcompy.worker` internals.

#### Scenario: Spawning and closing a WorkerConnection cleans up listeners

- **WHEN** `conn = await worker_port.spawn(worker_spec)` establishes a connection and `await conn.close()` is subsequently called
- **THEN** `conn.ready` SHALL transition from `True` to `False` and attached message/error/peer callbacks or Pyodide proxies SHALL be detached and destroyed explicitly

#### Scenario: BrowserWorkerPort bridges a fresh MessageChannel between caller and target connections

- **WHEN** a spawned `BrowserWorkerConnection` receives a `wc_peer_request` control message and the pool invokes `browser_worker_port.bridge_peer(caller_conn, target_conn, req_id=req_id, lease_id=lease_id)`
- **THEN** `BrowserWorkerPort` SHALL allocate a new browser `MessageChannel`, transfer `port2` via `wc_peer_attach` to `target_conn`, and transfer `port1` via `wc_peer_ready` (carrying `req_id` and `lease_id`) to `caller_conn`

#### Scenario: ServerWorkerPort acts as a no-op port during SSR

- **WHEN** `ServerWorkerPort.spawn(worker_spec)` is called in `webcompy_server`
- **THEN** `ServerWorkerPort.noop` and the returned connection's `noop` SHALL be `True` without spawning background threads or worker processes, and `ServerWorkerPort.bridge_peer()` SHALL perform no operation

### Requirement: Network Web API browser ports shall support Pyodide Web Worker global scope

`BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` in `webcompy.ports._browser` SHALL be instantiable and operational both on the PyScript main thread (`ENVIRONMENT == "pyscript"`) and inside a PyScript Pyodide Web Worker (`IS_EMSCRIPTEN == True` and `IS_WORKER == True`), resolving `fetch`, `Headers`, `AbortController`, `TextDecoder`, `Uint8Array`, `WebSocket`, `EventSource`, and FFI proxy/conversion helpers from `DedicatedWorkerGlobalScope` when `_raw_browser` is `None`. Instantiating any of the three ports in CPython or in server-side Emscripten runtimes (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`) SHALL continue to raise `WebComPyException`.

#### Scenario: BrowserFetchPort, BrowserWebSocketPort, and BrowserEventSourcePort operate in a PyScript Web Worker
- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed inside a Pyodide Web Worker (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`)
- **THEN** instantiation SHALL succeed without accessing `window` or `document` and operations SHALL delegate to the worker global `fetch`, `WebSocket`, and `EventSource` APIs

#### Scenario: Server-side Emscripten still rejects browser network ports
- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed in a server-side Emscripten runtime (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`) or standard CPython
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Remote UI and worker-hosted port implementations shall exist in core

`webcompy.ports._remote` SHALL provide `RemoteDOMPort` (`DOMPort`), `RemoteHistoryPort` (`HistoryPort`), `RemoteCustomElementPort` (`CustomElementPort`), `WorkerAsyncSchedulerPort` (`AsyncSchedulerPort`), `WorkerFFIPort` (`FFIPort`), `WorkerHostPort` (`HostPort`), and `BrokeredWorkerPort` (`WorkerPort`) without importing `Component` classes or `webcompy_server`. `WorkerAsyncSchedulerPort.await_pending(only_render=True)` SHALL await only tasks scheduled with `schedule(coro, render=True)` while leaving non-render background tasks unblocked.

#### Scenario: WorkerAsyncSchedulerPort drains render tasks without blocking on background pumps
- **WHEN** a never-ending background task is scheduled via `scheduler.schedule(pump(), render=False)` alongside a hydration task scheduled via `scheduler.schedule(render_step(), render=True)` on `WorkerAsyncSchedulerPort`
- **THEN** `await scheduler.await_pending(only_render=True)` SHALL complete as soon as `render_step()` finishes without waiting for `pump()`

### Requirement: StoragePort ABC shall abstract Web Storage reads, writes, removals, and cross-tab events

`webcompy/ports/_storage.py` SHALL define `StorageArea = Literal["local", "session"]` and a `StoragePort` abstract base class (re-exported from `webcompy.ports`) exposing `noop: bool = False`, `get_item(area: StorageArea, key: str) -> str | None`, `set_item(area: StorageArea, key: str, value: str) -> None`, `remove_item(area: StorageArea, key: str) -> None`, and `subscribe_storage(key: str, callback: Callable[[str | None], None]) -> Callable[[], None]`. `BrowserStoragePort` SHALL delegate to `window.localStorage` / `window.sessionStorage` with a single shared `window` `"storage"` event listener per port instance (`key is None` notifying all subscribed keys with `None`). `ServerStoragePort` SHALL set `noop = True`, return `None` on `get_item`, perform no-op writes/removals, and return a no-op unsubscribe callable.

#### Scenario: StoragePort ABC cannot be instantiated directly
- **WHEN** a developer calls `StoragePort()` directly
- **THEN** `TypeError` SHALL be raised due to its abstract methods

#### Scenario: ServerStoragePort operates as a marked no-op
- **WHEN** `ServerStoragePort()` is queried or mutated during SSR/SSG
- **THEN** `port.noop` SHALL be `True`, `port.get_item("local", "theme")` SHALL return `None`, `port.set_item(...)` and `port.remove_item(...)` SHALL perform no I/O, and `port.subscribe_storage("theme", cb)` SHALL return a safe no-op callable

### Requirement: DOMPort shall provide an async bounding-client-rect measurement hook

`DOMPort` SHALL provide `async query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect` returning a `BoundingClientRect` dictionary containing `float` keys `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left`. `BrowserDOMPort` SHALL read `getBoundingClientRect()` from the underlying live DOM element, `RemoteDOMPort` SHALL flush pending JSONL patches and query the main-thread renderer via `q_rect` / `q_rect_res`, and `ServerDOMPort` SHALL return a zeroed `BoundingClientRect` dictionary without accessing browser APIs.

#### Scenario: Querying bounding rect across browser and remote DOM ports
- **WHEN** `await dom_port.query_bounding_client_rect(node)` is awaited on a mounted `BrowserDOMNode` or `RemoteDOMNode`
- **THEN** a `BoundingClientRect` dictionary with `float` values for `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left` SHALL be returned reflecting the live DOM element's layout box after any pending DOM patches have flushed


### Requirement: BlobUrlPort ABC shall abstract Object URL creation and revocation

`webcompy.ports` SHALL define `BlobUrlPort` with `noop: bool = False`, `create_object_url(self, data: bytes | bytearray | memoryview, mime_type: str = "application/octet-stream") -> str`, and `revoke_object_url(self, url: str) -> None` without importing components or signals. `BrowserBlobUrlPort` SHALL create a browser `Blob` and return `globalThis.URL.createObjectURL(blob)` in any live Emscripten main-thread or Web Worker runtime (`IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`), treating `b""` as a valid 0-byte `Blob`. `ServerBlobUrlPort` SHALL set `noop = True`, return `""` from `create_object_url`, and perform a no-op on `revoke_object_url`.

#### Scenario: BlobUrlPort ABC cannot be instantiated directly
- **WHEN** `BlobUrlPort()` is called directly
- **THEN** `TypeError` SHALL be raised due to abstract methods

#### Scenario: ServerBlobUrlPort acts as a marked SSR no-op
- **WHEN** `ServerBlobUrlPort()` is invoked during SSR or SSG
- **THEN** `port.noop` SHALL be `True`, `create_object_url(b"abc", "image/png")` SHALL return `""`, and `revoke_object_url("blob:x")` SHALL not raise

### Requirement: FilePort ABC shall abstract DOM event file extraction and drag payload detection

`webcompy.ports` SHALL define `FilePort` with `noop: bool = False`, `extract_files(self, event: DOMEvent) -> list[LocalFile]`, and `has_file_payload(self, event: DOMEvent) -> bool` without importing UI or component modules. `BrowserFilePort` SHALL inspect `RemoteDOMEvent.files` / `RemoteDOMEvent.has_files` first (for `micropython-worker` structured-cloned `File` handles) and fall back to `event.dataTransfer` and `event.target` / `event.currentTarget` `FileList` objects, returning `[]` when no files are present. `ServerFilePort` SHALL set `noop = True`, return `[]` from `extract_files`, and return `False` from `has_file_payload`.

#### Scenario: BrowserFilePort extracts structured-cloned files from RemoteDOMEvent
- **WHEN** `BrowserFilePort.extract_files(remote_ev)` is called with a `RemoteDOMEvent` carrying `.files`
- **THEN** a list of `LocalFile` wrappers corresponding to each transferred `File` handle SHALL be returned

### Requirement: DownloadPort ABC shall abstract client-side file downloads with safe Object URL cleanup

`webcompy.ports` SHALL define `DownloadPort` with `noop: bool = False` and `trigger_download(self, data: bytes | bytearray | memoryview | str, filename: str, mime_type: str = "application/octet-stream") -> None`. `BrowserDownloadPort` SHALL trigger an `<a download>` click on the main thread and defer `URL.revokeObjectURL` via a delayed timer (`60,000 ms`) so asynchronous browser download initialization in Safari and Firefox succeeds. `RemoteDownloadPort` SHALL encode `str` payloads as UTF-8 `bytes` and delegate to `RemoteHostPort.trigger_download` via transferable `ArrayBuffer`. `ServerDownloadPort` SHALL set `noop = True` and perform no I/O.

#### Scenario: RemoteDownloadPort delegates string and binary downloads to RemoteHostPort
- **WHEN** `RemoteDownloadPort(remote_host_port).trigger_download("col1,col2\n1,2", "out.csv", "text/csv")` is called in `WorkerAppRenderContext`
- **THEN** `remote_host_port.trigger_download` SHALL receive the UTF-8 encoded `bytes` `b"col1,col2\n1,2"`, filename `"out.csv"`, and MIME type `"text/csv"`

### Requirement: IndexedDBPort ABC and ServerIndexedDBPort shall exist in the port hierarchy

`webcompy.ports` SHALL define `StorageQuotaError(WebComPyException)` and an `IndexedDBPort` abstract base class declaring `noop: bool = False`, `async get(self, key: str) -> bytes | None`, `async put(self, key: str, value: bytes | bytearray | memoryview) -> None`, `async delete(self, key: str) -> None`, `async keys(self, prefix: str = "") -> list[str]`, `async clear(self, prefix: str = "") -> None`, and `close(self) -> None` (default no-op) without importing components or signals. `ServerIndexedDBPort` in `webcompy_server.ports` SHALL set `noop = True`, return `None` from `get`, return `[]` from `keys`, and perform no-ops on `put`, `delete`, `clear`, and `close`.

#### Scenario: ServerIndexedDBPort degrades safely during SSR
- **WHEN** `ServerIndexedDBPort()` methods `get`, `put`, `delete`, `keys`, and `clear` are awaited during SSR
- **THEN** `port.noop` SHALL be `True`, `get("k")` SHALL return `None`, `keys()` SHALL return `[]`, and mutating methods SHALL complete without error

### Requirement: FetchPort SHALL provide stream_bytes returning ByteFetchStream and a single-pass binary fetch fast path

`webcompy.ports` SHALL define `ByteFetchStream` (`status_code`, `headers`, `ok`, `close()`, `aclose()`, `AsyncIterator[bytes]`) and `FetchPort.stream_bytes(...)` (buffered default; `ReadableStream` without `TextDecoder` on `BrowserFetchPort`; incremental `httpx` bytes on `ServerFetchPort`). `BrowserFetchPort.fetch()` SHALL skip `res.clone()` and `res.text()` (`text=""`) via single-pass `await res.arrayBuffer()` on non-textual binary `Content-Type` responses.

#### Scenario: BrowserFetchPort.fetch reads binary Content-Type responses via single-pass arrayBuffer without clone or text decoding

- **WHEN** `BrowserFetchPort.fetch()` receives a response with `Content-Type: application/vnd.webcompy.rpc-frame+bin` or `application/octet-stream` containing non-UTF-8 bytes
- **THEN** it SHALL NOT call `res.clone()` or `res.text()`, SHALL read `await res.arrayBuffer()` once into `response.content`, and SHALL set `response.text == ""`

#### Scenario: FetchPort.stream_bytes yields raw binary chunks without UTF-8 TextDecoder corruption and aborts on close

- **WHEN** `fetch_port.stream_bytes("/rpc", method="POST", body=b"...")` streams arbitrary binary chunks (including invalid UTF-8 byte sequences) and `close()` is called mid-stream
- **THEN** yielded chunks SHALL preserve exact raw `bytes` without UTF-8 replacement corruption, and `close()` SHALL abort the request and cancel the reader idempotently
