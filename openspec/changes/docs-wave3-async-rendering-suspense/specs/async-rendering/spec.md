# Spec Delta

## ADDED Requirements

### Requirement: The rendering pipeline shall support async render methods [REQ-ASYNCR-001]

- **Boundary**: `contract`

All element render entry points SHALL be awaitable coroutines, and mount operations SHALL remain synchronous. Hydration adoption SHALL complete synchronously, and each adopted child needing a render SHALL be scheduled exactly once through the async scheduler with render marking; scheduled failures SHALL be logged without an un-awaited coroutine warning.

#### Scenario: [Contract] Rendering a component in browser-main

- **WHEN** `app.run()` starts the app in a Direct Pyodide browser-main environment
- **THEN** the root async render SHALL be scheduled on the event loop without blocking startup
- **AND** the component tree SHALL render with the same DOM result as the synchronous pipeline

#### Scenario: [Contract] Rendering a component during SSG

- **WHEN** HTML generation runs during static site generation
- **THEN** the render pipeline SHALL be awaited to completion
- **AND** the HTML output SHALL match the output for the same tree through the synchronous pipeline

#### Scenario: [Contract] Backward compatibility of sync-only callers

- **WHEN** existing code awaits the render of an element that performs no async operations
- **THEN** the DOM result SHALL equal the previous synchronous render result node for node

#### Scenario: [Contract] Adopted child of a hydrated dynamic container is rendered exactly once

- **WHEN** hydration adopts a child of a dynamic container that needs a render
- **THEN** exactly one hydration render SHALL be scheduled for that child through the async scheduler
- **AND** the inline render chain SHALL NOT render the same child during the initial hydration pass
- **AND** a scheduled render failure SHALL be logged as an error and SHALL NOT surface as an un-awaited coroutine warning

### Requirement: Sync-only leaf elements shall inherit a default no-op async render method [REQ-ASYNCR-002]

- **Boundary**: `end-user`

Leaf elements without async work SHALL inherit a default render operation that mounts synchronously with no await points and no async I/O. A custom element overriding render as `async def` with no await points SHALL work with no migration step.

#### Scenario: [EndUser] Text leaf renders with no await points

- **WHEN** a text element renders through the awaited pipeline
- **THEN** the render SHALL complete with zero await points
- **AND** the text node SHALL be mounted identically to the pre-async behavior

#### Scenario: [EndUser] Void element renders with no async I/O

- **WHEN** a void element such as `br` or `img` renders
- **THEN** the render SHALL complete without any async I/O
- **AND** the element SHALL be mounted at its assigned position

#### Scenario: [EndUser] User-defined sync element overrides render

- **WHEN** a developer subclasses a container element and overrides render as `async def` with no await points
- **THEN** the awaited render SHALL work identically to a synchronous override
- **AND** no special migration steps SHALL be required

### Requirement: Sibling children shall render sequentially [REQ-ASYNCR-003]

- **Boundary**: `end-user`

Sibling children SHALL render in list order, each awaited to completion before the next begins, preserving DOM order and preventing reactive or DI context from leaking between siblings. A child exception SHALL abort the sequence at once; later siblings SHALL NOT render and earlier siblings SHALL remain mounted.

#### Scenario: [EndUser] Rendering multiple sibling children

- **WHEN** a container with 3 children renders
- **THEN** child 1 SHALL complete rendering before child 2 begins
- **AND** child 2 SHALL complete rendering before child 3 begins
- **AND** the parent SHALL continue only after all 3 children complete

#### Scenario: [EndUser] Sibling rendering preserves DOM order

- **WHEN** children are rendered sequentially
- **THEN** DOM node positions SHALL be assigned before each child renders
- **AND** the final DOM order SHALL match the children list order exactly

#### Scenario: [EndUser] One child raises during sibling rendering

- **WHEN** one child's render raises an unexpected exception during sequential rendering
- **THEN** the exception SHALL propagate to the caller immediately
- **AND** subsequent children SHALL NOT be rendered
- **AND** any previously rendered siblings SHALL remain in the DOM

#### Scenario: [EndUser] Reactive and DI context preserved during sequential rendering

- **WHEN** children are rendered sequentially
- **THEN** each child SHALL observe the parent's active reactive consumer and DI scope state
- **AND** no manual context snapshot or restore SHALL be needed
- **AND** context state SHALL NOT leak between siblings because siblings execute one at a time

