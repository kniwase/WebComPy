# Testing Module

## Purpose

WebComPy provides a `webcompy.testing` package with reusable test utilities for component rendering tests. In the refactored package structure, `webcompy.testing` is a legacy shim that re-exports from `webcompy_testing`. Developers can import `TestRenderer`, `FakeDOMNode`, fake port implementations, and scope helpers to write unit tests that render components to `VirtualDOMNode` trees, query the structure, dispatch events, and assert on the resulting virtual DOM — without a browser or PyScript runtime. Imports from `webcompy.ports._server._virtual_dom` are replaced by `webcompy_server.ports`, and `webcompy.ports._server._dom` is replaced by `webcompy_server.ports._dom`.

## Requirements

### MODIFIED: webcompy.testing package shall provide FakeDOMNode

`FakeDOMNode` SHALL extend `VirtualDOMNode` (from `webcompy_server.ports`, formerly `webcompy.ports._server._virtual_dom`). It SHALL inherit all `DOMNode` Protocol methods — tree operations (`appendChild`, `removeChild`, `insertBefore`, `replaceChild`, `remove`), attribute operations (`setAttribute`, `getAttribute`, `removeAttribute`, `hasAttribute`, `getAttributeNames`), event operations (`addEventListener`, `removeEventListener`, `dispatchEvent(VirtualDOMEvent)`), and properties (`childNodes`, `parentNode`, `nodeName`, `nodeType`, `textContent`, `__webcompy_node__`). It SHALL add: `textContent_write_count` and `setAttribute_count` counter increments on mutation, `__webcompy_prerendered_node__ = False`, and a `__setattr__` guard for attribute proxying.

#### Scenario: Creating a FakeDOMNode for browser-side mock tests
- **WHEN** `FakeDOMNode("div")` is instantiated (inheriting `VirtualDOMNode.__init__`)
- **THEN** a node with `nodeName == "DIV"` and `nodeType == 1` SHALL be returned (inherited from `VirtualDOMNode`)
- **AND** `__webcompy_node__ == True`
- **AND** `__webcompy_prerendered_node__ == False` (set by `FakeDOMNode.__init__`)

#### Scenario: FakeDOMNode inherits tree operations from VirtualDOMNode
- **WHEN** `parent.appendChild(child)` is called on a `FakeDOMNode`
- **THEN** `child.parentNode` SHALL reference `parent` (inherited from `VirtualDOMNode.appendChild`)
- **AND** `parent.childNodes` SHALL contain `child`

#### Scenario: FakeDOMNode inherits dispatchEvent from VirtualDOMNode
- **WHEN** `handler = lambda ev: None` is registered via `node.addEventListener("click", handler)`
- **AND** `node.dispatchEvent(VirtualDOMEvent("click"))` is called
- **THEN** the handler SHALL be invoked with the event (propagation inherited from `VirtualDOMNode.dispatchEvent`)

### ADDED: FakeDOMNode.splitText SHALL follow the DOM Text.splitText contract with UTF-16 offsets

`FakeDOMNode.splitText(offset)` SHALL split the receiver's text at the given offset interpreted as UTF-16 code units (the browser `Text.splitText` contract), truncating the receiver to the first `offset` code units, creating a new `FakeDOMNode("#text", ...)` holding the tail, inserting it into the parent's `childNodes` immediately after the receiver (appending when the receiver is last), and returning the new node. Splitting inside a surrogate pair SHALL produce lone-surrogate halves, mirroring browser behavior. `splitText` on a non-text node SHALL raise `TypeError`; an `offset` outside `[0, utf16_length]` SHALL raise `IndexError`.

#### Scenario: splitText splits at a UTF-16 code-unit boundary
- **WHEN** a `FakeDOMNode("#text", text_content="😀x")` is split at offset `2`
- **THEN** the receiver holds `"😀"` and the returned node holds `"x"`

#### Scenario: splitText inside a surrogate pair mirrors the browser
- **WHEN** a `FakeDOMNode("#text", text_content="😀x")` is split at offset `1`
- **THEN** the receiver holds the lone high surrogate and the returned node holds the lone low surrogate followed by `"x"`

#### Scenario: splitText raises on invalid input
- **WHEN** `splitText` is called on an element node, or with an offset outside the text length
- **THEN** `TypeError` (element node) or `IndexError` (offset) SHALL be raised

### MODIFIED: webcompy.testing package shall provide fake port implementations

