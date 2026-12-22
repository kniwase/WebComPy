# Async Rendering Pipeline

## Purpose

The rendering pipeline supports async component definitions, async lifecycle hooks, and async child rendering. Sibling children are still rendered sequentially to preserve DOM ordering and short-circuit semantics (see the "Sibling children shall render sequentially" requirement below). When a component definition, lifecycle hook, or child rendering involves an async operation, the pipeline awaits it. Existing synchronous code continues to work without modification — `inspect.iscoroutinefunction()` transparently detects async callables and awaits them, while sync callables execute directly.

This enables future async SSR capabilities (per-route data fetching, streaming) and allows developers to use `async def` lifecycle hooks for I/O-bound operations (API calls, async resource loading) without blocking the event loop.

## Requirements

### Requirement: The rendering pipeline shall support async _render() methods

`ElementAbstract._render()`, `ElementWithChildren._render()`, `DynamicElement._render()`, `RepeatElement._render()`, `SwitchElement._render()`, `Component._render()`, and `AppDocumentRoot._render()` SHALL be `async def` methods. All callers of these methods SHALL `await` them. The `_mount_node()` method SHALL remain synchronous since DOM operations are not async.

`_hydrate_node()` SHALL remain synchronous in this change. `ElementAbstract._hydrate_node()`, `ElementWithChildren._hydrate_node()`, and `DynamicElement._hydrate_node()` SHALL be `def` methods. All `_hydrate_node()` callers SHALL call them directly (no `await`). `DynamicElement._hydrate_node()` SHALL schedule the hydration render of ALL of its children — including children whose nodes were adopted (mounted) — via `inject(ASYNC_SCHEDULER_PORT_KEY).schedule(...)`, attaching a done callback that logs exceptions via `webcompy.logging.error`. Attaching the render for adopted children SHALL NOT double-render: the hydration render of a child SHALL be scheduled exactly once (either by the hydrating parent's pass or by an ancestor dynamic container's pass), and containers relying on the hydration-render flag SHALL continue to suppress the inline render chain for their children during the initial hydration. This eliminates the `RuntimeWarning: coroutine ... was never awaited`, ensures async render errors surface in the log, ensures adopted children complete their render (reactive setup), and routes all task scheduling through the central port so that server-side renders guarantee task completion before context disposal.

#### Scenario: Rendering a component in the browser
- **WHEN** `app.run()` is called in the browser
- **THEN** the async render pipeline SHALL be scheduled via `resolve_async(ctx._root._render())`
- **AND** the component tree SHALL render correctly as before

#### Scenario: Rendering a component during SSG
- **WHEN** `generate_html()` is called during static site generation
- **THEN** `await app_root._render()` SHALL be called within the async pipeline
- **AND** the HTML output SHALL match the previous synchronous output

#### Scenario: Backward compatibility of sync _render() callers
- **WHEN** existing code calls `await element._render()` on an element that performs no async operations
- **THEN** the behavior SHALL be identical to the previous synchronous `_render()` call

#### Scenario: Adopted child of a hydrated dynamic container is rendered exactly once
- **WHEN** hydration adopts a child of a dynamic container from prerendered DOM
- **THEN** exactly one hydration render SHALL be scheduled for that child
- **AND** the inline render chain SHALL NOT render the same child during the initial hydration pass

### Requirement: Sync-only leaf elements shall inherit a default no-op async _render()

`Element._render()` (the base class inherited by `TextElement`, `VoidElement`, `InputElement`, and other sync-only leaf elements) SHALL be `async def` but SHALL have a default implementation with no `await` points. `_mount_node()` is called synchronously (not awaited) since it remains a sync method. The `async def` signature makes the method a coroutine that resolves immediately, so callers can `await` it without change. Custom user elements that override `_render()` SHALL follow the same pattern: if their `_render()` contains no async operations, `async def _render(self)` with no `await` points is valid Python and SHALL work correctly.

#### Scenario: TextElement._render() remains sync internally
- **WHEN** `TextElement._render()` is called as `await text._render()`
- **THEN** the method SHALL be `async def` but SHALL contain zero `await` expressions
- **AND** the text node SHALL be mounted to the DOM identically to the pre-async behavior

#### Scenario: VoidElement._render() remains sync internally
- **WHEN** `VoidElement._render()` (e.g., `<br>`, `<img>`) is called
- **THEN** SHALL complete without performing any actual async I/O
- **AND** the element SHALL be mounted correctly

#### Scenario: User-defined sync element overrides _render()
- **WHEN** a developer subclasses `ElementWithChildren` and overrides `_render()` as `async def` with no await points
- **THEN** calling `await element._render()` SHALL work identically to a sync override
- **AND** no special migration steps SHALL be required

### Requirement: Sibling children shall render sequentially

`ElementWithChildren._render()` and `AppDocumentRoot._render()` SHALL render child elements sequentially using `for child in self._children: await child._render()`. Each child's `_render()` SHALL be awaited before the next child begins. This preserves the DOM ordering guarantees of the pre-async pipeline and avoids race conditions in DOM manipulation.

This is a behavioral match to the current sequential rendering pipeline. With sync rendering, children are processed one by one and an exception in child N aborts rendering immediately (children N+1 are never rendered). The async pipeline preserves this exact behavior: `await child._render()` for each child in order, and an exception aborts the sequence immediately without rendering subsequent children.

