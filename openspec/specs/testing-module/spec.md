# Testing Module

## Purpose

WebComPy provides a standalone `webcompy_testing` package with reusable test utilities for component, server-rendering, RPC, worker, and realtime tests. Developers import `TestRenderer`, `FakeDOMNode`, fake port implementations, and scope helpers from the canonical package to render components to virtual DOM trees, query the structure, dispatch events, and assert on results without a browser. The legacy core testing subpackage currently exposes no public names and must not be used for testing imports. Fetch-based SSE tests using the fake scheduler must close the connection before draining, because the transport pump runs until close.

## Requirements

### Requirement: Testing package shall provide FakeDOMNode [REQ-TESTMOD-001]

- **Boundary**: `api`

`FakeDOMNode` (from `webcompy_testing`) SHALL subclass `VirtualDOMNode`, inheriting `DOMNode` tree, event, and property operations and attribute methods (`setAttribute`, `getAttribute`, `removeAttribute`, `hasAttribute`, `getAttributeNames`) while incrementing `setAttribute_count`; it SHALL add `textContent_write_count`, `__webcompy_prerendered_node__ = False`, and a `__setattr__` attribute-proxying guard.

#### Scenario: [API] Fake node defaults

- **WHEN** `FakeDOMNode("div")` is created
- **THEN** `nodeName` SHALL be `"DIV"`, `nodeType` SHALL be `1`, `__webcompy_node__` SHALL be `True`, and `__webcompy_prerendered_node__` SHALL be `False`

#### Scenario: [API] Inherited tree and event operations work

- **WHEN** a child is appended via `appendChild` and a `VirtualDOMEvent("click")` is dispatched on `FakeDOMNode`
- **THEN** `parentNode` and `childNodes` SHALL reflect the append and registered handlers SHALL receive the event

### Requirement: FakeDOMNode splitText SHALL follow the DOM Text.splitText contract with UTF-16 offsets [REQ-TESTMOD-002]

- **Boundary**: `api`

`FakeDOMNode.splitText(offset)` SHALL split text at a UTF-16 code-unit offset, truncate the receiver to the head span, insert a new `FakeDOMNode("#text", ...)` tail immediately after the receiver, and return it. Surrogate-pair splits SHALL yield lone-surrogate halves. Non-text receivers SHALL raise `TypeError` and out-of-range offsets SHALL raise `IndexError`.

#### Scenario: [API] Split at a code-unit boundary

- **WHEN** text holding an astral character plus a following character is split at offset two
- **THEN** the receiver SHALL hold the astral character and the returned node SHALL hold the following character

#### Scenario: [API] Split inside a surrogate pair mirrors the browser

- **WHEN** the same text is split at offset one
- **THEN** the receiver and returned node SHALL hold the lone surrogate halves in order

#### Scenario: [API] Invalid splits raise typed errors

- **WHEN** `splitText` is called on an element node or with an offset outside `[0, utf16_length]`
- **THEN** `TypeError` or `IndexError` SHALL be raised respectively

### Requirement: FakeBrowserDOMPort shall search its internal document tree and dispatch document listeners [REQ-TESTMOD-003]

- **Boundary**: `contract`

`FakeBrowserDOMPort` SHALL subclass `ServerDOMPort`, returning `FakeDOMNode` from `create_element()` and `create_text_node()` over a persistent internal `html`/`head`/`body` tree searched by `query_selector()` and `get_element_by_id()`. `add_document_event_listener(event_type, handler)` SHALL store handlers per instance, return idempotent cleanup, and `dispatch_document_event(event_type, event)` SHALL invoke a snapshot.

#### Scenario: [Contract] Created nodes and internal tree queries work

- **WHEN** an element is created and the head is queried and mutated
- **THEN** subsequent `query_selector` and `get_element_by_id` calls SHALL find the appended element

#### Scenario: [Contract] Unmatched selector returns nothing

- **WHEN** a selector matches no node in the internal tree
- **THEN** the query SHALL return `None`

#### Scenario: [Contract] Document listeners dispatch and clean up idempotently

- **WHEN** a handler is registered via `add_document_event_listener`, dispatched via `dispatch_document_event`, and its cleanup is called twice
- **THEN** the handler SHALL run once per dispatch before cleanup and never after, without error

### Requirement: FakeBrowserHostPort shall schedule synchronously and dispatch window listeners [REQ-TESTMOD-004]

- **Boundary**: `contract`