### Requirement: Lifecycle hooks shall support async callables [REQ-ASYNCR-004]

- **Boundary**: `contract`

Component before-rendering and after-rendering hooks SHALL accept both synchronous and asynchronous callables. Async hooks SHALL be awaited at the same points sync hooks run; sync hooks SHALL run inline with no scheduling. Deferred async after-rendering hooks SHALL be scheduled to run after the current execution without blocking the caller.

#### Scenario: [Contract] Using a sync on_before_rendering hook

- **WHEN** a component defines a synchronous `on_before_rendering` hook
- **THEN** the hook SHALL run directly during render without awaiting
- **AND** the behavior SHALL be identical to the pre-async pipeline

#### Scenario: [Contract] Using an async on_before_rendering hook

- **WHEN** a component defines an `async def` `on_before_rendering` hook
- **THEN** the hook SHALL be awaited during render
- **AND** the hook SHALL complete before rendering proceeds

#### Scenario: [Contract] Using an async on_after_rendering hook

- **WHEN** a component defines an `async def` `on_after_rendering` hook
- **THEN** the hook SHALL be awaited after rendering completes
- **AND** the DOM result SHALL be identical to a synchronous hook

#### Scenario: [Contract] Async on_after_rendering during route navigation

- **WHEN** an async `on_after_rendering` hook is deferred during route navigation rendering
- **THEN** the hook SHALL be scheduled as a macro task that runs its coroutine on the event loop
- **AND** the hook SHALL run after the current synchronous execution finishes

### Requirement: Context shall accept async lifecycle hooks [REQ-ASYNCR-005]

- **Boundary**: `contract`

The context registration methods and standalone decorators for `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` SHALL accept both sync and async callables. An async callable SHALL be stored as the hook so the render pipeline detects it and awaits it at the hook point.

#### Scenario: [Contract] Registering an async on_before_rendering hook via context method

- **WHEN** a developer registers an async hook through the context `on_before_rendering` method inside a component setup
- **THEN** the async callable SHALL be stored as the hook
- **AND** the render pipeline SHALL detect it as async and await it during rendering

#### Scenario: [Contract] Registering an async on_after_rendering hook via decorator

- **WHEN** a developer decorates an `async def` function with `on_after_rendering` inside a function-style component
- **THEN** the async callable SHALL be registered as the hook
- **AND** the render pipeline SHALL await it during rendering

### Requirement: ComponentProperty shall accept async lifecycle hooks in its type definition [REQ-ASYNCR-006]

- **Boundary**: `contract`

`ComponentProperty` SHALL type `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` as `Callable[[], Any] | Callable[[], Coroutine[Any, Any, Any]]`, so async hooks are valid wherever sync hooks already type-check.

#### Scenario: [Contract] Type checking a ComponentProperty with async hooks

- **WHEN** a developer passes an async callable as `on_before_rendering` in a `ComponentProperty`
- **THEN** a type checker SHALL accept it without error

### Requirement: generate_html() shall be async [REQ-ASYNCR-007]

- **Boundary**: `contract`

`generate_html()` SHALL be an async function returning the rendered HTML string, and every caller SHALL await it in both SSG and dev-server serving. Awaiting it SHALL produce the same HTML as equivalent synchronous generation for the same tree.

#### Scenario: [Contract] Calling generate_html() during SSG

- **WHEN** SSG requests a page through the serving app
- **THEN** the HTML SHALL be generated through the awaited async pipeline
- **AND** the output SHALL match the expected page HTML for the same tree

#### Scenario: [Contract] Calling generate_html() in the dev server

- **WHEN** the dev server ASGI handler serves a page
- **THEN** the handler SHALL await HTML generation
- **AND** the response returned to the client SHALL contain the generated HTML

### Requirement: generate_static_site() shall be async [REQ-ASYNCR-008]

- **Boundary**: `contract`

`generate_static_site()` SHALL be an async function. The CLI entry point SHALL drive it through `asyncio.run()`, and every internal page request SHALL be awaited so all route HTML completes before the command returns.

#### Scenario: [Contract] Running SSG from CLI

- **WHEN** `python -m webcompy generate` is executed
- **THEN** the CLI SHALL run async static generation through `asyncio.run()`
- **AND** all route HTML files SHALL be generated before the command exits

### Requirement: app.run() shall schedule the async render [REQ-ASYNCR-009]