> **Future enhancement**: Parallel rendering via `asyncio.gather()` is identified as a future performance optimization. It will require careful DOM ordering guarantees, atomic cleanup of failed siblings, and ContextVar isolation across concurrent tasks. See the "Future Work" section.

#### Scenario: Rendering multiple sibling children
- **WHEN** `ElementWithChildren._render()` is called with 3 children
- **THEN** `await child1._render()` SHALL be called first
- **AND** after child1 completes, `await child2._render()` SHALL be called
- **AND** after child2 completes, `await child3._render()` SHALL be called
- **AND** the parent SHALL continue only after all 3 children complete

#### Scenario: Sibling rendering preserves DOM order
- **WHEN** children are rendered sequentially
- **THEN** DOM node indices (`_node_idx`) SHALL be assigned before each child renders
- **AND** the final DOM order SHALL match the children list order exactly

#### Scenario: One child raises during sibling rendering
- **WHEN** one child's `_render()` raises an unexpected exception during sequential rendering
- **THEN** the exception SHALL propagate immediately via the `await`
- **AND** subsequent children SHALL NOT be rendered (sequential short-circuit semantics)
- **AND** the exception SHALL be re-raised to the caller
- **AND** any previously rendered siblings SHALL remain in the DOM (no cleanup needed since no siblings were rendered after the failing one)

#### Scenario: _active_consumer and _active_di_scope ContextVar preservation during sequential rendering
- **WHEN** children are rendered sequentially
- **THEN** each child's `_render()` SHALL inherit the parent's ContextVar state naturally via the single `await` chain
- **AND** no manual ContextVar snapshot/restore SHALL be needed for sequential rendering
- **AND** ContextVar state SHALL NOT leak between siblings because siblings execute one at a time

### Requirement: Lifecycle hooks shall support async callables

`on_before_rendering` and `on_after_rendering` hooks SHALL accept both synchronous and asynchronous callables. `Component._render()` SHALL use `inspect.iscoroutinefunction()` to detect async hooks and `await` them. Synchronous hooks SHALL be called directly without wrapping.

#### Scenario: Using a sync on_before_rendering hook
- **WHEN** a component defines `@on_before_rendering def setup(self): ...` (synchronous)
- **THEN** the hook SHALL be called directly during `_render()` without awaiting
- **AND** the behavior SHALL be identical to the pre-async pipeline

#### Scenario: Using an async on_before_rendering hook
- **WHEN** a component defines `@on_before_rendering async def setup(self): ...` (asynchronous)
- **THEN** `Component._render()` SHALL `await` the hook
- **AND** the hook SHALL complete before rendering proceeds

#### Scenario: Using an async on_after_rendering hook
- **WHEN** a component defines `@on_after_rendering async def post_render(self): ...` (asynchronous)
- **THEN** `Component._render()` SHALL `await` the hook after rendering completes
- **AND** the behavior SHALL be identical to sync hooks for DOM update purposes

#### Scenario: Async on_after_rendering during route navigation
- **WHEN** an async `on_after_rendering` hook is deferred via `start_defer_after_rendering()`
- **THEN** the hook SHALL be scheduled via the host port's `schedule_macro_task()` mechanism, which wraps it as `lambda: aio_run(async_hook())` — `aio_run()` internally calls `asyncio.ensure_future()` (browser) or `loop.create_task()` (server)
- **AND** the `schedule_macro_task()` + `aio_run()` pair ensures the hook runs asynchronously within the event loop after the current synchronous execution finishes

### Requirement: Context shall accept async lifecycle hooks

`Context.on_before_rendering()`, `Context.on_after_rendering()`, and `Context.on_before_destroy()` SHALL accept both `Callable[[], Any]` and `Callable[[], Coroutine[Any, Any, Any]]` as arguments. The standalone decorator functions `@on_before_rendering`, `@on_after_rendering`, and `@on_before_destroy` SHALL also accept async callables.

#### Scenario: Registering an async on_before_rendering hook via context method
- **WHEN** a developer calls `context.on_before_rendering(async_hook)` inside a component setup function
- **THEN** the async callable SHALL be stored as the hook
- **AND** `Component._render()` SHALL detect it via `iscoroutinefunction()` and `await` it

#### Scenario: Registering an async on_after_rendering hook via decorator
- **WHEN** a developer uses `@on_after_rendering async def hook(): ...` inside a function-style component
- **THEN** the async callable SHALL be registered as the hook
- **AND** `Component._render()` SHALL `await` it during rendering

### Requirement: ComponentProperty shall accept async lifecycle hooks in its type definition

The `ComponentProperty` TypedDict SHALL type `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` as `Callable[[], Any] | Callable[[], Coroutine[Any, Any, Any]]` to reflect that both sync and async callables are valid.

#### Scenario: Type checking a ComponentProperty with async hooks
- **WHEN** a developer passes an async callable as `on_before_rendering` in a `ComponentProperty`
- **THEN** a type checker SHALL accept it without error

### Requirement: generate_html() shall be async

`generate_html()` SHALL be an `async def` function returning `str`. Callers SHALL `await` it. This applies to both SSG (`_generate.py`) and dev server (`_server.py`) contexts.