`FakeBrowserDOMPort` SHALL be a subclass of `ServerDOMPort` (from `webcompy_server.ports._dom`, formerly `webcompy.ports._server._dom`). It SHALL override `create_element()` to return `FakeDOMNode` instances instead of `VirtualDOMNode`. It SHALL override `create_text_node()` to return a text `FakeDOMNode`. It SHALL maintain an internal document tree consisting of `<html>`, `<head>`, and `<body>` `FakeDOMNode` instances. The `query_selector()` and `get_element_by_id()` methods SHALL search this internal tree instead of returning `None`. It SHALL inherit `create_event()`, `set_title()`, and `render_html()` from `ServerDOMPort`, and SHALL override `add_document_event_listener()` to record the handler per event type in an instance-local registry (no module-level state) and return an idempotent cleanup that removes exactly that handler, exposing a `dispatch_document_event(event_type, event)` helper that invokes the recorded handlers for the event type (snapshotting the list so handlers removed during dispatch are not invoked). The internal document tree SHALL preserve mutations across method calls within the same instance — appending elements to the tree SHALL be visible to subsequent `query_selector` and `get_element_by_id` calls. `FakeBrowserHostPort` SHALL implement `HostPort` with `schedule_macro_task()` calling `callback()` synchronously and `create_js_global_getter()` returning a callable that returns `None`. Its `add_window_event_listener(event_type, handler)` SHALL record the handler per event type in an instance-local registry (no module-level state) and return an idempotent cleanup that removes exactly that handler, exposing a `dispatch_window_event(event_type, event)` helper that invokes the recorded handlers for the event type (snapshotting the list so handlers removed during dispatch are not invoked). The no-op behavior of `ServerHostPort.add_window_event_listener` and `ServerDOMPort.add_document_event_listener` SHALL remain unchanged. `FakeBrowserFFIPort` SHALL implement `FFIPort` with all 5 abstract methods: `create_proxy` (returns `MagicMock` wrapping the original), `destroy_proxy`, `is_none`, `to_js`, `assign`. `FakeFetchPort` SHALL implement `FetchPort` with `fetch()` that matches registered responses by `(method, url)` key. It SHALL accept an optional `responses` constructor parameter — a `dict` mapping `(method, url)` tuples to `Response` objects. When `fetch(method, url, *, headers, body)` is called, it SHALL look up `(method, url)` in the responses dict and return the matching `Response`. If no match is found, it SHALL raise `KeyError` with a message listing available keys.

#### Scenario: FakeBrowserDOMPort creates FakeDOMNodes
- **WHEN** `FakeBrowserDOMPort().create_element("span")` is called
- **THEN** a `FakeDOMNode` with `nodeName == "SPAN"` SHALL be returned

#### Scenario: FakeBrowserDOMPort.create_event returns a VirtualDOMEvent
- **WHEN** `FakeBrowserDOMPort().create_event("click", bubbles=True, cancelable=False)` is called
- **THEN** a `VirtualDOMEvent` with `type == "click"`, `bubbles == True`, `cancelable == False` SHALL be returned

#### Scenario: FakeBrowserHostPort.create_js_global_getter returns a None-returning callable
- **WHEN** `getter = FakeBrowserHostPort().create_js_global_getter("someName")` is called
- **THEN** `getter()` SHALL return `None`

#### Scenario: FakeBrowserFFIPort satisfies the full FFIPort ABC
- **WHEN** `FakeBrowserFFIPort.to_js({"key": "val"})` is called
- **THEN** the original dict SHALL be returned
- **WHEN** `FakeBrowserFFIPort.assign(target, source)` is called
- **THEN** `target.update(source)` SHALL be executed

#### Scenario: FakeFetchPort returns canned responses by (method, url) key
- **WHEN** `FakeFetchPort(responses={("GET", "/api/users"): Response(...)}).fetch(method="GET", url="/api/users")` is called
- **THEN** the matching `Response` SHALL be returned
- **AND** calling `fetch()` with an unregistered `(method, url)` SHALL raise `KeyError`

#### Scenario: FakeBrowserDOMPort query_selector searches internal document tree
- **WHEN** `FakeBrowserDOMPort().query_selector("head")` is called
- **THEN** the internal `_head` `FakeDOMNode` SHALL be returned (not `None`)

#### Scenario: FakeBrowserDOMPort get_element_by_id searches internal document tree
- **WHEN** a `<style id="webcompy-scoped-styles">` element has been appended to the internal `_head` node
- **THEN** `FakeBrowserDOMPort.get_element_by_id("webcompy-scoped-styles")` SHALL return that `FakeDOMNode`

#### Scenario: query_selector returns None for unmatched selectors
- **WHEN** `FakeBrowserDOMPort().query_selector("footer")` is called
- **AND** no `<footer>` element exists in the internal document tree
- **THEN** `None` SHALL be returned

#### Scenario: Internal document tree supports appendChild
- **WHEN** `head.appendChild(style_el)` is called where `head` is the `FakeBrowserDOMPort().query_selector("head")` result
- **THEN** the style element SHALL be added as a child of `head`
- **AND** subsequent `query_selector("style")` calls SHALL find it

#### Scenario: AppendChild mutations persist across queries
- **WHEN** `port.query_selector("head").appendChild(el)` is called
- **AND** `el.setAttribute("data-webcompy-cid", "abc")` is called
- **THEN** a subsequent `port.query_selector('style[data-webcompy-cid="abc"]')` SHALL return `el`

#### Scenario: FakeBrowserHostPort records and dispatches window listeners
- **WHEN** `FakeBrowserHostPort().add_window_event_listener("resize", handler)` is called
- **AND** `port.dispatch_window_event("resize", event)` is called
- **THEN** `handler` SHALL be invoked with the event
- **AND** calling the returned cleanup SHALL remove only that handler, so a subsequent dispatch does not invoke it

#### Scenario: FakeBrowserDOMPort records and dispatches document listeners
- **WHEN** `FakeBrowserDOMPort().add_document_event_listener("visibilitychange", handler)` is called
- **AND** `port.dispatch_document_event("visibilitychange", event)` is called
- **THEN** `handler` SHALL be invoked with the event
- **AND** the cleanup SHALL be idempotent (calling it twice SHALL NOT raise)

#### Scenario: Multiple listeners are dispatched independently
- **WHEN** two handlers are registered for the same event type
- **AND** one is removed before a dispatch
- **THEN** the dispatch SHALL invoke only the remaining handler

