# Spec Delta

## MODIFIED Requirements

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