#### Scenario: Calling generate_html() during SSG
- **WHEN** `generate_static_site()` calls `await generate_html(app, ...)`
- **THEN** the HTML SHALL be generated correctly
- **AND** the output SHALL match the previous synchronous output

#### Scenario: Calling generate_html() in the dev server
- **WHEN** the Starlette ASGI handler calls `await generate_html(app, ...)`
- **THEN** the HTML SHALL be generated correctly
- **AND** the response SHALL be returned to the client

### Requirement: generate_static_site() shall be async

`generate_static_site()` SHALL be an `async def` function. The CLI entry point SHALL use `asyncio.run()` to call it. Internal calls to `generate_html()` SHALL be awaited.

#### Scenario: Running SSG from CLI
- **WHEN** `python -m webcompy generate` is executed
- **THEN** `asyncio.run(generate_static_site(...))` SHALL be called
- **AND** all route HTML SHALL be generated correctly

### Requirement: app.run() shall schedule the async render

In the browser (PyScript) environment, `app.run()` SHALL schedule the async render via `resolve_async(ctx._root._render())`. This SHALL NOT block the event loop. The loading indicator removal and profile recording SHALL happen within the async render pipeline.

#### Scenario: Running an app in the browser
- **WHEN** `app.run()` is called in a PyScript environment
- **THEN** `resolve_async(ctx._root._render())` SHALL be called
- **AND** the application SHALL render and mount into the DOM correctly

#### Scenario: Calling run() in a non-browser environment
- **WHEN** `app.run()` is called in a non-PyScript environment
- **THEN** a `WebComPyException` SHALL be raised (unchanged behavior)

### Requirement: Dynamic element refresh shall be async with a sync signal wrapper in _render() only

`RepeatElement._refresh()`, `SwitchElement._refresh()`, and `MarkdownForElement._refresh()` SHALL be `async def` methods.

Signal callback registration SHALL use a sync wrapper method (`_refresh_sync`) ONLY when registered from `_render()`. When registered from `_on_set_parent()` (which runs during element construction, before `_render()`), the raw async `_refresh` SHALL be used instead. This is because:

- `_render()` registers the callback in an async context (`async def _render()`), so the callback registration is intentional and the sync wrapper keeps DOM updates synchronous wherever blocking is possible.
- `_on_set_parent()` runs during component construction (synchronous context). Using the sync wrapper (`_refresh_sync`) with `loop.run_until_complete()` in PyScript interferes with the synchronous signal propagation context — specifically, it can prevent dependent synchronous callbacks (e.g., `Computed` → text element `_update_text`) from executing before the signal setter returns.

The fire-and-forget path for `_on_set_parent()` is safe because:
1. Signal propagation is synchronous: `producer_notify_consumers()` iterates consumers in insertion order
2. Synchronous callbacks (e.g., `Computed` re-evaluation → `_update_text`) complete before async callbacks are dispatched
3. The `_refresh` async callback is dispatched via `_resolve_async_callback()` → under `IS_EMSCRIPTEN` (browser PyScript and server-side Emscripten/Pyodide), `aio_run()`; on CPython server/test, `nest_asyncio2` + `run_until_complete()`

The sync wrapper SHALL delegate to the shared `_run_refresh_sync(refresh, *args)` helper in `webcompy/elements/types/_dynamic.py` (see the `elements` spec). `_run_refresh_sync` SHALL dispatch the refresh as follows:

- **No running event loop** (all environments): `asyncio.run(refresh(*args))`
- **Running event loop on Emscripten/Pyodide (`IS_EMSCRIPTEN` is `True`)**: the refresh coroutine SHALL be scheduled on the event loop via `aio_run`, wrapped in a safe coroutine that logs refresh exceptions with a formatted traceback (via `_log_error`). `_run_refresh_sync` SHALL NOT call `loop.run_until_complete` here — Pyodide's webloop raises `RuntimeError: Cannot stack switch` from synchronous entrypoints regardless of whether `pyscript` is present, so blocking would abort or partially execute the refresh
- **Running event loop on CPython (`IS_EMSCRIPTEN` is `False`)**: `nest_asyncio2.apply(loop)` SHALL be applied conditionally (once per loop), then `loop.run_until_complete(refresh(*args))`

In Pyodide/Emscripten runtimes (`IS_EMSCRIPTEN` is `True`), `nest_asyncio2` SHALL NOT be imported or applied. In CPython (server/test), `nest_asyncio2.apply()` SHALL be used conditionally to allow nested `run_until_complete()` calls.

`RepeatElement._render()` and `SwitchElement._render()` SHALL continue to call `await self._refresh()` for the initial render path (where the caller is already in an async context).

#### Scenario: RepeatElement refresh triggered by signal update
- **WHEN** a `ReactiveList` value changes and `RepeatElement._refresh()` is triggered via the sync wrapper (`_refresh_sync`)
- **THEN** `_dispatch()` SHALL detect `_is_async = False` (because the wrapper is a sync method) and call it directly
- **AND** `_refresh_sync` SHALL delegate to `_run_refresh_sync(self._refresh, *args)`
- **AND** when `IS_EMSCRIPTEN` is `False` (CPython), `_run_refresh_sync` SHALL execute `self._refresh()` to completion via `loop.run_until_complete()` before returning
- **AND** when `IS_EMSCRIPTEN` is `True` (Pyodide/Emscripten browser or server), `_run_refresh_sync` SHALL schedule the refresh on the event loop via `aio_run` (drained by the active `AsyncSchedulerPort` during server SSR) instead of blocking, so the refresh completes fully without raising "Cannot stack switch"
- **AND** in non-Emscripten environments, child rendering and DOM updates SHALL complete before the signal setter returns