- **Boundary**: `end-user`

In a Direct Pyodide browser-main environment, `app.run()` SHALL schedule the root async render on the event loop without blocking startup; loading-indicator removal and phase recording SHALL occur inside that pipeline. Outside browser-main it SHALL raise `WebComPyException`.

#### Scenario: [EndUser] Running an app in browser-main

- **WHEN** `app.run()` is called in a Direct Pyodide browser-main environment
- **THEN** the root async render SHALL be scheduled without blocking the event loop
- **AND** the application SHALL render and mount into the DOM

#### Scenario: [EndUser] Calling run() outside browser-main

- **WHEN** `app.run()` is called outside a browser-main environment
- **THEN** a `WebComPyException` SHALL be raised

### Requirement: Dynamic element refresh shall be async with a synchronous signal wrapper on the initial render path [REQ-ASYNCR-010]

- **Boundary**: `contract`

Dynamic refresh SHALL be an async coroutine awaited on initial render. Construction registration SHALL use the async refresh; render registration SHALL use a sync wrapper unless async setup is pending.

| Loop context | Completion |
| :--- | :--- |
| No running loop | Completes before the call returns |
| Running loop, CPython | Completes before the setter returns |
| Running loop, Direct Pyodide | Scheduled with logged failures; caller never blocks |

#### Scenario: [Contract] RepeatElement refresh triggered by signal update

- **WHEN** the sequence signal of a repeat element changes and its refresh is triggered through the synchronous wrapper
- **THEN** in CPython server/test the refreshed children SHALL be in the DOM before the signal setter returns
- **AND** in Direct Pyodide the refresh SHALL be scheduled on the event loop instead of blocking, with failures logged and no stack-switch error raised
- **AND** child rendering and DOM updates SHALL complete fully in both environments

#### Scenario: [Contract] SwitchElement refresh triggered by signal update via construction-time registration

- **WHEN** a branch condition signal changes and the switch refresh was registered at construction time
- **THEN** the async refresh SHALL be dispatched through the async callback path
- **AND** synchronous dependent callbacks SHALL complete before the async refresh is dispatched
- **AND** deferred `on_after_rendering` callbacks SHALL be scheduled in both environments

#### Scenario: [Contract] Dynamic element callback registration differs by code path

- **WHEN** a switch element registers its signal callback during construction
- **THEN** it SHALL register the async refresh, not the synchronous wrapper, for both whole-signal and per-condition registrations
- **AND** synchronous dependent callbacks SHALL complete before the async refresh runs
- **WHEN** the switch element registers during initial render with no async setup pending in its subtree
- **THEN** it SHALL register the synchronous wrapper
- **AND** both paths SHALL mark the element registered before subscribing, so registration never happens twice

### Requirement: Signal callback dispatch shall run sync callbacks inline and async callbacks through the async path [REQ-ASYNCR-011]

- **Boundary**: `contract`

Signal callback dispatch SHALL classify each registered callback once by whether it is a coroutine function. Sync callbacks SHALL run inline during propagation so DOM effects land before the setter returns. Async callbacks SHALL go to the environment-aware async dispatcher. Registration SHALL use the signal subscription directly.

#### Scenario: [Contract] Sync callback executes inline during signal propagation

- **WHEN** a signal changes and a sync text-update callback is registered on it
- **THEN** the callback SHALL run inline during propagation
- **AND** the DOM SHALL hold the new value before the signal setter returns

#### Scenario: [Contract] Async callback delegated to the async dispatcher

- **WHEN** a signal changes and an async user callback is registered on it
- **THEN** dispatch SHALL delegate the callback to the environment-aware async dispatcher
- **AND** in browser-main the callback MAY complete after the setter returns, while in CPython server/test it SHALL complete before the setter returns
- **AND** dynamic element refresh callbacks SHALL follow the registration paths of REQ-ASYNCR-010

#### Scenario: [Contract] Cascading signal changes during callback execution

- **WHEN** a callback modifies a signal value during its execution
- **THEN** propagation SHALL continue through the signal graph in the same wave
- **AND** each new callback dispatch SHALL execute during that wave for both sync and async callbacks

### Requirement: Document root shall guard hydration adoption behind the hydration flag [REQ-ASYNCR-012]

- **Boundary**: `contract`