#### Scenario: Server no-op behavior is preserved
- **WHEN** `ServerHostPort().add_window_event_listener(...)` or `ServerDOMPort().add_document_event_listener(...)` is called
- **THEN** a no-op cleanup SHALL be returned and no handler SHALL be recorded

### MODIFIED: webcompy.testing package shall provide format_html for canonical HTML comparison

`format_html(html: str) -> str` SHALL normalize HTML strings via `beautifulsoup4` parsing and re-serialization, producing a canonical form for reliable string comparison in tests. It SHALL be used by `TestRendererResult.to_html(pretty=True)`.

#### Scenario: Canonicalizing equivalent HTML with format_html
- **WHEN** two equivalent HTML strings with different whitespace or attribute order are passed to `format_html()`
- **THEN** the outputs SHALL be identical

### MODIFIED: webcompy.testing package shall provide mock_app_run for importing modules that call app.run() at module level

`mock_app_run()` SHALL return a context manager that temporarily replaces `WebComPyApp.run` with a no-op, enabling `import` of modules that call `app.run()` at module level (like demo applications). On exit, `WebComPyApp.run` SHALL be restored to its original value even if an exception occurs.

#### Scenario: mock_app_run enables import of demo modules
- **WHEN** `with mock_app_run():` is entered
- **THEN** importing a module that calls `WebComPyApp().run()` at module level SHALL succeed without error
- **AND** after exit, `WebComPyApp.run` SHALL be restored to its original method

#### Scenario: mock_app_run survives exceptions
- **WHEN** an exception is raised inside `with mock_app_run():`
- **THEN** `WebComPyApp.run` SHALL still be restored to its original method

### MODIFIED: webcompy.testing package shall provide scope helpers

`create_test_app(*, root_component, **config_overrides)` SHALL return a minimal `WebComPyApp` instance. Config overrides SHALL be filtered to valid `WebComPyAppConfig` dataclass fields before constructing the config. When a `WebComPyApp` instance exists, callers SHALL create render contexts via `app.create_render_context(path)` — this SHALL be the standard test pattern for SSR and isolation testing. The old `create_browser_scope()` and `create_server_scope()` helpers are removed; port provisioning is handled internally by `RenderContext._register_ports()` which selects browser or server ports based on the render context class.

#### Scenario: create_test_app returns a reusable app instance
- **WHEN** `app = create_test_app(root_component=MyRoot, base_url="/custom/")` is called
- **THEN** a `WebComPyApp` with `base_url="/custom/"` SHALL be returned
- **AND** the app SHALL be reusable across multiple `app.create_render_context()` calls

#### Scenario: Config overrides filter to valid dataclass fields
- **WHEN** `create_test_app(root_component=Root, plugins=["pkg:PluginClass"])` is called
- **THEN** the `plugins` field SHALL be passed through to `WebComPyAppConfig`

#### Scenario: RenderContext-based test isolation
- **WHEN** `ctx = app.create_render_context("/page")` is called
- **THEN** a fresh `RenderContext` with isolated `DIScope`, `ComponentStore`, and `Router` SHALL be returned
- **AND** browser or server ports SHALL be provisioned automatically via `_register_ports()`

### MODIFIED: render_app_html shall provide a one-call SSR helper

`render_app_html(app, path="/", **kwargs)` SHALL be a convenience function that creates a `RenderContext` via `app.create_render_context(path)`, generates SSR HTML via `generate_html(ctx, **kwargs)`, calls `ctx.dispose()`, and returns the HTML string. The `**kwargs` SHALL be forwarded to `generate_html()` and SHALL include all required generation parameters (`app_package_name`, `dev_mode`, `prerender`, `app_version`, `wheel_filename`, `pyodide_package_names`, etc.). `generate_html` is imported from `webcompy_server._html` (formerly `webcompy.ports._server._html`). This replaces the repetitive 4-line `create_render_context → generate_html → dispose` pattern used throughout tests.

#### Scenario: One-call SSR HTML generation
- **WHEN** `html = render_app_html(app, path="/about", app_package_name="pkg", dev_mode=False, prerender=True, app_version="0.0.0", wheel_filename="pkg.whl")` is called
- **THEN** the returned string SHALL be the full SSR HTML for the `/about` route
- **AND** the `RenderContext` SHALL have been properly disposed after generation

### Requirement: webcompy.testing shall provide a run_sync helper for calling async code from sync contexts

`run_sync(coro)` SHALL execute an async coroutine from a synchronous context. It SHALL detect whether an event loop is already running in the current thread. If no loop is running, it SHALL use `asyncio.run(coro)`. If a loop IS running, it SHALL use `nest_asyncio2.apply(loop)` (patching the loop to allow re-entrant `run_until_complete`) and then `loop.run_until_complete(coro)`. This SHALL enable test utilities like `TestRenderer.render()` and `render_app_html()` to expose synchronous APIs while internally using async rendering.

#### Scenario: run_sync creates a new event loop when none is running
- **WHEN** `result = run_sync(async_fn())` is called outside any async context
- **THEN** `asyncio.run(coro)` SHALL be used internally
- **AND** the coroutine's return value SHALL be returned

#### Scenario: run_sync patches a running loop with nest_asyncio2
- **WHEN** `run_sync(async_fn())` is called inside a running event loop (e.g., inside a `pytest-asyncio` test)
- **THEN** `nest_asyncio2.apply()` SHALL be called on the current loop
- **AND** `loop.run_until_complete(coro)` SHALL be used