#### Scenario: SwitchElement refresh triggered by signal update (via `_on_set_parent`)
- **WHEN** a `Signal` value changes and `SwitchElement._refresh()` is registered via `_refresh` (async) in `_on_set_parent()`
- **THEN** `_dispatch()` SHALL detect `_is_async = True` and delegate to `_resolve_async_callback()`
- **AND** when `IS_EMSCRIPTEN` is `True`, `_resolve_async_callback` SHALL dispatch `_refresh` via `aio_run()`
- **AND** when `IS_EMSCRIPTEN` is `False` (CPython server/test), `_resolve_async_callback` SHALL execute `_refresh` synchronously via `nest_asyncio2` + `run_until_complete()`
- **AND** deferred `on_after_rendering` callbacks SHALL be scheduled correctly regardless of environment
- **AND** synchronous dependent callbacks (e.g., `Computed` re-evaluation, text element updates) SHALL complete before the async refresh is dispatched, ensuring DOM consistency

#### Scenario: Dynamic element callback registration differs by code path
- **WHEN** `SwitchElement._on_set_parent()` registers a signal callback
- **THEN** it SHALL register `self._refresh` (async), not `_refresh_sync`, because `_on_set_parent()` runs synchronously during construction and using `_refresh_sync` would cause `loop.run_until_complete()` to interfere with Pyodide's synchronous signal propagation context
- **AND** this SHALL hold for both `isinstance(self._cases, SignalBase)` and the per-condition registration paths
- **WHEN** `SwitchElement._render()` registers a signal callback
- **THEN** it SHALL register `self._refresh_sync` (sync wrapper), because `_render()` is itself async and the sync wrapper keeps DOM updates synchronous wherever blocking is possible (CPython environments)
- **AND** both paths SHALL set `_signal_activated = True` before registering, preventing double registration regardless of which path executes first
- **AND** since `_on_set_parent()` runs during element construction (before `_render()`), `_render()` normally finds `_signal_activated` already True and skips registration — the `_render()` registration path exists mainly for dynamic elements where `_on_set_parent()` may not have run

### Requirement: `_dispatch()` shall execute callbacks inline with an async flag

`CallbackConsumerNode._dispatch()` (renamed from `_on_marked_dirty`) SHALL use a `_is_async: bool` flag set in `__init__` via `iscoroutinefunction(self._callback)` to determine execution mode:

- **`_is_async = False`** (sync callbacks e.g. `_update_text`, attribute updaters): SHALL call `self._callback(self._producer._value)` directly and synchronously
- **`_is_async = True`** (async callbacks e.g. `_refresh`, `_reconcile_children`): SHALL delegate to `_resolve_async_callback()` from `webcompy.aio._aio`

The signal layer (`packages/webcompy/src/webcompy/signal/_base.py`) SHALL NOT import `ENVIRONMENT`. All environment-specific behavior SHALL be encapsulated in `_resolve_async_callback()` within `packages/webcompy/src/webcompy/aio/_aio.py`.

The `_make_signal_callback()` wrapper SHALL be removed. Callback registration SHALL use `signal.on_after_updating(callback)` directly without wrapping.

#### Scenario: Sync callback executes inline during signal propagation
- **WHEN** a signal changes and a sync callback (e.g., `_update_text`) is registered via `on_after_updating`
- **THEN** `_dispatch()` SHALL detect `_is_async = False` and call `self._callback(self._producer._value)` directly
- **AND** the DOM SHALL be updated before the signal setter returns

#### Scenario: Async callback delegated to `_resolve_async_callback`
- **WHEN** a signal changes and an async callback (e.g., a user-defined async hook) is registered
- **THEN** `_dispatch()` SHALL detect `_is_async = True` and call `_resolve_async_callback(self._callback, self._producer._value)`
- **AND** in browser, `_resolve_async_callback` SHALL dispatch via `aio_run()` (fire-and-forget, intended for user-level async callbacks that do not need synchronous DOM updates)
- **AND** in server/test, `_resolve_async_callback` SHALL execute the coroutine to completion synchronously via `nest-asyncio2`
- **AND** for dynamic element refresh (`RepeatElement`, `SwitchElement`), the signal callback SHALL be the sync wrapper (`_refresh_sync`) when registered from `_render()`, or the async `_refresh` when registered from `_on_set_parent()`. The `_render()` path uses the sync wrapper for sync DOM updates; the `_on_set_parent()` path uses the async callback because: (a) it runs during synchronous construction, and (b) synchronous dependent callbacks (computed → text element) complete before the async callback is dispatched.

#### Scenario: Cascading signal changes during callback execution
- **WHEN** a callback modifies a signal value during its execution (cascading change)
- **THEN** `producer_notify_consumers()` SHALL propagate normally through the signal graph
- **AND** new `_dispatch()` invocations SHALL execute inline during the same signal propagation wave
- **AND** this SHALL work correctly for both sync and async callbacks