The document root SHALL run hydration adoption only in hydration mode and only on its first render; outside that guard adoption SHALL NOT run. Adoption SHALL precede child rendering, and the root SHALL record itself hydrated before adopting so adoption runs exactly once.

#### Scenario: [Contract] Production mode rendering (non-hydrate)

- **WHEN** the document root renders with hydration disabled
- **THEN** no child SHALL be adopted
- **AND** children SHALL render through the render path only, with no duplicate DOM nodes created

#### Scenario: [Contract] Hydration mode rendering

- **WHEN** the document root renders in hydration mode for the first time
- **THEN** each child SHALL be adopted before the child renders
- **AND** the root SHALL be marked hydrated so later renders SHALL NOT adopt again

### Requirement: Server rendering shall use the awaited chain only [REQ-ASYNCR-013]

- **Boundary**: `contract`

On the server, the whole initial render SHALL complete through the awaited sibling chain before HTML generation returns; fire-and-forget child renders SHALL NOT be used for the initial pass. Hydration SHALL stay disabled without a live client, so no scheduled initial render outlives render-context disposal.

#### Scenario: [Contract] No fire-and-forget render in SSR/SSG

- **WHEN** server rendering runs in SSR or SSG
- **THEN** every child render SHALL complete through the awaited chain before HTML generation returns
- **AND** no initial-render task SHALL remain pending when the render context is disposed

### Requirement: Cached DOM node reuse shall test absence by identity, not truthiness [REQ-ASYNCR-014]

- **Boundary**: `contract`

Cached DOM node reuse SHALL test absence by identity: a present node SHALL be reused even when its Direct Pyodide wrapper evaluates falsy, and a new node SHALL be created only when no node is cached. Reuse SHALL NOT create a detached duplicate element.

#### Scenario: [Contract] Wrapper evaluates falsy for a valid DOM element

- **WHEN** DOM node lookup runs and the cached wrapper around a valid DOM element evaluates falsy in a boolean context
- **THEN** the lookup SHALL return the cached node without creating a new element
- **AND** the attached DOM element SHALL NOT be replaced by a detached duplicate

### Requirement: DOM node repositioning shall guard cached node by identity and require a truthy parent [REQ-ASYNCR-015]

- **Boundary**: `contract`

Node repositioning SHALL skip when the cached node is absent by identity. After the null-parent fallback, a null or falsy parent SHALL make repositioning a no-op with no error; a truthy present parent SHALL receive the node at the target index.

#### Scenario: [Contract] Falsy parent makes repositioning a no-op

- **WHEN** repositioning resolves a parent wrapper that wraps a valid DOM node but evaluates as falsy in a boolean context
- **THEN** the node SHALL NOT be moved and no error SHALL be raised

#### Scenario: [Contract] Truthy parent receives the node at the target index

- **WHEN** repositioning resolves a truthy present parent
- **THEN** the node SHALL be inserted at the target index

### Requirement: Reconcile shall remove replaced children's DOM nodes when removal fails [REQ-ASYNCR-016]

- **Boundary**: `end-user`

When list reconciliation removes a key, it SHALL remove every DOM node owned by the removed child even if primary removal left a node attached. Only nodes owned by removed children SHALL be removed; following siblings of the container SHALL NOT be touched.

#### Scenario: [EndUser] Orphaned list item remains after reconcile

- **WHEN** reconciliation removes a key but primary removal fails to remove the corresponding list item from its parent list element
- **THEN** the ownership-based fallback SHALL remove the orphaned list item
- **AND** the DOM SHALL match the expected state after reconciliation completes
- **AND** following siblings of the container SHALL remain in place

#### Scenario: [EndUser] Generating HTML for SSG

- **WHEN** the document element renders HTML during HTML generation
- **THEN** its async render SHALL be awaited
- **AND** the rendered HTML string SHALL be returned

### Requirement: Tests shall use pytest-asyncio for async test execution [REQ-ASYNCR-017]

- **Boundary**: `contract`

Async rendering tests SHALL use `pytest-asyncio` in strict mode: async tests SHALL be `async def` with explicit `pytest.mark.asyncio` markers, and `asyncio_mode` SHALL NOT be set. Synchronous test helpers SHALL drive coroutines through a running-loop-aware helper instead of calling `asyncio.run()` inside a running loop.

#### Scenario: [Contract] Testing an element's render method