#### Scenario: Event loop shuts down cleanly on Python 3.14+ after run_sync patches a running loop
- **WHEN** `asyncio.run(...)` executes code that invokes `run_sync(async_fn())` on CPython 3.14+
- **THEN** `asyncio.run()` SHALL exit without raising `RuntimeError: Timeout should be used inside a task`

### MODIFIED: create_test_asgi_app shall provide a lightweight Starlette ASGI app for httpx-based SSR testing

`create_test_asgi_app(app)` SHALL return a Starlette ASGI app with a catch-all route (`{path:path}` in history mode, `/` in hash mode) that, on each request, calls `app.create_render_context(path)` to create an isolated `RenderContext`, generates SSR HTML via `_HtmlElement("div", {}, ctx._root).render_html()`, calls `ctx.dispose()` in a `finally` block, and returns `HTMLResponse(html_string)`. `_HtmlElement` is imported from `webcompy_server._html` (formerly `webcompy.ports._server._html`). It SHALL skip all heavy build steps: dependency resolution, wheel building, WASM downloading, runtime asset downloading, and static file serving. It SHALL be usable with `httpx.AsyncClient(transport=ASGITransport(app=asgi_app))` to test the full SSR pipeline — routing, RenderContext, DI scope, `AppDocumentRoot`, and HTML page generation — without a browser.

#### Scenario: Testing full SSR pipeline with httpx
- **WHEN** a user creates a test app via `create_test_app(root_component=PageComponent())`
- **AND** creates an ASGI app via `create_test_asgi_app(app)`
- **AND** sends `httpx.Client(transport=ASGITransport(app=asgi)).get("/page-path")`
- **THEN** the response status SHALL be 200
- **AND** the response body SHALL contain the page component's rendered text

#### Scenario: Each request creates a fresh RenderContext
- **WHEN** a GET request is sent to `/some-page`
- **THEN** `app.create_render_context("/some-page")` SHALL be called, creating an isolated context
- **AND** `ctx.dispose()` SHALL be called in the response `finally` block
- **AND** the Router SHALL match the correct route

#### Scenario: DI scope is active during request
- **WHEN** a component uses `inject(SomeKey)` during rendering
- **AND** the key was registered via `app.provide(SomeKey, value)` before `create_test_asgi_app()`
- **THEN** `inject(SomeKey)` SHALL return the provided value in the rendered HTML

### MODIFIED: TestRenderer shall render components to VirtualDOMNode trees

`TestRenderer.render(component)` SHALL create a browser-style DI scope with `FakeBrowserDOMPort` (so that `addEventListener` is called on VDOM nodes during rendering), instantiate the component, render it to a `VirtualDOMNode` tree (from `webcompy_server.ports`), and return a `TestRendererResult` wrapping the root `VirtualDOMNode`. `TestRendererResult` SHALL provide query methods (`query_selector`, `query_selector_all`, `find_by_text`, `find_by_attribute`), `to_html()`, and assertion helpers (`assert_element_count`, `assert_has_class`). The `dispatchEvent(VirtualDOMEvent)` mechanism SHALL trigger Signal callbacks that directly mutate the VDOM tree (matching browser behavior), eliminating the need for a separate `rerender()` step. The `close()` method SHALL call `scope.dispose()` (clearing all providers and recursively disposing child scopes) and reset the active DI scope.

The render root SHALL be appended to the fake document's `<body>` (mirroring a real browser mount point, where the mount node is a body child) so that `query_selector` and teleport target resolution can reach it. `TestRendererResult.body_node` SHALL return the fake body node (`FakeBrowserDOMPort.body`).

#### Scenario: Rendering a simple component
- **WHEN** `result = TestRenderer.render(component)` is called
- **THEN** `result.query_selector("h1")` SHALL return a `VirtualDOMNode`
- **AND** the node's `textContent` SHALL match the component's rendered text

#### Scenario: Querying elements by tag
- **WHEN** a component renders three `<li>` elements
- **AND** `items = result.query_selector_all("li")` is called
- **THEN** `len(items)` SHALL be 3

#### Scenario: Finding a node by text content
- **WHEN** a component renders `<span>Hello World</span>`
- **AND** `node = result.find_by_text("Hello World")` is called
- **THEN** `node` SHALL be the `<span>` VirtualDOMNode

#### Scenario: Finding a node by attribute
- **WHEN** a component renders `<div id="main">`
- **AND** `node = result.find_by_attribute("id", "main")` is called
- **THEN** `node` SHALL be the `<div>` VirtualDOMNode

#### Scenario: Dispatching an event triggers VDOM mutation directly
- **WHEN** `button = result.query_selector("button")` returns a node
- **AND** `button.dispatchEvent(VirtualDOMEvent("click"))` is called
- **THEN** `result.query_selector("span")` SHALL reflect the updated signal value immediately (no `rerender()` needed — Signal callbacks mutate VDOM directly)

#### Scenario: Synchronous signal updates are reflected after dispatchEvent
- **WHEN** `result = TestRenderer.render(component)` is called (using browser-style scope with `FakeBrowserDOMPort`)
- **AND** `dispatchEvent(VirtualDOMEvent("click"))` triggers a signal update synchronously
- **THEN** synchronous signal effects SHALL be reflected in the VDOM tree immediately
- **BUT** `on_after_rendering` lifecycle hooks that depend on `schedule_macro_task()` SHALL fire synchronously (because `FakeBrowserHostPort.schedule_macro_task` calls `callback()` immediately)
- **AND** tests requiring macro-task-dependent lifecycle hooks SHALL wire `FakeBrowserHostPort` to achieve synchronous callback execution