### Requirement: AppDocumentRoot._render() shall guard hydration behind the _hydrate flag

`AppDocumentRoot._render()` SHALL call `child._hydrate_node()` ONLY when the app is in hydration mode (`self._app._hydrate` is `True`) and has not yet hydrated (`not self.__hydrated`). The `_hydrate_node()` calls SHALL remain inside the `if self._app and self._app._hydrate and not self.__hydrated:` guard block.

Calling `_hydrate_node()` unconditionally (outside the guard) causes duplicate DOM nodes in non-hydrate (production) mode because `_hydrate_node()` creates `_node_cache` entries that register signal callbacks but are never attached to the DOM.

#### Scenario: Production mode rendering (non-hydrate)
- **WHEN** `AppDocumentRoot._render()` runs in production mode (`self._app._hydrate` is `False`)
- **THEN** `_hydrate_node()` SHALL NOT be called on any child
- **AND** children SHALL render via `child._render()` only

#### Scenario: Hydration mode rendering
- **WHEN** `AppDocumentRoot._render()` runs in hydration mode (`self._app._hydrate` is `True`) and has not hydrated yet
- **THEN** `child._hydrate_node()` SHALL be called for each child before `child._render()`
- **AND** `self.__hydrated` SHALL be set to `True`

### Requirement: Non-pyscript rendering uses the await chain only
In non-pyscript environments, the entire server-side rendering SHALL proceed through the `await` chain. Fire-and-forget `asyncio.ensure_future()` calls SHALL NOT be used for the initial render because the event loop is single-shot and exits as soon as `await generate_html(...)` returns. Any child whose render is scheduled as a fire-and-forget task SHALL NOT complete before `RenderContext.dispose()` runs in non-pyscript environments.

The single render path in non-pyscript environments SHALL be the synchronous `for child in self._children: await child._render()` chain in `AppDocumentRoot._render()`. This is achieved by `WebComPyApp.__init__` forcing `self._hydrate = False` in non-pyscript environments, which makes the existing `if self._app and self._app._hydrate and not self.__hydrated:` guard evaluate `False` and skip the `_hydrate_node()` recursion (whose `asyncio.ensure_future(child._render())` calls would otherwise leak past `ctx.dispose()`).

#### Scenario: No fire-and-forget render in SSR/SSG
- **WHEN** the framework runs in a non-`pyscript` environment and `AppDocumentRoot._render()` executes
- **THEN** `asyncio.ensure_future(child._render())` SHALL NOT be called for any child
- **AND** the await chain SHALL complete all child renders before returning

### Requirement: _get_node() shall use strict is-None check for node cache

`ElementAbstract._get_node()` SHALL use `if self._node_cache is None:` (strict identity check) rather than `if not self._node_cache:` (truthiness check) to determine whether to initialize a new DOM node. This prevents stale PyScript PyProxy objects (which may evaluate as falsy even when alive) from triggering unnecessary `_init_node()` calls that create detached ghost DOM elements.

When a stale proxy triggers `_init_node()`, a new DOM element is created but never attached to the parent. The original element remains in the DOM without a Python reference, making it impossible to remove via `_remove_element()`.

#### Scenario: PyScript proxy returns falsy for a valid DOM element
- **WHEN** `_get_node()` is called and `_node_cache` is a PyProxy wrapping a valid DOM element that evaluates as falsy in a boolean context
- **THEN** `if self._node_cache is None:` SHALL be False (the proxy is not None)
- **AND** the cached node SHALL be returned without calling `_init_node()`
- **AND** the DOM element SHALL NOT be replaced with a detached ghost element

### Requirement: _reposition_node() shall use is-None guards for node cache and parent

`_reposition_node()` SHALL guard its node-cache access with a strict is-None check (`if node is None: return`) before reading `node.parentNode`, and SHALL guard the resolved parent with `if parent is None or not parent:` (strict is-None check followed by truthiness) before re-inserting the node. This mirrors the `_get_node()` strict is-None contract: stale PyScript PyProxy objects can evaluate as falsy even when wrapping valid DOM nodes, so a bare truthiness check on the parent would skip a necessary re-insertion.

#### Scenario: PyProxy parent evaluates falsy

- **WHEN** `_reposition_node()` resolves a parent PyProxy that wraps a valid DOM node but evaluates as falsy in a boolean context
- **THEN** the strict is-None guard SHALL accept the parent and SHALL insert the node at the target index

### Requirement: Reconcile shall remove replaced children's DOM nodes when removal fails

`RepeatElement._reconcile_children()` SHALL, before calling `_remove_element()` on a removed key's child, collect the DOM nodes owned by that child (recursively via each element's `_node_cache`), and after `_remove_element()` returns SHALL remove any of those nodes that remain attached to the DOM (`parentNode` is not `null`). This provides a fallback when `_remove_element()` fails to remove a DOM node (e.g., due to a stale `_node_cache` proxy) while guaranteeing that following siblings of the container are never touched, since only nodes owned by removed children are removed.