- **WHEN** a test awaits an element render inside an `async def` test function
- **THEN** `pytest-asyncio` SHALL execute the coroutine
- **AND** no error about calling `asyncio.run()` from a running event loop SHALL occur

#### Scenario: [Contract] Using TestRenderer in async tests

- **WHEN** a test calls `TestRenderer.render(component)` inside an `async def` test function
- **THEN** the test utility SHALL execute the component's async render
- **AND** the test SHALL receive the render result synchronously
- **AND** the utility SHALL work whether or not the `pytest-asyncio` event loop is active

#### Scenario: [Contract] Running the full test suite

- **WHEN** `uv run python -m pytest tests/` is executed
- **THEN** all unit tests SHALL pass without `asyncio.run()` related errors

### Requirement: Async signal callbacks shall execute with environment-dependent semantics [REQ-ASYNCR-018]

- **Boundary**: `contract`

Async signal callbacks SHALL complete by environment per the table. The synchronous refresh wrapper SHALL count as a sync callback in every environment.

| Runtime | Completion |
| :--- | :--- |
| browser-main | Scheduled; MAY finish after return |
| CPython server/test | Completes before the setter returns |
| Server-side Pyodide SSR | Scheduler-drained before output |

#### Scenario: [Contract] Async user hook triggered by a signal in browser-main

- **WHEN** a developer registers an async `on_after_updating` hook on a signal and the signal changes in browser-main
- **THEN** the hook SHALL be scheduled without blocking the signal setter
- **AND** the hook MAY complete after the setter has returned
- **AND** synchronous dependent callbacks SHALL complete before the setter returns

#### Scenario: [Contract] Async user hook triggered by a signal during SSG

- **WHEN** the same hook is triggered during HTML generation on CPython
- **THEN** the hook SHALL execute to completion before the signal setter returns
- **AND** the resulting HTML SHALL reflect its DOM mutations deterministically

#### Scenario: [Contract] Async callback or dynamic refresh during server-side Pyodide SSR drains via scheduler

- **WHEN** a signal update triggers an async callback or dynamic refresh during SSR on a server-side Pyodide runtime
- **THEN** the work SHALL be scheduled through the server async scheduler without blocking a nested event loop
- **AND** the pending-task drain SHALL finish before transfer-data collection and HTML serialization complete

#### Scenario: [Contract] Synchronous refresh wrapper is treated as a sync callback

- **WHEN** a signal updates and the registered callback is the synchronous refresh wrapper
- **THEN** dispatch SHALL call the wrapper directly in every environment
- **AND** in CPython the DOM update SHALL complete before the setter returns
- **AND** in Direct Pyodide the refresh SHALL be scheduled on the event loop instead of blocking, avoiding stack-switch errors

#### Scenario: [Contract] Event loop shuts down after nested async callback execution on Python 3.14+

- **WHEN** `asyncio.run(...)` executes server rendering or signal updates that invoke nested async callbacks inside the active loop on CPython 3.14+
- **THEN** the event loop SHALL shut down without raising a runtime error about a timeout used inside a task

### Requirement: Signal value collection shall occur after the scheduler drain [REQ-ASYNCR-019]

- **Boundary**: `contract`

During SSR/SSG, transfer-data collection SHALL run only after the async scheduler drain completes and before render-context disposal, so signal values modified by drained async tasks are captured in their final state in the collected payload.

#### Scenario: [Contract] Collection timing relative to scheduler drain

- **WHEN** the SSR pipeline generates a page
- **THEN** the order SHALL be render, scheduler drain, transfer-data collection, then context disposal
- **AND** signal values modified during the drain SHALL be reflected in the collected payload

### Requirement: The browser async scheduler shall drain scheduled render tasks on await_pending [REQ-ASYNCR-020]

- **Boundary**: `contract`

`BrowserAsyncSchedulerPort.await_pending(only_render=True)` SHALL await completion of unfinished render-marked tasks, including tasks scheduled during the drain, while plain tasks SHALL NOT block the call. Completed tasks SHALL NOT be awaited again, and task exceptions SHALL NOT propagate through the drain.

#### Scenario: [Contract] Scheduled hydration renders complete before the drain returns

- **WHEN** browser hydration schedules route-component render tasks with render marking
- **AND** the document root awaits a render-only drain
- **THEN** the drain SHALL NOT return until the scheduled render tasks have finished or failed with logged errors
- **AND** the routed content SHALL be present in the DOM afterwards