`FakeBrowserHostPort` SHALL implement `HostPort`: `schedule_macro_task(callback)` SHALL run synchronously and `create_js_global_getter(name)` SHALL return a `None`-returning callable. `add_window_event_listener(event_type, handler)` SHALL record instance-local handlers with idempotent cleanup, and `dispatch_window_event(event_type, event)` SHALL dispatch over a snapshot.

#### Scenario: [Contract] Global getter yields nothing

- **WHEN** `create_js_global_getter(name)` is called for any name
- **THEN** calling the returned getter SHALL return `None`

#### Scenario: [Contract] Window listeners dispatch independently

- **WHEN** two handlers register via `add_window_event_listener` for one event type and one cleanup runs before `dispatch_window_event`
- **THEN** only the remaining handler SHALL run

### Requirement: FakeBrowserFFIPort and FakeFetchPort shall satisfy their port contracts [REQ-TESTMOD-005]

- **Boundary**: `contract`

`FakeBrowserFFIPort` SHALL implement `FFIPort` (`create_proxy` returning a `MagicMock` wrap, `destroy_proxy`, `is_none`, `to_js` returning the value unchanged, `assign` calling `target.update(source)`). `FakeFetchPort(responses=...)` SHALL match `(method, url)` keys in `responses`, expose `requests: list[RecordedRequest]`, and raise `KeyError` listing available keys when unmatched.

#### Scenario: [Contract] FFI conversion and assignment delegate

- **WHEN** `to_js(val)` and `assign(target, source)` are called on `FakeBrowserFFIPort`
- **THEN** `val` SHALL be returned unchanged and `target` SHALL reflect `source`

#### Scenario: [Contract] Canned fetch response by key

- **WHEN** `fetch(method=..., url=...)` is called with a registered `(method, url)` key
- **THEN** the registered `Response` SHALL be returned and recorded in `requests`, and an unregistered key SHALL raise `KeyError`

### Requirement: Testing package shall provide format_html for canonical HTML comparison [REQ-TESTMOD-006]

- **Boundary**: `api`

`format_html(html: str) -> str` SHALL normalize HTML via `beautifulsoup4` parsing and re-serialization so equivalent markup compares identically regardless of whitespace or attribute order. `TestRendererResult.to_html(pretty=True)` SHALL use `format_html()`.

#### Scenario: [API] Equivalent HTML canonicalizes identically

- **WHEN** two equivalent HTML strings differing in whitespace or attribute order are passed to `format_html`
- **THEN** the outputs SHALL be identical

### Requirement: Testing package shall provide mock_app_run for importing modules that call app.run() at module level [REQ-TESTMOD-007]

- **Boundary**: `api`

`mock_app_run()` SHALL return a context manager temporarily replacing `WebComPyApp.run` with a no-op so modules calling it at import time load without error. The original `WebComPyApp.run` SHALL be restored on exit even when the block raises.

#### Scenario: [API] Import under the mock succeeds and restores

- **WHEN** a module calling `app.run()` at import time is imported inside `with mock_app_run():`
- **THEN** the import SHALL succeed and `WebComPyApp.run` SHALL be restored after exit

#### Scenario: [API] Restoration survives exceptions

- **WHEN** an exception raised inside `with mock_app_run():` propagates
- **THEN** `WebComPyApp.run` SHALL still be restored

### Requirement: Testing package shall provide scope helpers [REQ-TESTMOD-008]

- **Boundary**: `api`

`create_test_app(*, root_component, **config_overrides)` SHALL filter overrides to `WebComPyAppConfig` fields and return a reusable `WebComPyApp`. Calling `app.create_render_context(path)` SHALL isolate DI, component-store, and router state per context and provision ports automatically; `create_browser_scope` and `create_server_scope` SHALL remain absent.

#### Scenario: [API] Factory filters overrides and returns a reusable app

- **WHEN** `create_test_app(root_component=MyRoot, base_url="/custom/")` is called with valid overrides
- **THEN** a configured `WebComPyApp` SHALL be returned and SHALL serve multiple `create_render_context()` calls

#### Scenario: [API] Render contexts isolate state

- **WHEN** two render contexts are created via `app.create_render_context()` from one test application
- **THEN** each SHALL have isolated DI, component-store, and router state

### Requirement: render_app_html shall provide a one-call SSR helper [REQ-TESTMOD-009]

- **Boundary**: `api`

`render_app_html(app, path="/", **kwargs)` SHALL be a synchronous helper that creates a render context via `app.create_render_context(path)`, drains pending async tasks, forwards `**kwargs` to `generate_html(ctx, **kwargs)`, disposes `ctx` in `finally`, and returns the HTML string.