#### Scenario: Orphaned LI remains after reconcile
- **WHEN** `_reconcile_children()` removes a key but `_remove_element()` fails to remove the corresponding `<li>` from the parent `<ul>`
- **THEN** the ownership-based fallback SHALL remove the orphaned `<li>` from the `<ul>`
- **AND** the DOM SHALL match the expected state after reconcile completes
- **AND** following siblings of the container SHALL remain in place

`_HtmlElement.render_html()` SHALL be an `async def` method that awaits `self._render()`. This propagates the async pipeline to the SSG layer.

#### Scenario: Generating HTML for SSG
- **WHEN** `_HtmlElement.render_html()` is called during `generate_html()`
- **THEN** `await self._render()` SHALL be called
- **AND** the rendered HTML string SHALL be returned

### Requirement: Tests shall use pytest-asyncio for async test execution

The WebComPy test suite SHALL use `pytest-asyncio` for testing async rendering methods. Test functions that invoke async code SHALL be declared as `async def` and use `await` instead of `asyncio.run()`. All `async def` test functions SHALL be marked with an explicit `@pytest.mark.asyncio` decorator. `asyncio_mode` SHALL NOT be set in `pyproject.toml` (defaults to strict mode, requiring explicit markers).

Test utility functions (e.g., `TestRenderer.render()`, `render_app_html_sync()`) that provide a synchronous interface for test code SHALL use a `run_sync()` helper instead of `asyncio.run()`. The `run_sync()` helper SHALL detect whether it is already inside a running event loop and, if so, use `asyncio.get_event_loop().run_until_complete()` or an equivalent mechanism instead of `asyncio.run()`.

#### Scenario: Testing an element's _render() method
- **WHEN** a test calls `await element._render()` inside an `async def` test function
- **THEN** `pytest-asyncio` SHALL execute the coroutine correctly
- **AND** the test SHALL not raise `RuntimeError: asyncio.run() cannot be called from a running event loop`

#### Scenario: Using TestRenderer in async tests
- **WHEN** a test calls `TestRenderer.render(component)` inside an `async def` test function
- **THEN** the test utility SHALL transparently execute the component's async `_render()`
- **AND** the test SHALL receive a `TestRendererResult` synchronously
- **AND** the utility SHALL work correctly regardless of whether pytest-asyncio's event loop is active

#### Scenario: Running the full test suite
- **WHEN** `uv run python -m pytest tests/` is executed
- **THEN** all unit tests SHALL pass without `asyncio.run()` related errors
- **AND** the test execution time SHALL not increase significantly compared to the sync pipeline

### Requirement: Async signal callbacks shall execute with environment-dependent semantics

When a signal update triggers a callback registered via `on_after_updating` whose callable is an `async def` (i.e. `CallbackConsumerNode._is_async` is `True`), `_dispatch()` SHALL delegate execution to `_resolve_async_callback()` in `packages/webcompy/src/webcompy/aio/_aio.py`. The execution semantics of `_resolve_async_callback()` SHALL branch on `IS_EMSCRIPTEN`:

- **Browser or Emscripten/Pyodide (`IS_EMSCRIPTEN` is `True`)**: async callbacks SHALL be scheduled via `aio_run()`. In the browser (`ENVIRONMENT == "pyscript"`), they run via `asyncio.ensure_future()` prioritizing UI responsiveness without blocking the signal setter. During server-side Emscripten SSR (`ENVIRONMENT == "other"` inside a `ServerRenderContext`), `aio_run()` routes through `ServerAsyncSchedulerPort.schedule()`, and the SSR pipeline awaits `scheduler.await_pending()` before `collect_transfer_data(root)` and HTML serialization so all scheduled updates still complete before the response is finalized.
- **CPython Server / test (`IS_EMSCRIPTEN` is `False`)**: async callbacks SHALL be executed to completion synchronously via `nest_asyncio2` + `loop.run_until_complete()` before the signal setter returns so SSG/SSR and tests remain deterministic without awaiting.

This divergence is a deliberate design decision, not a bug. Dependent changes (e.g. SSG/SSR via `feat-ssg-via-ssr`, data transfer via `feat-hydration-data-transfer`, `Suspense` via `feat-suspense-component`) SHALL rely on this written contract rather than an emergent behavior.

`_refresh_sync` (the sync wrapper used by `RepeatElement` / `SwitchElement` when registered from `_render()`) is NOT an async callback from `_dispatch()`'s viewpoint — `iscoroutinefunction(_refresh_sync)` is `False`, so `_dispatch()` calls it directly and synchronously regardless of environment. The environment-dependent path above applies only to genuinely async callbacks (user-defined async hooks, and the raw `async _refresh` registered from `_on_set_parent()`). The completion semantics of `_refresh_sync` itself SHALL follow `_run_refresh_sync` (see the `elements` spec): synchronous completion when `IS_EMSCRIPTEN` is `False`, event-loop scheduling via `aio_run` when `IS_EMSCRIPTEN` is `True`.

#### Scenario: Async user hook triggered by a signal in the browser
- **WHEN** a developer registers `@on_after_updating async def hook(v): ...` on a signal, and the signal's value changes in the browser
- **THEN** `_dispatch()` SHALL detect `_is_async = True` and call `_resolve_async_callback(self._callback, self._producer._value)`
- **AND** the browser SHALL dispatch the hook fire-and-forget via `aio_run()` → `asyncio.ensure_future()`
- **AND** the hook MAY complete after the signal setter has returned
- **AND** synchronous dependent callbacks (e.g. `Computed` re-evaluation → `_update_text`) SHALL still complete before the signal setter returns (because sync callbacks execute first during `producer_notify_consumers`)