#### Scenario: Generating HTML from the virtual tree
- **WHEN** `html = result.to_html()` is called
- **THEN** the string SHALL match `ServerDOMPort.render_html(root)`

#### Scenario: Assertion helpers
- **WHEN** `result.assert_element_count("li", 3)` is called
- **AND** the tree contains exactly 3 `<li>` elements
- **THEN** no AssertionError SHALL be raised
- **WHEN** `result.assert_has_class("container")` is called
- **AND** the root element has `class` containing `"container"`
- **THEN** no AssertionError SHALL be raised

### REMOVED: webcompy.testing shall not be bundled into browser wheels

~~The `"webcompy.testing"` pattern SHALL be added to `_BROWSER_ONLY_EXCLUDE` in `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py`. All submodules under `webcompy.testing` SHALL be excluded from browser-targeted wheels.~~

**Reason for removal:** With the package split, `webcompy_testing` is a physically separate package. It does not need to be explicitly excluded from browser wheels because browser wheel building operates on the `webcompy` core package only. `_BROWSER_ONLY_EXCLUDE` is no longer needed.

#### Scenario: Testing module excluded from browser wheel
- **WHEN** a browser-targeted wheel is built
- **THEN** no files under `webcompy/testing/` SHALL be present in the wheel archive

### ADDED: webcompy_testing shall be the canonical testing package

After the package split, `webcompy_testing` (PEP 660-compliant namespace) SHALL be the canonical package for testing utilities. `webcompy.testing` SHALL be a legacy shim module that re-exports all public APIs from `webcompy_testing` for backward compatibility.

#### Scenario: Importing from the canonical package
- **WHEN** a developer writes `from webcompy_testing import TestRenderer, FakeDOMNode, create_test_app, render_app_html, create_test_asgi_app, run_sync`
- **THEN** all imports SHALL succeed

#### Scenario: Legacy import shim works
- **WHEN** a developer writes `from webcompy.testing import TestRenderer`
- **THEN** the import SHALL succeed and return the same `TestRenderer` class as `webcompy_testing.TestRenderer`
- **AND** a deprecation warning SHOULD be emitted (optional, for transition period)

### Requirement: webcompy.testing package shall provide a FakeEventSourcePort

`FakeEventSourcePort` SHALL implement `EventSourcePort` with an instance-local registry of open connections (no module-level state). Opening a connection SHALL record the supplied callbacks keyed by `(url, events)` and SHALL return an idempotent cleanup that removes exactly that registration. The fake SHALL expose scripted-delivery helpers (e.g., `emit_event(url, event_type, data, last_event_id)` plus open/error/close lifecycle helpers) that invoke the recorded callbacks for matching registrations, snapshotting the callback list so registrations removed during delivery are not invoked. The fake SHALL NOT construct any native or network object.

#### Scenario: Scripted event delivery reaches subscribers
- **WHEN** `FakeEventSourcePort()` opens a connection for `"/events"` with a message callback
- **AND** `port.emit_event("/events", "message", "hello", "1")` is called
- **THEN** the recorded callback SHALL be invoked with the event data
- **AND** no real network access SHALL occur

#### Scenario: Cleanup is idempotent and removes only its own registration
- **WHEN** two connections are open for the same URL and one cleanup is called twice
- **THEN** no exception SHALL be raised
- **AND** subsequent scripted delivery SHALL reach only the remaining registration

#### Scenario: Registrations are instance-local
- **WHEN** two `FakeEventSourcePort` instances exist
- **THEN** scripted delivery on one SHALL NOT invoke callbacks registered on the other

#### Scenario: Testing render path uses the fake port
- **WHEN** a component using `use_event_source` is rendered through the testing render path (e.g., `TestRenderer.render`)
- **THEN** the composable SHALL open a connection through the provisioned `FakeEventSourcePort`
- **AND** scripted `emit_open` / `emit_event` delivery SHALL reach the composable's handle (e.g., via `.state` and the event iterator)

### Requirement: webcompy.testing package shall provide a FakeWebSocketPort

`FakeWebSocketPort` SHALL implement `WebSocketPort` with an instance-local registry keyed by `(url, protocols)`, returning a handle whose `send(data: str | bytes)` records text and binary frames in order and whose `close()` unregisters idempotently. Scripted delivery helpers (`emit_message(url, text)`, `emit_binary(url, data=b"", protocols=None)`, `emit_open`, `emit_error`, `emit_close`) SHALL invoke snapshotted callbacks without network access.

#### Scenario: Scripted message delivery reaches subscribers

- **WHEN** `FakeWebSocketPort()` opens a connection for `"/ws"` with message and binary callbacks and `port.emit_message("/ws", "hello")` and `port.emit_binary("/ws", b"\x00WCPB")` are called
- **THEN** the recorded callbacks SHALL receive `"hello"` and `b"\x00WCPB"` respectively with no real network access

#### Scenario: Sent frames are recorded for assertions

- **WHEN** a test sends `handle.send("ping")` and `handle.send(b"\x01\x02")` through the fake
- **THEN** the fake SHALL record `["ping", b"\x01\x02"]` in that connection's sent-frames log

#### Scenario: Scripted close carries code and reason

- **WHEN** `port.emit_close("/ws", code=1006, reason="abnormal", was_clean=False)` is called
- **THEN** the recorded close callback SHALL receive the code, reason, and cleanliness

#### Scenario: Cleanup is idempotent and instance-local

- **WHEN** a connection's `close()` is called twice
- **THEN** no exception SHALL be raised
- **AND** scripted delivery on another `FakeWebSocketPort` instance SHALL NOT reach this connection's callbacks