#### Scenario: [API] One-call generation returns route HTML disposed

- **WHEN** `render_app_html(app, path="/about", ...)` is called for a route with generation parameters
- **THEN** the returned string SHALL be the full server HTML for that route and `ctx` SHALL be disposed

### Requirement: Testing package shall provide a run_sync helper for calling async code from sync contexts [REQ-TESTMOD-010]

- **Boundary**: `api`

`run_sync(coro)` SHALL execute a coroutine from synchronous code: without a running loop it SHALL call `asyncio.run(coro)`; with a running loop it SHALL apply `nest_asyncio2.apply(loop)` once and run `loop.run_until_complete(coro)`, returning its result without raising on Python 3.14+.

#### Scenario: [API] No running loop starts a new loop

- **WHEN** `run_sync(coro)` runs outside any event loop
- **THEN** the coroutine result SHALL be returned

#### Scenario: [API] Running loop is patched once and reused

- **WHEN** `run_sync(coro)` runs inside an active event-loop test
- **THEN** the loop SHALL be patched via `nest_asyncio2` and the coroutine SHALL complete with its result

#### Scenario: [API] Event loop shuts down without timeout error on Python 3.14+ after run_sync

- **WHEN** `asyncio.run(...)` executes code that invokes `run_sync(coro)` on CPython 3.14+
- **THEN** `asyncio.run()` SHALL exit without raising a task-timeout `RuntimeError`

### Requirement: create_test_asgi_app shall provide a lightweight ASGI app for SSR testing [REQ-TESTMOD-011]

- **Boundary**: `contract`

`create_test_asgi_app(app)` SHALL return a Starlette ASGI app with a catch-all `{path:path}` route in history mode or `/` otherwise. Each request SHALL create `app.create_render_context(path)`, drain pending tasks, render HTML, dispose `ctx` in `finally`, and return `HTMLResponse`, skipping dependency resolution, wheel building, and asset downloads.

#### Scenario: [Contract] Full pipeline renders through the ASGI app

- **WHEN** a request for a page path is sent through `httpx` ASGI transport against `create_test_asgi_app(app)`
- **THEN** the response status SHALL be `200` and contain the rendered component text

#### Scenario: [Contract] Dependency injection is active per request

- **WHEN** a component calls `inject(...)` for a value provided via `app.provide(...)` during rendering
- **THEN** the rendered HTML SHALL contain the provided value and each request SHALL use a fresh context

### Requirement: TestRenderer shall render components to virtual DOM trees [REQ-TESTMOD-012]

- **Boundary**: `api`

`TestRenderer.render(component)` SHALL render in a browser-style scope with `FakeBrowserDOMPort`/`FakeBrowserHostPort`, mount into fake `<body>`, and return a `TestRendererResult` with `query_selector`, `query_selector_all`, `find_by_text`, `find_by_attribute`, `to_html(*, pretty=False)`, `assert_element_count`, `assert_has_class`, `body_node`, and `close()`. Dispatched `VirtualDOMEvent` updates SHALL mutate the tree directly; `close()` SHALL dispose the DI scope.

#### Scenario: [API] Rendering and querying a simple component

- **WHEN** `result = TestRenderer.render(component)` is queried with `query_selector`, `query_selector_all`, `find_by_text`, and `find_by_attribute`
- **THEN** the matching `VirtualDOMNode` instances and counts SHALL reflect the rendered tree

#### Scenario: [API] Event dispatch mutates the tree immediately

- **WHEN** `button.dispatchEvent(VirtualDOMEvent("click"))` fires on a signal-bound button
- **THEN** dependent text SHALL reflect the updated value immediately with no rerender step

#### Scenario: [API] Synchronous on_after_rendering macro-task execution after dispatchEvent

- **WHEN** a component registers an `on_after_rendering` hook scheduled via `FakeBrowserHostPort.schedule_macro_task`
- **THEN** the macro-task callback SHALL execute synchronously without waiting for an external timer

#### Scenario: [API] HTML and assertion helpers agree with the tree

- **WHEN** `result.to_html()`, `result.assert_element_count(...)`, and `result.assert_has_class(...)` run against a matching tree
- **THEN** `to_html()` SHALL match `ServerDOMPort.render_html` and assertions SHALL pass without raising

### Requirement: Canonical testing package imports [REQ-TESTMOD-013]

- **Boundary**: `api`