#### Scenario: Async user hook triggered by a signal during SSG
- **WHEN** the same hook is triggered during `generate_html()` / `generate_static_site()` on CPython (`IS_EMSCRIPTEN == False`)
- **THEN** the server SHALL execute the hook to completion synchronously via `nest_asyncio2` + `loop.run_until_complete()`
- **AND** the hook SHALL complete before the signal setter returns
- **AND** the resulting HTML SHALL reflect any DOM mutations the hook performed, deterministically

#### Scenario: Async callback or dynamic refresh during server-side Emscripten SSR drains via scheduler
- **WHEN** a signal update triggers `_resolve_async_callback` or `_run_refresh_sync` during SSR on a server-side Emscripten/Pyodide runtime (`IS_EMSCRIPTEN == True` and `ENVIRONMENT == "other"`)
- **THEN** `_resolve_async_callback` and `_run_refresh_sync` SHALL schedule the coroutine via `aio_run()` onto `ServerAsyncSchedulerPort` without calling `nest_asyncio2` or `loop.run_until_complete()`
- **AND** `await scheduler.await_pending()` SHALL drain those scheduled tasks before `collect_transfer_data(root)` and HTML serialization complete

#### Scenario: `_refresh_sync` is treated as a sync callback regardless of environment
- **WHEN** a signal updates and the registered callback is `_refresh_sync` (a sync `def`)
- **THEN** `_dispatch()` SHALL detect `_is_async = False` and call `_refresh_sync(...)` directly
- **AND** `_refresh_sync` SHALL delegate to `_run_refresh_sync`, which SHALL run `self._refresh(...)` to completion via `loop.run_until_complete()` when `IS_EMSCRIPTEN` is `False`
- **AND** when `IS_EMSCRIPTEN` is `True`, `_run_refresh_sync` SHALL schedule `self._refresh(...)` on the event loop via `aio_run` instead of blocking, avoiding "Cannot stack switch" errors
- **AND** the DOM update SHALL complete before the signal setter returns when `IS_EMSCRIPTEN` is `False`

#### Scenario: Event loop shuts down cleanly on Python 3.14+ after nested async callback execution
- **WHEN** `asyncio.run(...)` executes server rendering or signal updates that invoke `_resolve_async_callback` or `_run_refresh_sync` inside the active loop on CPython 3.14+
- **THEN** `asyncio.run()` SHALL complete `loop.shutdown_default_executor()` cleanly without raising `RuntimeError: Timeout should be used inside a task`

### Requirement: Signal value collection shall occur after await_pending completes

During SSR/SSG, `collect_transfer_data(root)` SHALL be called after `await scheduler.await_pending()` completes and before `ctx.dispose()`. This ensures that any Signal values modified by async-resolved tasks (e.g., `AsyncResult` callbacks that set Signal values) are captured in their final state.

#### Scenario: Collection timing relative to scheduler drain
- **WHEN** the SSR pipeline runs `generate_html()` or the ASGI handler processes a request
- **THEN** the call order SHALL be: `await ctx._root._render()` → `await scheduler.await_pending()` → `collect_transfer_data(root)` → `ctx.dispose()`
- **AND** Signal values modified during `await_pending()` SHALL be reflected in the collected payload


### Requirement: The browser async scheduler shall drain scheduled render tasks on await_pending