### Requirement: FakeFetchPort shall implement stream with scripted chunks

`FakeFetchPort` SHALL implement `stream(url, *, method="GET", headers=None, body=None)` returning a `FetchStream` and `stream_bytes(url, *, method="GET", headers=None, body=None)` returning a `ByteFetchStream`, whose `status_code`, `headers`, and `ok` are those of the canned response matched by the existing `(method, url)` response key (defaulting to `200` `text/event-stream` for `stream` and `200` `application/vnd.webcompy.rpc-stream+bin` for `stream_bytes` when no response is registered), and whose iteration yields a scripted sequence of chunks in order. The constructor SHALL accept optional `streams: dict[tuple[str, str], list[str]]` and `byte_streams: dict[tuple[str, str], list[bytes]]` parameters. When a scripted stream (or byte stream) is registered for the key, `stream()` (or `stream_bytes()`) SHALL yield exactly those chunks in order and then finish. When no scripted stream is registered for that variant but a canned `Response` is registered for the key, `stream()` SHALL yield the canned response body text as a single chunk and `stream_bytes()` SHALL yield `response.content` (or UTF-8 encoded `response.text` if empty) as a single chunk (or finish immediately when empty). When neither is registered, both SHALL raise `KeyError` listing available keys, matching the existing `fetch()` behavior. `close()` SHALL be idempotent and SHALL record that the stream was aborted in `aborted_streams` for both text and binary streams, and subsequent iteration SHALL finish.

#### Scenario: Scripted chunks are yielded in order
- **WHEN** `FakeFetchPort(streams={("GET", "/s"): ["a", "b"]}).stream("/s")` is iterated
- **THEN** the iterator SHALL yield `"a"` then `"b"` and then finish

#### Scenario: Scripted byte_streams chunks are yielded in order
- **WHEN** `FakeFetchPort(byte_streams={("POST", "/s"): [b"\x01\x02", b"\x03"]}).stream_bytes("/s", method="POST")` is iterated
- **THEN** the iterator SHALL yield `b"\x01\x02"` then `b"\x03"` and then finish

#### Scenario: Canned response degrades to a single chunk
- **WHEN** `FakeFetchPort(responses={("GET", "/s"): Response(text="xyz", ...)}).stream("/s")` is iterated
- **THEN** the iterator SHALL yield exactly one chunk equal to `"xyz"`

#### Scenario: Canned response degrades to a single binary chunk for stream_bytes
- **WHEN** `FakeFetchPort(responses={("GET", "/b"): Response(text="", content=b"\xfe\xff", ...)}).stream_bytes("/b")` is iterated
- **THEN** the iterator SHALL yield `b"\xfe\xff"` and then finish

#### Scenario: Unregistered stream raises KeyError
- **WHEN** `FakeFetchPort().stream("/unknown")` or `FakeFetchPort().stream_bytes("/unknown")` is called
- **THEN** a `KeyError` SHALL be raised

#### Scenario: close records the abort
- **WHEN** `close()` is called on a `FakeFetchPort` `FetchStream` or `ByteFetchStream`
- **THEN** the `(method, url)` abort SHALL be recorded in `aborted_streams` for later assertion
- **AND** subsequent iteration SHALL finish without yielding further chunks

### Requirement: InProcessWorkerPort shall execute WebWorker handlers in-process