The standalone testing package SHALL be the canonical import source for all testing utilities. The legacy testing subpackage inside the core currently exposes no public names, so test code SHALL NOT import testing utilities from it.

#### Scenario: [API] Canonical imports succeed

- **WHEN** a developer imports the renderer, fake node, app factory, HTML helper, ASGI factory, and sync runner from the canonical package
- **THEN** every import SHALL succeed

#### Scenario: [API] Legacy subpackage exposes no testing names

- **WHEN** a developer imports the test renderer from the legacy core subpackage
- **THEN** the import SHALL fail because that subpackage currently defines no public names

### Requirement: Testing package shall provide a FakeEventSourcePort [REQ-TESTMOD-014]

- **Boundary**: `contract`

`FakeEventSourcePort` SHALL implement `EventSourcePort` with an instance-local `(url, events)` registry returning idempotent cleanup. `emit_open`, `emit_event`, `emit_error`, and `emit_close` helpers SHALL invoke snapshotted callbacks without network access, and `TestRenderer.render()` SHALL expose `event_source_port`.

#### Scenario: [Contract] Scripted delivery reaches only matching registrations

- **WHEN** a connection opens for a URL and `emit_event` delivers an event for that URL
- **THEN** only matching registration callbacks SHALL run and no network access SHALL occur

#### Scenario: [Contract] Cleanup is idempotent and instance-local

- **WHEN** one of two same-URL cleanups is called twice and `emit_event` follows
- **THEN** no error SHALL occur and only the remaining registration SHALL receive events

### Requirement: Testing package shall provide a FakeWebSocketPort [REQ-TESTMOD-015]

- **Boundary**: `contract`

`FakeWebSocketPort` SHALL implement `WebSocketPort` keyed by `(url, protocols)` in instance-local state. Sent `str`/`bytes` frames SHALL record in order, `close()` SHALL unregister idempotently, and `emit_message`, `emit_binary`, `emit_open`, `emit_error`, and `emit_close` SHALL invoke snapshotted callbacks (`TestRendererResult.websocket_port`).

#### Scenario: [Contract] Scripted deliveries reach subscribers

- **WHEN** `emit_message` and `emit_binary` deliver text and binary frames for an open connection URL
- **THEN** the recorded callbacks SHALL receive each payload in order

#### Scenario: [Contract] Sent frames are recorded in order

- **WHEN** text and binary frames are sent through a fake handle
- **THEN** the connection sent-frame log SHALL equal the sent sequence

#### Scenario: [Contract] Close delivery carries code and reason

- **WHEN** `emit_close` delivers a close with code and reason
- **THEN** the close callback SHALL receive the code, reason, and cleanliness flag

### Requirement: FakeFetchPort shall implement streaming with scripted chunks [REQ-TESTMOD-016]

- **Boundary**: `contract`

`FakeFetchPort` SHALL accept `streams` and `byte_streams` `(method, url)` maps and implement `stream()` (`FetchStream`, default `200 text/event-stream`) and `stream_bytes()` (`ByteFetchStream`, default `200 application/vnd.webcompy.rpc-stream+bin`). Unmatched keys fall back to canned `Response` as one chunk or raise `KeyError`; `close()` records in `aborted_streams`.

#### Scenario: [Contract] Scripted text and binary chunks yield in order

- **WHEN** `stream()` and `stream_bytes()` iterate registered `streams` and `byte_streams`
- **THEN** each SHALL yield its registered chunks in order and then finish

#### Scenario: [Contract] Canned response degrades to one chunk

- **WHEN** no scripted stream is registered for a key that has a canned `Response`
- **THEN** streaming SHALL yield the body as exactly one chunk

#### Scenario: [Contract] Unregistered stream raises and close records abort

- **WHEN** an unregistered stream is requested and a registered stream calls `close()` mid-iteration
- **THEN** `KeyError` SHALL be raised for the former and the `(method, url)` abort SHALL be recorded in `aborted_streams` for the latter

### Requirement: InProcessWorkerPort shall execute worker handlers in-process with sharing [REQ-TESTMOD-017]

- **Boundary**: `contract`

`InProcessWorkerPort(*, noop=False, resolve_entrypoints=False, parent_scope=None)` SHALL run real `WebWorker` handlers in-process (`TestRendererResult.worker_port`), inherit `parent_scope` into `WorkerServer.di_scope`, multiplex `shared=True` and `bridge_peer` channels onto one server per worker while isolating `shared=False`, and support `fail_worker()`.

#### Scenario: [Contract] Renderer-provided port executes worker calls