#### Scenario: [Contract] Non-render tasks do not block the drain

- **WHEN** a long-running plain task is pending and a render-only drain is called
- **THEN** the call SHALL return once the render-marked tasks complete, regardless of the plain task's state

#### Scenario: [Contract] await_pending with no pending tasks returns immediately

- **WHEN** `await_pending()` is called and no tasks are pending
- **THEN** the call SHALL return without error

### Requirement: Document root shall drain hydration tasks before removing the loading indicator [REQ-ASYNCR-021]

- **Boundary**: `end-user`

In browser hydration mode, the document root SHALL drain render-marked hydration tasks before removing the loading indicator, so routed page content is present at reveal. The drain SHALL NOT wait for plain tasks, and the server render path SHALL remain unchanged.

#### Scenario: [EndUser] Loading indicator removal happens after route content is present

- **WHEN** `app.run()` hydrates an SSR page whose route content is rendered by scheduled tasks
- **THEN** the loading indicator element SHALL be removed only after the scheduled renders complete
- **AND** the routed content SHALL be queryable in the DOM at the moment of removal

#### Scenario: [EndUser] Non-hydration render path is unaffected

- **WHEN** the framework runs on the server without a live client
- **THEN** the server-side render contract SHALL remain unchanged, with the awaited chain completing before HTML generation returns

### Requirement: Hydration mismatch records shall be aggregated and exposed [REQ-ASYNCR-022]

- **Boundary**: `contract`

After the hydration drain and window close, mismatch records SHALL be aggregated into exactly one console warning naming counts by kind (text, attribute, tag, node-count, raw HTML) and owning component. The render context SHALL expose `hydration_report` records with kind, expected, actual, and component id, empty when hydration produced no mismatches.

#### Scenario: [Contract] Matching hydration produces no warning

- **WHEN** browser hydration of an SSR page completes without mismatches
- **THEN** no hydration-mismatch warning SHALL be logged
- **AND** `hydration_report` SHALL be empty

#### Scenario: [Contract] Mismatching hydration produces a single aggregated warning

- **WHEN** browser hydration produces mismatches in several elements of one or more components
- **THEN** a single console warning SHALL summarize mismatch counts by kind and component
- **AND** no error banner element SHALL be injected into the visible DOM
- **AND** `hydration_report` SHALL contain one record per mismatch with kind, expected, actual, and component id

#### Scenario: [Contract] The summary is emitted only after the hydration window closes

- **WHEN** the hydration drain has completed and the loading fade begins
- **THEN** the aggregated warning SHALL be emitted only after the hydration window is closed
- **AND** any mismatch recorded after the window closes SHALL be a no-op, so records and the single warning SHALL NOT diverge

#### Scenario: [Contract] Report available before hydration is empty

- **WHEN** `hydration_report` is read before the hydration pass has run or on the server
- **THEN** it SHALL be an empty collection

## REMOVED Requirements

### Requirement: The rendering pipeline shall support async _render() methods
**Reason**: Refreshed with a `REQ-ASYNCR` identifier, a single `contract` Boundary, private symbols and call chains removed, and observable scheduling, ordering, and logging outcomes kept in scenarios.
**Migration**: Replaced by REQ-ASYNCR-001 in the ADDED Requirements of this delta.

### Requirement: Sync-only leaf elements shall inherit a default no-op async _render()
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and an `end-user` Boundary; stale leaf class names replaced with observable leaf behavior.
**Migration**: Replaced by REQ-ASYNCR-002 in the ADDED Requirements of this delta.

### Requirement: Sibling children shall render sequentially
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and an `end-user` Boundary; private context names replaced with observable reactive and DI context wording.
**Migration**: Replaced by REQ-ASYNCR-003 in the ADDED Requirements of this delta.

### Requirement: Lifecycle hooks shall support async callables
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; internal scheduling call chains replaced with the observable macro-task outcome.
**Migration**: Replaced by REQ-ASYNCR-004 in the ADDED Requirements of this delta.

### Requirement: Context shall accept async lifecycle hooks
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary.
**Migration**: Replaced by REQ-ASYNCR-005 in the ADDED Requirements of this delta.

### Requirement: ComponentProperty shall accept async lifecycle hooks in its type definition
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; type expression kept as the observable contract.
**Migration**: Replaced by REQ-ASYNCR-006 in the ADDED Requirements of this delta.