`webcompy_testing` SHALL provide `InProcessWorkerPort(*, noop=False, resolve_entrypoints=False, parent_scope=None)` implementing `WorkerPort`, and `TestRenderer` / `TestRendererResult` SHALL inject `WORKER_PORT_KEY` (wired with `parent_scope` bound to the render's `DIScope`) and expose `worker_port`. `InProcessWorkerPort` SHALL run the real `webcompy.worker` sidecar binary codec and `webcompy.rpc._dispatch` execution loop in-process against registered `WebWorker` handlers, inherit `parent_scope` (or the active `DIScope`) as the parent of each `WorkerServer.di_scope` so fake ports resolve via `inject()` inside worker handlers, share a single `WorkerServer` instance per `(worker_name, target)` across shared spawns and `inject_worker_peer(..., shared=True)` channels (while isolating `shared=False` dedicated sessions and newly re-registered `register()` overrides), and implement `bridge_peer` in-process so unit and component tests exercise full worker DI, Single-Writer sharing, P2P worker RPC, streaming, cancellation, and `fail_worker()` error propagation without browser runtimes.

#### Scenario: TestRenderer provides InProcessWorkerPort to components using use_worker

- **WHEN** a component using `use_worker(worker)` is rendered through `TestRenderer.render()`
- **THEN** `TestRenderer` SHALL provide an `InProcessWorkerPort` for `WORKER_PORT_KEY`, expose it via `result.worker_port`, and execute component worker RPC calls in-process

#### Scenario: InProcessWorkerPort preserves binary transferable round-tripping and errors

- **WHEN** a test invokes `Procedure`, `StreamingProcedure`, `batch()`, or `notify()` with `bytes` / `bytearray` / `memoryview` values or raised handler exceptions over `InProcessWorkerPort`
- **THEN** the binary sidecar extraction/rehydration codec SHALL execute end-to-end and handler errors SHALL surface as `RpcError` on the client

#### Scenario: TestRenderer provides InProcessWorkerPort and inherits fake ports inside worker handlers

- **WHEN** a component using `use_worker(worker)` is rendered through `TestRenderer.render()` (with custom fake ports or dependencies provided in the render or `parent_scope`)
- **THEN** `TestRenderer` SHALL provide an `InProcessWorkerPort` for `WORKER_PORT_KEY`, expose it via `result.worker_port`, and allow bound `WebWorker` procedures to resolve those fake ports via `inject()` and per-call cleanup via `inject(contextlib.AsyncExitStack)`

#### Scenario: InProcessWorkerPort shares a Single-Writer WorkerServer across use_worker and inject_worker_peer

- **WHEN** `db_worker` and `compute_worker` run under `InProcessWorkerPort` (either inside `TestRenderer` or standalone) and both a UI `WorkerClient` (`shared=True`) and `compute_worker` (`inject_worker_peer("local-db")`) invoke procedures mutating and reading state on `db_worker`
- **THEN** both channels SHALL multiplex onto the single `WorkerServer` instance for `db_worker` via `attach_channel`, preserving binary sidecar round-tripping, independent `req_id` streams, and coordinated `fail_worker()` failure propagation

### Requirement: InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution for split worker modules

`InProcessWorkerPort(*, noop=False, resolve_entrypoints=False)` SHALL default `resolve_entrypoints` to `False` so unit tests do not implicitly import heavyweight worker implementation modules. `InProcessWorkerPort.register_entrypoint(target, *, name=None) -> WebWorker` SHALL accept either a `"<module>:<attr>"` dotted entrypoint string or a `WorkerDescriptor` exposing a non-empty `entrypoint`, dynamically import and traverse the module attribute without requiring CLI packages, validate that the resolved object is a `WebWorker`, register it under `name` (defaulting to `target.name` for descriptors or the resolved `WebWorker.name`), and return it. When `resolve_entrypoints=True` and `noop=False`, `InProcessWorkerPort.spawn(worker)` SHALL lazily resolve any non-empty `worker.entrypoint` (`!= ""`) via `register_entrypoint()` when no explicit worker is already registered for `worker.name` and `worker` either is not a `WebWorker` or carries no bound RPC procedures or subscriptions, caching the resolved worker under `worker.name` and preserving `worker.name` on the resulting connection so `fail_worker(worker.name)` matches aliased workers; unregistered unbound `WebWorker` instances with `entrypoint == ""` SHALL still fall back to `worker` directly so unknown-method RPC behavior remains testable, while unregistered non-`WebWorker` descriptors with `entrypoint == ""` and any descriptor or string with whitespace-only or non-`str` entrypoints SHALL raise `WebComPyException`. Any worker explicitly registered via `register()` SHALL always take precedence.

#### Scenario: Default resolve_entrypoints False avoids importing heavy implementation modules

- **WHEN** an app declares a contract-only `WebWorker("math", entrypoint="missing_or_heavy.impl:worker")` with no bound handlers
- **AND** a test instantiates `InProcessWorkerPort()` (default `resolve_entrypoints=False`) and calls `port.register(mock_worker)`
- **THEN** `port.spawn(contract_worker)` SHALL route calls to `mock_worker` without importing `"missing_or_heavy.impl"`

#### Scenario: register_entrypoint explicitly loads and registers a split worker implementation

- **WHEN** a test calls `resolved = port.register_entrypoint("my_pkg.workers.math_impl:worker")` or `port.register_entrypoint(contract_worker)`
- **THEN** `InProcessWorkerPort` SHALL import the implementation module, verify the resolved object is a `WebWorker`, register it under the target worker name, return the resolved `WebWorker`, and execute calls against it on `spawn()`

#### Scenario: resolve_entrypoints True lazily resolves unbound descriptors and respects register overrides and noop mode

- **WHEN** `port = InProcessWorkerPort(resolve_entrypoints=True)` spawns an unregistered contract `WebWorker` whose `.rpc` has no bound procedures and whose `.entrypoint` points to a valid implementation `WebWorker`
- **THEN** `port.spawn(contract_worker)` SHALL import and cache the entrypoint `WebWorker` on first spawn and execute its bound handlers
- **AND** when `port.register(override_worker)` was called beforehand, `spawn()` SHALL use `override_worker` without importing `entrypoint`
- **AND** when `port = InProcessWorkerPort(noop=True, resolve_entrypoints=True)`, `spawn()` SHALL return an SSR no-op connection without importing `entrypoint`

#### Scenario: Invalid entrypoint or non-WebWorker target raises WebComPyException

- **WHEN** `register_entrypoint()` encounters an empty/whitespace or non-`str` entrypoint, malformed `<module>:<attr>` syntax, unimportable module, missing attribute, or non-`WebWorker` target, OR `spawn()` (with `resolve_entrypoints=True` on an unregistered unbound worker) encounters a non-`WebWorker` descriptor (even with `entrypoint == ""`) or a non-empty (`!= ""`) whitespace-only, non-`str`, malformed, unimportable, missing, or non-`WebWorker` entrypoint
- **THEN** `InProcessWorkerPort` SHALL raise `WebComPyException`

### Requirement: InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker for browserless pool testing

When `InProcessWorkerPort.spawn()` or `_spawn_dedicated()` receives a `WorkerDescriptor` whose `name` is `"__webcompy_executor__"` and no explicit override has been registered via `register()`, `InProcessWorkerPort` SHALL automatically resolve `webcompy.worker._executor_worker:executor_worker` regardless of `resolve_entrypoints`, allocating an isolated `WorkerServer` per dedicated pool slot.

#### Scenario: Components using use_worker_executor work under TestRenderer without manual registration

- **WHEN** a component calling `use_worker_executor()` and submitting a top-level function is rendered via `TestRenderer.render()`
- **THEN** `InProcessWorkerPort` SHALL spawn isolated in-process executor slots automatically and return decoded results without requiring `port.register()` or `resolve_entrypoints=True`

#### Scenario: Explicit override on InProcessWorkerPort still takes precedence

- **WHEN** a test explicitly registers a custom mock worker under `"__webcompy_executor__"` via `port.register(...)`
- **THEN** `InProcessWorkerPort` SHALL dispatch executor frames to the registered override instead of the default built-in executor worker

### Requirement: webcompy_testing SHALL provide test_rpc_context for browserless server RPC handler and middleware testing

`webcompy_testing` SHALL export `test_rpc_context` as a sync and async context manager entering an isolated child `DIScope` (`parent_scope` optional) providing normalized `RpcRequestContext` (`transport="in_process"` default), `RpcResponseMeta`, `contextlib.AsyncExitStack`, and optional `providers`, yielding a handle with `.request`, `.response`, `.scope`, and `.exit_stack`, and awaiting `exit_stack.aclose()` before `scope.dispose()` on `async with` exit.

#### Scenario: Unit-testing an authenticated RPC procedure and response cookie mutation in-process

- **WHEN** a unit test runs `async with test_rpc_context(headers={"Authorization": "Bearer t1"}, cookies={"sid": "old"}, providers={DbKey: fake_db}) as ctx:` and directly awaits a bound RPC implementation function that injects `RpcRequestContext`, `RpcResponseMeta`, `DbKey`, and `contextlib.AsyncExitStack`
- **THEN** the procedure SHALL read `ctx.request.header("authorization") == "Bearer t1"` and `fake_db`, record cookies/headers inspectable on `ctx.response`, and run its `AsyncExitStack` cleanup callbacks upon exiting the `async with` block
- **WHEN** synchronous `with test_rpc_context() as ctx:` is exited after registering an async callback on `ctx.exit_stack`
- **THEN** `RuntimeError` SHALL be raised instructing the caller to use `async with`

### Requirement: webcompy_testing shall provide FakeBlobUrlPort, FakeFilePort, FakeDownloadPort, and FakeDOMNode.click

`webcompy_testing` SHALL export:
- `FakeBlobUrlPort` implementing `BlobUrlPort` with deterministic `blob:fake://<n>` URLs, `active_urls: set[str]`, `revoked_urls: list[str]`, and `blobs: dict[str, tuple[bytes, str]]`.
- `FakeFilePort` implementing `FilePort` supporting extraction from `event.files`, `target.files` on `FakeDOMNode`, `FakeFilePort.create_drop_event(files)`, and `stage_files(files)` queue fallback, recording invocations in `extracted_events`.
- `FakeDownloadPort` implementing `DownloadPort` and recording `DownloadRecord(filename, data, mime_type)` items in `downloads: list[DownloadRecord]` (encoding `str` inputs to UTF-8 `bytes`).
- `FakeDOMNode.click()` incrementing `click_count: int` and dispatching a bubbling, cancelable `VirtualDOMEvent("click")`.

`TestRenderer.render()` SHALL provision all three fake ports by default and expose them on `TestRendererResult` as `blob_url_port`, `file_port`, and `download_port`.

#### Scenario: FakeDOMNode.click increments click_count and dispatches a click event
- **WHEN** `input_node.click()` is called on a `FakeDOMNode` rendered by `TestRenderer`
- **THEN** `input_node.click_count` SHALL increment by `1` and attached `"click"` event listeners SHALL fire

### Requirement: webcompy_testing shall provide FakeIndexedDBPort with quota simulation and worker DI inheritance

`webcompy_testing` SHALL export `FakeIndexedDBPort(initial: Mapping[str, bytes] | None = None, *, quota_bytes: int | None = None)` implementing `IndexedDBPort` over an instance-local in-memory dictionary, raising `StorageQuotaError` without mutating stored state whenever a `put()` would cause total stored bytes (`sum(len(v) for v in store.values())`) to exceed `quota_bytes`. `TestRenderer.render()` SHALL provision `FakeIndexedDBPort` for `INDEXED_DB_PORT_KEY`, expose it as `TestRendererResult.indexed_db_port`, and share it automatically with `InProcessWorkerPort` worker handlers via `WorkerServer` parent-scope DI inheritance.

#### Scenario: Worker procedure and UI component share FakeIndexedDBPort in TestRenderer
- **WHEN** a component rendered via `TestRenderer.render()` invokes a `WebWorker` procedure over `InProcessWorkerPort` that writes `await inject(INDEXED_DB_PORT_KEY).put("snap", b"sqlite-bytes")`
- **THEN** `await result.indexed_db_port.get("snap")` on the test result SHALL immediately return `b"sqlite-bytes"`

## Notes

### Note: Fetch-based realtime connections never finish their scheduled pump

The fetch-based SSE transport (`use_event_source` with a non-GET method) schedules a pump coroutine that only ends when the connection is closed. When such a composable is used in a test whose DI scope provides `FakeAsyncSchedulerPort`, `drain()` / `await_pending()` execute collected coroutines and await their completion — the never-ending pump SHALL therefore keep the drain blocked until the connection is closed. Tests exercising the fetch-based SSE path SHALL either run the pump on a real event loop (e.g. an `asyncio`-based test without the fake scheduler, or the fallback path) or close the connection before draining. This mirrors the existing WebSocket reconnection coroutine behavior.