- **WHEN** a component using `use_worker` is rendered through `TestRenderer.render()`
- **THEN** calls SHALL execute in-process and `result.worker_port` SHALL expose the `InProcessWorkerPort`

#### Scenario: [Contract] Binary values and handler errors round-trip

- **WHEN** binary values and raising handlers are invoked through `InProcessWorkerPort`
- **THEN** values SHALL round-trip and handler failures SHALL surface as `RpcError`

#### Scenario: [Contract] Shared worker state multiplexes across channels

- **WHEN** a shared client and a `bridge_peer` channel both call one worker
- **THEN** both SHALL reach the single shared server with independent streams and coordinated `fail_worker()` failure

### Requirement: InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution [REQ-TESTMOD-018]

- **Boundary**: `contract`

`InProcessWorkerPort` SHALL default `resolve_entrypoints=False`. `register_entrypoint(target, *, name=None) -> WebWorker` SHALL import, validate, register, and return the target `WebWorker`; `register(worker)` overrides take precedence. With `resolve_entrypoints=True` and `noop=False`, spawning an unbound descriptor resolves lazily; invalid targets raise `WebComPyException`.

#### Scenario: [Contract] Default mode never imports the implementation module

- **WHEN** a contract-only worker is spawned in default mode (`resolve_entrypoints=False`) after `register(mock_worker)`
- **THEN** calls SHALL route to the mock without importing the implementation module

#### Scenario: [Contract] Explicit and lazy resolution load real handlers

- **WHEN** an entrypoint is registered via `register_entrypoint(...)` or resolved lazily on `spawn()` with `resolve_entrypoints=True`
- **THEN** the implementation SHALL be imported once, cached, and its handlers SHALL execute

#### Scenario: [Contract] No-op mode and overrides skip resolution

- **WHEN** `noop=True` is set or an explicit `register()` override exists
- **THEN** spawning SHALL NOT import the entrypoint and SHALL use the override or no-op `InProcessWorkerConnection`

#### Scenario: [Contract] Invalid entrypoints raise the framework exception

- **WHEN** `register_entrypoint()` or lazy resolution meets a malformed, missing, or non-`WebWorker` target
- **THEN** `WebComPyException` SHALL be raised

### Requirement: InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker [REQ-TESTMOD-019]

- **Boundary**: `contract`

Spawning `"__webcompy_executor__"` without a `register()` override SHALL auto-resolve the built-in executor worker regardless of `resolve_entrypoints`, allocating an isolated server per dedicated pool slot. An explicit `register()` under `"__webcompy_executor__"` SHALL take precedence.

#### Scenario: [Contract] Executor calls work without manual registration

- **WHEN** a component submits a top-level function through `use_worker_executor()` under `TestRenderer.render()`
- **THEN** isolated slots SHALL execute in-process and return decoded results

#### Scenario: [Contract] Explicit executor override wins

- **WHEN** a mock worker is registered under `"__webcompy_executor__"` via `register(...)`
- **THEN** executor frames SHALL dispatch to the override

### Requirement: Testing package SHALL provide test_rpc_context for browserless server RPC testing [REQ-TESTMOD-020]

- **Boundary**: `api`

`test_rpc_context` SHALL provide sync and async context managers entering an isolated child `DIScope` with `RpcRequestContext`, `RpcResponseMeta`, `contextlib.AsyncExitStack`, and optional providers, yielding `RpcTestContextHandle(request, response, scope, exit_stack)`. Async exit SHALL close `exit_stack` before `scope.dispose()`; sync exit with async callbacks raises `RuntimeError`.

#### Scenario: [API] Async context exercises handlers and cleans up in order

- **WHEN** a bound handler is awaited inside `async with test_rpc_context(...)` with headers, cookies, and providers
- **THEN** injected request, response, and provider values SHALL be visible on `RpcTestContextHandle` and `exit_stack` callbacks SHALL run on exit

#### Scenario: [API] Synchronous exit with async callbacks raises

- **WHEN** synchronous `with test_rpc_context()` exits after an async callback is registered on `exit_stack`
- **THEN** `RuntimeError` directing the caller to `async with` SHALL be raised

### Requirement: Testing package shall provide blob, file, download fakes and fake node click [REQ-TESTMOD-021]

- **Boundary**: `contract`