### Requirement: generate_html() shall be async
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; stale direct-call wording replaced with the verified serving-app SSG and dev-server outcomes.
**Migration**: Replaced by REQ-ASYNCR-007 in the ADDED Requirements of this delta.

### Requirement: generate_static_site() shall be async
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary.
**Migration**: Replaced by REQ-ASYNCR-008 in the ADDED Requirements of this delta.

### Requirement: app.run() shall schedule the async render
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and an `end-user` Boundary; obsolete runtime wording replaced with Direct Pyodide browser-main and verified `WebComPyException` behavior.
**Migration**: Replaced by REQ-ASYNCR-009 in the ADDED Requirements of this delta.

### Requirement: Dynamic element refresh shall be async with a sync signal wrapper in _render() only
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; multi-environment branching moved to a decision table, construction/render registration stated observably, and the stale render-path-only wrapper rule corrected for pending async setup.
**Migration**: Replaced by REQ-ASYNCR-010 in the ADDED Requirements of this delta.

### Requirement: `_dispatch()` shall execute callbacks inline with an async flag
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; private dispatcher and flag names replaced with observable inline-versus-dispatch outcomes.
**Migration**: Replaced by REQ-ASYNCR-011 in the ADDED Requirements of this delta.

### Requirement: AppDocumentRoot._render() shall guard hydration behind the _hydrate flag
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; private flag names replaced with hydration-mode guard wording.
**Migration**: Replaced by REQ-ASYNCR-012 in the ADDED Requirements of this delta.

### Requirement: Non-pyscript rendering uses the await chain only
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; obsolete runtime wording replaced with server-side wording, and the stale forced-flag mechanism replaced with the verified live-client hydration condition.
**Migration**: Replaced by REQ-ASYNCR-013 in the ADDED Requirements of this delta.

### Requirement: _get_node() shall use strict is-None check for node cache
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; identity-check outcome stated observably, with the cross-site code guard extracted to async-rendering-invariants.
**Migration**: Replaced by REQ-ASYNCR-014 in the ADDED Requirements of this delta and INV-ASYNCR-001.

### Requirement: _reposition_node() shall use is-None guards for node cache and parent
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; identity-check outcome stated observably, with the cross-site code guard extracted to async-rendering-invariants.
**Migration**: Replaced by REQ-ASYNCR-015 in the ADDED Requirements of this delta and INV-ASYNCR-001.

### Requirement: Reconcile shall remove replaced children's DOM nodes when removal fails
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and an `end-user` Boundary; private reconcile and cache names replaced with ownership-based observable outcomes.
**Migration**: Replaced by REQ-ASYNCR-016 in the ADDED Requirements of this delta.

### Requirement: Tests shall use pytest-asyncio for async test execution
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; vague timing outcome replaced with a deterministic pass outcome.
**Migration**: Replaced by REQ-ASYNCR-017 in the ADDED Requirements of this delta.

### Requirement: Async signal callbacks shall execute with environment-dependent semantics
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; obsolete runtime values replaced with Direct Pyodide and CPython wording, environment branching moved to a decision table, and prohibited vague wording removed.
**Migration**: Replaced by REQ-ASYNCR-018 in the ADDED Requirements of this delta.

### Requirement: Signal value collection shall occur after await_pending completes
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; private call chain replaced with the observable render-drain-collect-dispose order.
**Migration**: Replaced by REQ-ASYNCR-019 in the ADDED Requirements of this delta.

### Requirement: The browser async scheduler shall drain scheduled render tasks on await_pending
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; private task-marking names replaced with observable render-marking outcomes.
**Migration**: Replaced by REQ-ASYNCR-020 in the ADDED Requirements of this delta.

### Requirement: AppDocumentRoot shall drain hydration tasks before removing the loading indicator
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and an `end-user` Boundary; private root and scheduler names replaced with observable reveal-order outcomes.
**Migration**: Replaced by REQ-ASYNCR-021 in the ADDED Requirements of this delta.

### Requirement: Hydration mismatch records shall be aggregated and exposed
**Reason**: Refreshed with a `REQ-ASYNCR` identifier and a `contract` Boundary; mismatch kinds updated to the verified five-kind set including raw HTML, and warning emission stated observably.
**Migration**: Replaced by REQ-ASYNCR-022 in the ADDED Requirements of this delta.