`BrowserAsyncSchedulerPort.await_pending(only_render=True)` SHALL await completion of the render tasks scheduled through the scheduler that have not yet completed, before returning. Render tasks SHALL be marked at scheduling time via `schedule(coro, render=True)`; the framework's hydration/render call sites (`DynamicElement._hydrate_node` child renders, Teleport's post-hydration render, ErrorBoundary `_do_reset`) SHALL mark their tasks. Tasks scheduled without the flag (generic `aio_run` work such as user fetches) SHALL NOT block the call. Completed tasks SHALL NOT be awaited again (the call SHALL be idempotent with respect to already-finished tasks). Exceptions raised by scheduled tasks SHALL NOT propagate through `await_pending()` (they surface via the scheduler's done-callback logging path as before). This mirrors the server scheduler's drain guarantee and gives the browser hydration pipeline a completion point.

#### Scenario: Scheduled hydration renders complete before the drain returns
- **WHEN** browser hydration schedules route-component render tasks with `render=True`
- **AND** `AppDocumentRoot._render()` awaits `await_pending(only_render=True)`
- **THEN** `await_pending()` SHALL NOT return until the scheduled render tasks have finished (or failed with logged errors)
- **AND** the routed content SHALL be present in the DOM afterwards

#### Scenario: Non-render tasks do not block the drain
- **WHEN** a long-running non-render task (e.g., a user fetch scheduled via `aio_run`) is pending
- **AND** `await_pending(only_render=True)` is called
- **THEN** the call SHALL return once the render-marked tasks complete, regardless of the non-render task's state

#### Scenario: await_pending with no pending tasks returns immediately
- **WHEN** `await_pending()` is called and no tasks are pending
- **THEN** the call SHALL return without error

### Requirement: AppDocumentRoot shall drain hydration tasks before removing the loading indicator

In browser hydration mode, `AppDocumentRoot._render()` SHALL await the scheduler drain (`inject(ASYNC_SCHEDULER_PORT_KEY).await_pending(only_render=True)`) before removing the `#webcompy-loading` element. When the loading indicator is removed, the routed page content SHALL already be present in the DOM (adopted prerendered nodes included), so the reveal never shows a page with missing route content. The drain SHALL NOT wait for non-render tasks, so unrelated slow user work does not delay the reveal.

#### Scenario: Loading indicator removal happens after route content is present
- **WHEN** `app.run()` hydrates an SSR page whose route content is rendered by scheduled tasks
- **THEN** the `#webcompy-loading` element SHALL be removed only after the scheduled renders complete
- **AND** querying the routed content (e.g., the page component's root node) SHALL succeed at the moment of removal

#### Scenario: Non-hydration render path is unaffected
- **WHEN** the framework runs in a non-`pyscript` environment
- **THEN** the server-side render contract SHALL remain unchanged (the await chain completes before `generate_html` returns)

### Requirement: Hydration mismatch records shall be aggregated and exposed

After the hydration pass and the drain complete, the app SHALL aggregate the mismatch records collected at the element level (see the elements capability). The hydration window SHALL be closed before the aggregated warning is emitted, so records and summary can never diverge: records produced by signal-triggered renders after the drain (e.g. during the loading fade, while the page is already interactive) SHALL NOT be appended after the summary was taken. If records exist, exactly ONE console warning SHALL be emitted through `webcompy.logging.warn` (which logs to `window.console.warn` rather than stdlib `logging`/stderr so PyScript does not render a `.py-error` DOM banner), summarizing the mismatch count by class (text, attribute, tag, node-count) and by owning component ID. If no records exist, no hydration-mismatch message SHALL be logged. `RenderContext` SHALL expose a `hydration_report` attribute containing the full records (class, expected value, actual value, owning component ID each) for tests and tooling; it SHALL be an empty collection when hydration produced no mismatches, and SHALL be unavailable/empty before hydration runs.

#### Scenario: Matching hydration produces no warning
- **WHEN** browser hydration of an SSR page completes without mismatches
- **THEN** no hydration-mismatch warning SHALL be logged
- **AND** `RenderContext.hydration_report` SHALL be empty

#### Scenario: Mismatching hydration produces a single aggregated warning
- **WHEN** browser hydration produces mismatches in several elements of one or more components
- **THEN** a single console warning SHALL summarize the mismatch counts by class and component via browser `console.warn`
- **AND** no `<div class="py-error">` stderr banner SHALL be injected into the visible DOM
- **AND** `RenderContext.hydration_report` SHALL contain one record per mismatch with class, expected, actual, and component ID

#### Scenario: The summary is emitted only after the hydration window closes
- **WHEN** the hydration drain has completed and the loading fade begins
- **THEN** the aggregated warning SHALL be emitted only after the hydration window is closed
- **AND** any `record_mismatch` call made after the window closes (e.g. by a signal-triggered render during the fade) SHALL be a no-op, so the reported records and the single warning can never diverge

#### Scenario: Report available before hydration is empty
- **WHEN** `RenderContext.hydration_report` is read before the hydration pass has run (or on the server)
- **THEN** it SHALL be an empty collection

## Future Work

### SUSPENSE_RESOLVING_KEY Contract

`SUSPENSE_RESOLVING_KEY: InjectKey[bool]` is provided with value `True` by `SuspenseElement._render()` (scoped to the Suspense subtree) and absent or `False` in all other contexts. When `SUSPENSE_RESOLVING_KEY` is `True`, `Component._render()` skips the `_pending_async_template` resolution block — Suspense is responsible for resolving it. When the key is absent, `Component._render()` awaits `_pending_async_template` directly (the normal case for components not wrapped in a Suspense boundary). Sibling `Suspense` elements render sequentially per the existing sibling-rendering rule.

### Parallel Sibling Rendering

### Parallel Sibling Rendering

Sequential rendering of sibling children is correct and safe but does not exploit the async pipeline's potential for I/O-bound parallelism. A future enhancement may introduce `asyncio.gather()` for sibling rendering with the following prerequisites:

1. **DOM ordering guarantees**: Even with concurrent execution, DOM node indices must be pre-assigned (`_node_idx`) and `insertBefore` calls must use deterministic positions.
2. **Atomic cleanup**: When one sibling raises, all successfully rendered siblings must be atomically removed via `_remove_element()` before the exception propagates. Cleanup errors must be logged and not block continued cleanup.
3. **ContextVar isolation**: In PyScript, `_active_consumer` and `_active_di_scope` must be manually snapshotted and restored per task because PyScript's ContextVar fallback uses shared module-level globals. CPython handles ContextVar isolation natively.
4. **Behavioral compatibility**: The change from sequential short-circuit to all-siblings-execute semantics is a behavioral difference that must be documented. Developers relying on sequential side-effect ordering may need updates.
5. **Testing**: Dedicated tests for parallel rendering scenarios (concurrent siblings, error cleanup, ContextVar isolation) must be added before enabling.

This enhancement is deferred until the above concerns are fully addressed and tested.