`webcompy_testing` SHALL export `FakeBlobUrlPort`, `FakeFilePort`, `FakeDownloadPort`, `DownloadRecord`, and `FakeDOMNode.click()`. `TestRenderer.render()` SHALL provision all three ports on `TestRendererResult` (`blob_url_port`, `file_port`, `download_port`). Blob URLs, staged files, extracted events, download records with UTF-8 string encoding, and bubbling cancelable click dispatch with `click_count` SHALL behave as fake counterparts.

#### Scenario: [Contract] Renderer provisions file fakes and click dispatches

- **WHEN** a component is rendered via `TestRenderer.render()` and `node.click()` is invoked
- **THEN** `blob_url_port`, `file_port`, and `download_port` SHALL be exposed on the result and `click_count` SHALL increment with listeners fired

### Requirement: Testing package shall provide FakeIndexedDBPort with quota simulation and worker sharing [REQ-TESTMOD-022]

- **Boundary**: `contract`

`FakeIndexedDBPort(initial=None, *, quota_bytes=None)` SHALL store bytes in an instance-local map and raise `StorageQuotaError` without mutating state when a write exceeds `quota_bytes`. `TestRenderer.render()` SHALL provision it (`indexed_db_port`) and share it with `InProcessWorkerPort` handlers via parent-scope inheritance.

#### Scenario: [Contract] Worker and UI share the fake store

- **WHEN** a worker procedure writes bytes via `INDEXED_DB_PORT_KEY` and the test reads from `result.indexed_db_port`
- **THEN** the exact bytes SHALL be returned immediately

#### Scenario: [Contract] Quota overflow raises without mutation

- **WHEN** a write would exceed `quota_bytes`
- **THEN** `StorageQuotaError` SHALL be raised and prior stored bytes SHALL remain unchanged

### Requirement: Fetch-based SSE pump guidance with the fake scheduler [REQ-TESTMOD-023]

- **Boundary**: `api`

Because a fetch-based SSE pump using `FakeAsyncSchedulerPort` runs until connection close, calling `await_pending()` while the pump remains open SHALL block until the connection closes. Tests using `FakeAsyncSchedulerPort` with fetch-based event sources SHALL close the connection before draining or run the pump on a real event loop.

#### Scenario: [API] Draining waits for pump termination

- **WHEN** a draining call runs on `FakeAsyncSchedulerPort` while a fetch-based pump is still open
- **THEN** draining SHALL NOT complete until the connection is closed

### Requirement: Testing package shall export helper fake ports and restore_signal_values [REQ-TESTMOD-024]

- **Boundary**: `api`

`webcompy_testing` SHALL export `FakeAsyncSchedulerPort`, `FakeCustomElementPort`, `FakeHistoryPort`, `FakeMediaQueryPort` (including `set_query(query: str, matches: bool)` driving `matches()` and notifying active `subscribe()` callbacks until unsubscribed), `FakeStoragePort`, `FakeTransitionPort`, and `restore_signal_values` (default-provisioned on `TestRendererResult` as `transition_port`, `media_query_port`, and `storage_port`).

#### Scenario: [API] All helper fake ports and restore_signal_values import from webcompy_testing

- **WHEN** a test imports `FakeAsyncSchedulerPort`, `FakeCustomElementPort`, `FakeHistoryPort`, `FakeMediaQueryPort`, `FakeStoragePort`, `FakeTransitionPort`, and `restore_signal_values` from `webcompy_testing` and toggles `FakeMediaQueryPort.set_query("(max-width: 640px)", True)`
- **THEN** all symbols SHALL import without error, `TestRendererResult` SHALL expose `transition_port`, `media_query_port`, and `storage_port`, and `set_query` SHALL update `matches()` and notify active subscribers until unsubscribed

### Requirement: Testing package shall export FakeClipboardPort and provision it on TestRendererResult [REQ-TESTMOD-025]

- **Boundary**: `api`

`webcompy_testing` SHALL export `FakeClipboardPort` (`noop: bool = False`, recording written strings in `written: list[str]`, and supporting `fail_with: Exception | None = None` which raises without appending to `written`), and `TestRendererResult` SHALL expose the default-provisioned instance as `clipboard_port`.

#### Scenario: [API] FakeClipboardPort records writes and simulates failures on TestRendererResult

- **WHEN** a component rendered with `TestRenderer.render()` injects `CLIPBOARD_PORT_KEY` and calls `write_text("abc")` against default and `fail_with=PermissionError()` instances
- **THEN** `noop` SHALL be `False`, `result.clipboard_port.written` SHALL equal `["abc"]` on success, and `write_text` SHALL raise `PermissionError` without appending to `written` when `fail_with` is set
