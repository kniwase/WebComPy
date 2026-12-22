# Spec Delta

## ADDED Requirements

### Requirement: Composables shall be reusable stateful logic functions [REQ-COMPOSABLE-001]

- **Boundary**: `api`

Composables SHALL be plain Python functions callable during component setup; the signal values they return SHALL be usable in templates, and lifecycle hooks they register SHALL fire at the registered times. Built-in composables include the state, async, theme, and storage composables specified in this capability.

#### Scenario: [API] Using a composable inside a component

- **WHEN** a developer calls a composable function inside a component setup function
- **THEN** the returned signal values SHALL be usable in the component's template
- **AND** any lifecycle hooks registered by the composable SHALL fire at the correct times

#### Scenario: [API] Using use_theme inside a component

- **WHEN** a developer calls `use_theme()` inside a component setup function
- **THEN** the returned `Signal[Theme]` SHALL be usable in the component's template
- **AND** the returned `ThemeController` SHALL be usable in event handlers

### Requirement: Signal composables shall create reactive state in component setup [REQ-COMPOSABLE-002]

- **Boundary**: `api`

`use_state`, `use_computed`, `use_reactive_list`, and `use_reactive_dict` SHALL be importable from `webcompy` and SHALL create reactive state during component setup. `use_state`, `use_reactive_list`, and `use_reactive_dict` SHALL participate in SSR transfer; `use_computed` SHALL NOT participate and SHALL recompute from its source signals on the browser.

#### Scenario: [API] Creating a signal with use_state()

- **WHEN** a developer writes `count = use_state(lambda: 0)` inside a component setup function
- **THEN** a `Signal[int]` SHALL be returned
- **AND** the signal SHALL be registered for SSR transfer

#### Scenario: [API] Creating a computed with use_computed()

- **WHEN** a developer writes `doubled = use_computed(lambda: count.value * 2)` inside a component setup function
- **THEN** a `Computed[int]` SHALL be returned
- **AND** the factory SHALL execute eagerly during construction to establish dependency tracking
- **AND** the computed SHALL NOT be included in the SSR transfer payload

#### Scenario: [API] Creating a reactive list with use_reactive_list()

- **WHEN** a developer writes `items = use_reactive_list(lambda: [1, 2, 3])` inside a component setup function
- **THEN** a `ReactiveList[int]` SHALL be returned
- **AND** the list SHALL be registered for SSR transfer

#### Scenario: [API] Creating a reactive dict with use_reactive_dict()

- **WHEN** a developer writes `settings = use_reactive_dict(lambda: {"theme": "dark"})` inside a component setup function
- **THEN** a `ReactiveDict[str, str]` SHALL be returned
- **AND** the dict SHALL be registered for SSR transfer

#### Scenario: [API] Explicit key for use_state()

- **WHEN** a developer writes `count = use_state("count", lambda: 0)` inside a component setup function
- **THEN** the payload-match key for SSR transfer SHALL be `"count"`

#### Scenario: [API] use_computed() outside component context

- **WHEN** `use_computed(factory)` is called outside a component setup function
- **THEN** a `Computed` SHALL be returned with no error and no warning about the calling context

### Requirement: Two-tier reactive creation API [REQ-COMPOSABLE-003]

- **Boundary**: `api`

Public composables `use_state`, `use_computed`, `use_reactive_list`, and `use_reactive_dict` SHALL be the primary creation API inside component setup and SHALL be importable from `webcompy`. Direct `Signal`, `Computed`, `ReactiveList`, and `ReactiveDict` constructors imported from `webcompy.signal` SHALL create instances with no warnings, no transfer, and no deprecation.

#### Scenario: [API] Composables are the primary API for component state

- **WHEN** a developer creates state inside a component setup function
- **THEN** `use_state()`, `use_computed()`, `use_reactive_list()`, and `use_reactive_dict()` SHALL be importable from `webcompy`

#### Scenario: [API] Signal constructors serve non-component contexts

- **WHEN** a module creates global state at module level with `store = Signal(default)`
- **THEN** the `Signal` SHALL be created without any warning and without SSR transfer registration

#### Scenario: [API] Plugins use constructors directly

- **WHEN** a plugin implementation creates internal `Signal` or `Computed` instances
- **THEN** the plugin SHALL import them from `webcompy.signal` with no warning during construction

#### Scenario: [API] DI providers hold constructor-created signals

- **WHEN** a DI provider function outside any component creates a `Signal` to inject
- **THEN** `Signal(value)` SHALL be used directly via `webcompy.signal` with no warning

#### Scenario: [API] Composables use constructors internally

- **WHEN** `use_state(lambda: 0)` is called and `use_computed(fn)` is called inside a component setup
- **THEN** each composable SHALL create its instance through the corresponding direct constructor with no warning

#### Scenario: [API] Third-party extensions access constructors without penalty

- **WHEN** a third-party library imports `Signal` or `Computed` from `webcompy.signal` and calls the constructor
- **THEN** no deprecation or usage warning SHALL be emitted

#### Scenario: [API] Framework code uses public import path for exported signal names

- **WHEN** framework code imports a name exported in the `webcompy.signal` surface
- **THEN** the import SHALL use the `webcompy.signal` path and SHALL NOT re-export the name under a private alias

#### Scenario: [API] Non-exported internal symbols stay out of the exported surface

- **WHEN** framework code needs an internal signal-graph helper that is not exported
- **THEN** the helper SHALL NOT be added to the exported `webcompy.signal` surface

### Requirement: Standalone lifecycle hooks shall register without explicit context [REQ-COMPOSABLE-004]

- **Boundary**: `api`

`on_before_rendering`, `on_after_rendering`, and `on_before_destroy` SHALL be module-level decorators that register lifecycle hooks against the active component setup context, with no explicit context argument.

#### Scenario: [API] Registering an after-rendering hook with standalone decorator

- **WHEN** a developer decorates a function with `@on_after_rendering` inside a component setup function
- **THEN** the decorated function SHALL be called after the component renders, identically to explicit context registration

#### Scenario: [API] Calling a standalone hook outside a component setup

- **WHEN** a developer calls `@on_after_rendering` outside of a component setup function
- **THEN** a `LookupError` SHALL be raised indicating the function must be called inside a component setup context

#### Scenario: [API] Nesting with child component instantiation

- **WHEN** a parent component setup function instantiates a child component that sets up its own context
- **THEN** the parent context SHALL be restored after the child's setup completes and parent hooks SHALL be unaffected

### Requirement: use_async_result shall manage async operation results reactively [REQ-COMPOSABLE-005]

- **Boundary**: `api`

`use_async_result` SHALL accept an async function and return an `AsyncResult` with signal `state`, `data`, and `error`. It SHALL support execution after first render, `watch`-driven refetching, manual `refetch()`, and a `default` value preserved through refetch.

#### Scenario: [API] Fetching data on component mount

- **WHEN** a developer calls `use_async_result(fetch_data, immediate=True)` inside a component setup
- **THEN** the async function SHALL execute after the component renders
- **AND** `state` SHALL transition from `PENDING` to `LOADING` to `SUCCESS` or `ERROR`
- **AND** `data` SHALL contain the result on success

#### Scenario: [API] Providing a default value

- **WHEN** a developer calls `use_async_result(fetch_list, default=[])`
- **THEN** `data.value` SHALL initially be `[]`, SHALL contain the fetched list after success, and SHALL preserve the last successful value during refetch

#### Scenario: [API] Signal-driven refetching with watch

- **WHEN** a developer calls `use_async_result(fetch_search, watch=[query])` with `query` being a `Signal`
- **THEN** whenever `query.value` changes, `refetch()` SHALL be called automatically and the closure SHALL read the latest `query.value`

#### Scenario: [API] Manual refetch triggering

- **WHEN** a developer calls `result.refetch()` or passes `result.refetch` as an event handler
- **THEN** the async function SHALL re-execute through `LOADING` to `SUCCESS` or `ERROR`, and extra positional arguments to `refetch` SHALL be ignored

#### Scenario: [API] Deferring execution with immediate=False

- **WHEN** a developer calls `use_async_result(fetch_data, immediate=False)`
- **THEN** the async function SHALL NOT execute on component mount and SHALL run only on `refetch()` or a `watch` signal change

#### Scenario: [API] Watch cleanup on component destruction

- **WHEN** a component using `use_async_result` with `watch` is destroyed
- **THEN** all subscriptions on watched signals SHALL be removed and later changes SHALL NOT trigger refetch

### Requirement: use_async_result shall support opting out of hydration transfer [REQ-COMPOSABLE-006]

- **Boundary**: `api`

`use_async_result` SHALL accept `transfer: bool = True`. With `transfer=False`, the fetch SHALL still execute during SSR/SSG rendering, but the result SHALL NOT be recorded in the hydration transfer payload; the browser SHALL execute the fetch after hydration. `transfer=False` SHALL govern persistence only, not build-time execution.

#### Scenario: [API] Default behavior unchanged

- **WHEN** `use_async_result(fetcher)` is called without `transfer`
- **THEN** the resolved result SHALL be included in the hydration transfer payload during SSR

#### Scenario: [API] transfer=False excludes data from the payload

- **WHEN** `use_async_result(fetcher, transfer=False)` is rendered during SSR or SSG
- **THEN** the fetch SHALL execute for rendering, the hydration payload SHALL NOT contain the result, and the fetcher SHALL execute on the client after hydration

#### Scenario: [API] Sensitive data is not baked into static artifacts

- **WHEN** a page generated via SSG uses `use_async_result(fetcher, transfer=False)` for user-specific data
- **THEN** the generated HTML files SHALL NOT contain that data in their hydration payloads

### Requirement: AsyncResult shall provide structured async state [REQ-COMPOSABLE-007]

- **Boundary**: `api`

`AsyncResult` SHALL expose `state`, `data`, and `error` signals plus computed predicates `is_pending`, `is_loading`, `is_success`, and `is_error` derived from `state`. Exactly one of `is_loading`, `is_success`, and `is_error` SHALL be true at any time after execution starts.

#### Scenario: [API] Accessing signal state predicates

- **WHEN** a developer accesses `result.is_loading`, `result.is_success`, `result.is_error`, or `result.is_pending`
- **THEN** each SHALL be a `Computed[bool]` derived from `result.state`, mutually exclusive as stated, with `is_pending` true only before first execution

#### Scenario: [API] Displaying different UI for each state

- **WHEN** a developer branches rendering on `result.is_loading`, `result.is_success`, and `result.is_error`
- **THEN** the corresponding branch SHALL render for the current state and transitions SHALL update the UI reactively

#### Scenario: [API] Data preservation on error

- **WHEN** a successful fetch sets `data.value` and a subsequent refetch fails with an error
- **THEN** `data.value` SHALL retain the last successful value, `state.value` SHALL be `AsyncState.ERROR`, and `error.value` SHALL contain the exception

### Requirement: use_async shall execute side-effect-only async operations [REQ-COMPOSABLE-008]

- **Boundary**: `api`

`use_async` SHALL accept an async function, execute it after the component renders, and SHALL NOT return a result object. It SHALL be used for fire-and-forget async operations and SHALL return `None`.

#### Scenario: [API] Triggering a side effect after rendering

- **WHEN** a developer calls `use_async(send_analytics_event)` inside a component setup
- **THEN** the async function SHALL execute after the component renders and no return value SHALL be provided

### Requirement: AsyncState shall enumerate async operation phases [REQ-COMPOSABLE-009]

- **Boundary**: `api`

`AsyncState` SHALL be an enum with exactly four values: `PENDING` (not yet started), `LOADING` (in progress), `SUCCESS` (completed successfully), and `ERROR` (failed with an exception).

#### Scenario: [API] State transitions during a typical fetch cycle

- **WHEN** `AsyncResult` is created with `immediate=False`, then `refetch()` is called, then the function resolves or raises
- **THEN** `state.value` SHALL be `PENDING`, then `LOADING`, then `SUCCESS` on resolution or `ERROR` on exception

### Requirement: AsyncResult shall be testable without component context [REQ-COMPOSABLE-010]

- **Boundary**: `api`

`AsyncResult` SHALL be constructable and usable outside of a component setup function. Its state machine, data preservation, and error handling SHALL work with no active component context.

#### Scenario: [API] Testing AsyncResult state transitions in unit tests

- **WHEN** a developer creates `AsyncResult(fetch_func)` outside a component and calls `result.refetch()`
- **THEN** the state SHALL transition from `PENDING` through `LOADING` to `SUCCESS` or `ERROR`, and `data`, `error`, and predicates SHALL update accordingly

### Requirement: Effect scope shall integrate with component lifecycle context [REQ-COMPOSABLE-011]

- **Boundary**: `api`

Each component setup SHALL establish an effect scope. Effects created during setup SHALL be registered in that scope and disposed when the component is destroyed, removing their signal-graph subscriptions and invoking cleanup callbacks.

#### Scenario: [API] Effects created inside a component are auto-cleaned on destruction

- **WHEN** a developer creates an effect reading `count.value` inside a component setup and the component is later destroyed
- **THEN** the effect's subscriptions SHALL be removed, its cleanup callbacks SHALL be invoked, and later `count.value` changes SHALL NOT trigger the effect

#### Scenario: [API] Existing watch behavior remains stable across scope integration

- **WHEN** `use_async_result` is used with `watch` inside a component setup
- **THEN** watch-driven refetching SHALL behave identically from the developer perspective, including cleanup on component destruction

### Requirement: use_router shall provide typed router access via DI [REQ-COMPOSABLE-012]

- **Boundary**: `api`

`use_router()` SHALL return the active `Router` resolved through DI and SHALL raise `InjectionError` when no router is provided in the active scope.

#### Scenario: [API] Using use_router in a component

- **WHEN** a component setup function calls `use_router()` and the app was created with a router
- **THEN** the `Router` instance SHALL be returned

#### Scenario: [API] Using use_router without a router

- **WHEN** a component setup function calls `use_router()` and the app was created without a router
- **THEN** `InjectionError` SHALL be raised

#### Scenario: [API] use_router resolves through the public router DI key

- **WHEN** `use_router()` is called with a router provided under the framework's public router DI key
- **THEN** the provided `Router` instance SHALL be returned unchanged

### Requirement: Composable functions shall return signal primitives with auto-scoped effects [REQ-COMPOSABLE-013]

- **Boundary**: `api`

A composable SHALL create `Signal`, `Computed`, and/or effect instances and return them for consumer use. Effects created while a component setup context is active SHALL be registered in the active effect scope and cleaned up when the component is destroyed.

#### Scenario: [API] Basic composable with auto-cleanup

- **WHEN** a developer defines a counter composable creating a signal and an effect, and calls it inside a component setup
- **THEN** the signal SHALL propagate changes to dependents and its effects SHALL be cleaned up when the component is destroyed

#### Scenario: [API] Composable used outside a component context

- **WHEN** a composable is called outside any effect scope, for example in a standalone script
- **THEN** its effects SHALL still function, and cleanup SHALL be the caller's responsibility via explicit scope disposal

### Requirement: use_theme shall return a Signal and ThemeController pair for theme manipulation [REQ-COMPOSABLE-014]

- **Boundary**: `api`

`use_theme` SHALL return a `(Signal[Theme], ThemeController)` pair bound to the active theme manager. The signal SHALL reflect the current theme reactively, and the controller SHALL expose `set(theme)`, `toggle()`, and `cycle()`.

#### Scenario: [API] Reading the current theme from a component

- **WHEN** a developer writes `theme, controller = use_theme()` inside a component setup function
- **THEN** `theme.value` SHALL return the current `Theme`, SHALL update when the manager's theme changes, and `controller.set(Theme.DARK)` SHALL update both the signal and the `data-theme` attribute

#### Scenario: [API] Calling use_theme without a theme manager

- **WHEN** `use_theme()` is called with no theme manager in the active DI scope
- **THEN** a `LookupError` SHALL be raised indicating a theme manager must be provided in the active DI scope

### Requirement: use_theme shall integrate with the framework's DI scope [REQ-COMPOSABLE-015]

- **Boundary**: `api`

`use_theme()` SHALL resolve the active `ThemeManager` from the application DI scope. All components in the same app SHALL receive signals bound to the same manager instance, so a theme change in one component is visible in every other component.

#### Scenario: [API] Two components share the same ThemeManager

- **WHEN** component A calls `use_theme()` and component B calls `use_theme()` in the same app
- **THEN** both calls SHALL return signals bound to the same `ThemeManager`, and updating the theme from component A SHALL be visible in component B's signal

### Requirement: use_theme shall be importable from the public `webcompy.ui.theme` and `webcompy.ui.composables` paths [REQ-COMPOSABLE-016]

- **Boundary**: `api`

`use_theme` SHALL be importable from both `webcompy.ui.theme` and `webcompy.ui.composables`, and both import paths SHALL refer to the same callable. The former private module path SHALL NOT be part of the public API.

#### Scenario: [API] Importing use_theme from webcompy.ui.theme

- **WHEN** a developer writes `from webcompy.ui.theme import use_theme`
- **THEN** the import SHALL succeed and the imported `use_theme` SHALL be callable

#### Scenario: [API] Importing use_theme from webcompy.ui.composables

- **WHEN** a developer writes `from webcompy.ui.composables import use_theme`
- **THEN** the import SHALL succeed and the imported `use_theme` SHALL be callable

#### Scenario: [API] Both public import paths refer to the same function

- **WHEN** a developer imports `use_theme` from both `webcompy.ui.theme` and `webcompy.ui.composables`
- **THEN** the two imported objects SHALL be the same callable

#### Scenario: [API] Private module path is not part of the public API

- **WHEN** a developer writes an import of `use_theme` from the former private module path
- **THEN** the import SHALL fail because that module is not part of the public API

### Requirement: use_state() shall create transferable Signal instances with factory-skip [REQ-COMPOSABLE-017]

- **Boundary**: `api`

`use_state` SHALL be importable from `webcompy` and `webcompy.signal` and SHALL accept `(factory)` or `(key, factory)` with a zero-argument factory, returning `Signal[T]`. On the server the factory SHALL run; during browser hydration the factory SHALL be skipped when a transferred value exists for the key.

#### Scenario: [API] Creating a transferable signal with factory

- **WHEN** a developer writes `count = use_state(lambda: 0)` inside a component setup function
- **THEN** a `Signal[int]` SHALL be returned, the factory SHALL run on the server, and it SHALL be skipped during browser hydration when a transferred value exists

#### Scenario: [API] Creating a transferable signal with explicit key

- **WHEN** a developer writes `count = use_state("counter", lambda: 0)` inside a component setup function
- **THEN** the signal SHALL be registered with key `"counter"` for payload matching during both collection and restoration

#### Scenario: [API] Factory reads server-only data

- **WHEN** a developer writes a `use_state` factory that reads a server-provided value during setup
- **THEN** on the server the factory SHALL read that value, the value SHALL be transferred to the browser, and the factory SHALL be skipped during hydration

#### Scenario: [API] use_state() outside component context

- **WHEN** `use_state(factory)` is called outside a component setup function
- **THEN** the factory SHALL always run, a `Signal` SHALL be returned without transfer registration, a `UserWarning` SHALL be emitted, and no error SHALL be raised

#### Scenario: [API] Type safety with overload

- **WHEN** a developer writes `use_state(0)` with a non-callable first argument
- **THEN** a type checker SHALL report a type error and at runtime a `TypeError` SHALL be raised

#### Scenario: [API] Non-zero-argument factory detection is best-effort

- **WHEN** a developer writes `use_state(lambda value: value)` with a factory requiring an argument
- **THEN** a type checker SHALL report a type error; at runtime a `UserWarning` SHALL be emitted when validation detects required parameters, inconclusive validation SHALL proceed silently, and no `TypeError` SHALL be raised before the factory is called

### Requirement: use_reactive_list() shall create transferable ReactiveList instances with factory-skip [REQ-COMPOSABLE-018]

- **Boundary**: `api`

`use_reactive_list` SHALL be importable from `webcompy` and `webcompy.signal` and SHALL accept `(factory)` or `(key, factory)` with a zero-argument factory returning `list[V]`, returning `ReactiveList[V]`. Factory-skip during browser hydration SHALL work as specified for `use_state`.

#### Scenario: [API] Creating a transferable reactive list

- **WHEN** a developer writes `items = use_reactive_list(lambda: [1, 2, 3])` inside a component setup function
- **THEN** a `ReactiveList[int]` SHALL be returned supporting mutation methods that trigger change events, and the factory SHALL be skipped during hydration when a transferred value exists

#### Scenario: [API] Mutations on a transferred ReactiveList

- **WHEN** a `ReactiveList` created via `use_reactive_list()` holds a restored value and the developer calls `items.append(4)`
- **THEN** the change event SHALL fire normally and update callbacks SHALL be notified

#### Scenario: [API] use_reactive_list() outside component context

- **WHEN** `use_reactive_list(factory)` is called outside a component setup function
- **THEN** the factory SHALL always run, a `ReactiveList` SHALL be returned without transfer registration, a `UserWarning` SHALL be emitted, and no error SHALL be raised

### Requirement: use_reactive_dict() shall create transferable ReactiveDict instances with factory-skip [REQ-COMPOSABLE-019]

- **Boundary**: `api`

`use_reactive_dict` SHALL be importable from `webcompy` and `webcompy.signal` and SHALL accept `(factory)` or `(key, factory)` with a zero-argument factory returning `dict[K, V]`, returning `ReactiveDict[K, V]`. Factory-skip during browser hydration SHALL work as specified for `use_state`.

#### Scenario: [API] Creating a transferable reactive dict

- **WHEN** a developer writes `settings = use_reactive_dict(lambda: {"theme": "dark"})` inside a component setup function
- **THEN** a `ReactiveDict[str, str]` SHALL be returned supporting mutation methods that trigger change events, and the factory SHALL be skipped during hydration when a transferred value exists

#### Scenario: [API] use_reactive_dict() outside component context

- **WHEN** `use_reactive_dict(factory)` is called outside a component setup function
- **THEN** the factory SHALL always run, a `ReactiveDict` SHALL be returned without transfer registration, a `UserWarning` SHALL be emitted, and no error SHALL be raised

### Requirement: Composable auto-key shall use caller source location [REQ-COMPOSABLE-020]

- **Boundary**: `api`

When the key is omitted, `use_state`, `use_reactive_list`, and `use_reactive_dict` SHALL derive the transfer key from the caller's module and source position as `{module}:{lineno}:{col}`. When column position is unavailable, the key SHALL be `{module}:{lineno}` and SHALL be identical on server and browser for the same source.

#### Scenario: [API] Auto-key from source location

- **WHEN** `use_state(lambda: 0)` is called from module `my_component` at line 10, column 14
- **THEN** the generated key SHALL be `"my_component:10:14"` on both server and browser

#### Scenario: [API] Same-line calls get distinct keys

- **WHEN** two `use_state()` calls appear on the same source line
- **THEN** the column number SHALL disambiguate them and each call SHALL get a distinct key

#### Scenario: [API] Fallback when positions API unavailable

- **WHEN** column position information is not available in the runtime
- **THEN** the fallback key format SHALL be `{module}:{lineno}`, same-line calls SHALL share a key, and the developer SHALL use an explicit key to disambiguate

#### Scenario: [API] Fallback with same-line collisions emits UserWarning

- **WHEN** the `{module}:{lineno}` fallback is active and multiple composable calls on the same line lack explicit keys
- **THEN** subsequent same-line invocations SHALL emit a `UserWarning` about the auto-key collision, emitted once per component per collision

### Requirement: Signal() direct construction is supported without UserWarning [REQ-COMPOSABLE-021]

- **Boundary**: `api`

`Signal(value)` direct construction SHALL create a signal normally with no framework-issued `UserWarning`, including for subclasses and test helpers. `use_state` SHALL remain the recommended pattern only for component setups that participate in SSR transfer; `Signal` SHALL remain importable from `webcompy.signal`.

#### Scenario: [API] Direct Signal() construction emits no warning

- **WHEN** user code calls `Signal(0)` directly, for example in a subclass or test helper
- **THEN** no `UserWarning` SHALL be emitted and the `Signal` SHALL be created and function normally

#### Scenario: [API] Composables emit no warning

- **WHEN** `use_state(lambda: 0)` creates a `Signal` internally inside a component setup
- **THEN** no `UserWarning` SHALL be emitted

#### Scenario: [API] Signal type annotation still works

- **WHEN** a developer writes `count: Signal[int] = use_state(lambda: 0)`
- **THEN** the type annotation SHALL be valid and `Signal` SHALL remain importable from `webcompy.signal`

### Requirement: use_counter SHALL NOT participate in hydration transfer [REQ-COMPOSABLE-022]

- **Boundary**: `api`

`use_counter(initial)` SHALL return a counter signal that is not registered for SSR transfer and emits no `UserWarning`. The counter SHALL reset to `initial` on every component setup, including browser hydration. It SHALL return the signal together with increment and decrement callables.

#### Scenario: [API] use_counter ignores hydration transfer

- **WHEN** a developer calls `use_counter(initial)` inside a component setup function
- **THEN** the counter signal SHALL NOT be registered for SSR transfer, SHALL reset to `initial` on every setup including hydration, and no `UserWarning` SHALL be emitted

### Requirement: Storage composables shall fall back to defaults on failure [REQ-COMPOSABLE-023]

- **Boundary**: `api`

Storage composables SHALL follow a non-fatal failure policy: an invalid-JSON stored value SHALL log a warning and fall back to the default; a non-JSON-serializable value on write SHALL log a warning and skip the write; a storage write failure SHALL be logged and swallowed. No storage failure SHALL propagate to the caller or break signal reactivity.

#### Scenario: [API] Corrupted stored value

- **GIVEN** browser storage contains invalid JSON under key `"settings"`
- **WHEN** `use_local_storage("settings", lambda: {})` is called in the browser
- **THEN** a warning SHALL be logged and the signal's value SHALL be `{}`

#### Scenario: [API] Non-serializable value skips write

- **GIVEN** `data = use_local_storage("data", None)` in the browser
- **WHEN** `data.value = object()` is assigned
- **THEN** a warning SHALL be logged, the write SHALL be skipped, and the signal's in-memory value SHALL update normally

### Requirement: Storage persistence composables shall provide reactive browser storage state [REQ-COMPOSABLE-024]

- **Boundary**: `api`

`use_local_storage(key, default)` and `use_session_storage(key, default)` SHALL be importable from `webcompy` and `webcompy.storage`, each returning `Signal[T]`. `default` SHALL accept a value or a zero-argument factory. With a live storage port, creation SHALL read the JSON-decoded stored value or the default, and updates SHALL be written back as JSON through the port.

#### Scenario: [API] Read persisted value on creation

- **GIVEN** browser local storage contains a JSON-encoded `"dark"` under key `"theme"`
- **WHEN** a component setup calls `use_local_storage("theme", "light")`
- **THEN** the returned signal's value SHALL be `"dark"`

#### Scenario: [API] Default when key absent

- **WHEN** a component setup calls `use_local_storage("missing", lambda: 42)` and the key is absent
- **THEN** the returned signal's value SHALL be `42`

#### Scenario: [API] Automatic write-back on update

- **GIVEN** `theme = use_local_storage("theme", "light")` in a live browser client or fake-port test context
- **WHEN** `theme.value = "dark"` is assigned
- **THEN** the active storage port SHALL persist `'"dark"'` under `"theme"`

#### Scenario: [API] SSR performs no storage access

- **WHEN** `use_local_storage("theme", "light")` is called during SSR/SSG with a no-op storage port
- **THEN** the returned signal's value SHALL be `"light"` and no browser storage API SHALL be accessed

#### Scenario: [API] Callable outside component setup

- **WHEN** `use_local_storage("k", 0)` is called outside any component setup function
- **THEN** a working `Signal` SHALL be returned and no `UserWarning` shall be emitted

#### Scenario: [API] Storage-backed signals are excluded from SSR transfer

- **WHEN** a component uses `use_local_storage` inside setup during SSR
- **THEN** the signal SHALL NOT be registered in the SSR transfer payload

### Requirement: use_local_storage shall support opt-in cross-tab synchronization via BrowserStoragePort [REQ-COMPOSABLE-025]

- **Boundary**: `api`

`use_local_storage` SHALL accept keyword-only `sync_tabs: bool = False`. With `sync_tabs=True` and a live storage port, `storage` events from other tabs SHALL update the signal to the JSON-decoded incoming value; removal or clear SHALL reset it to the default. Applying a remote value SHALL NOT write back; concurrent writes SHALL follow last-writer-wins.

#### Scenario: [API] Remote write updates the signal

- **GIVEN** tab A and tab B both created `theme = use_local_storage("theme", "light", sync_tabs=True)`
- **WHEN** tab B sets `theme.value = "dark"`
- **THEN** tab A's `theme` signal SHALL become `"dark"` and templates consuming `theme` SHALL re-render

#### Scenario: [API] No re-broadcast from the receiving tab

- **GIVEN** tab A receives a remote update for key `"theme"`
- **WHEN** tab A applies `"dark"` to its `theme` signal
- **THEN** tab A SHALL NOT write `"theme"` back to local storage as part of applying the remote value

#### Scenario: [API] Remote removal resets to default

- **GIVEN** `settings = use_local_storage("settings", lambda: {}, sync_tabs=True)` in tab A
- **WHEN** tab B removes the `"settings"` key
- **THEN** tab A's `settings` signal SHALL reset to `{}`

#### Scenario: [API] Default preserves current behavior

- **WHEN** `use_local_storage("theme", "light")` is called without `sync_tabs`
- **THEN** no `storage` event subscription SHALL be registered for that instance

#### Scenario: [API] Server-side no-op

- **WHEN** `use_local_storage("theme", "light", sync_tabs=True)` is called during SSR/SSG
- **THEN** no listener SHALL be created and the default SHALL be rendered

#### Scenario: [API] Corrupted remote payload

- **WHEN** another tab stores invalid JSON under the subscribed key
- **THEN** a warning SHALL be logged and the signal SHALL reset to its default

#### Scenario: [API] Remote clear resets all synced keys

- **GIVEN** tab A subscribed to keys `"theme"` and `"settings"` with `sync_tabs=True`
- **WHEN** tab B calls `localStorage.clear()`
- **THEN** tab A's `"theme"` and `"settings"` signals SHALL each reset to their defaults

#### Scenario: [API] Event for an unregistered key is ignored

- **GIVEN** tab A subscribed only to key `"theme"`
- **WHEN** tab B writes key `"other"`
- **THEN** tab A's `"theme"` signal SHALL remain unchanged

#### Scenario: [API] No active app DI scope

- **WHEN** `use_local_storage("theme", "light", sync_tabs=True)` is called outside any app DI scope in a live client environment
- **THEN** a warning SHALL be logged, no `storage` event listener SHALL be registered, and the signal SHALL behave as a normal non-syncing signal

## REMOVED Requirements

### Requirement: Composables shall be reusable stateful logic functions
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-001 in the ADDED Requirements of this delta.

### Requirement: Signal composables shall create reactive state in component setup
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-002 in the ADDED Requirements of this delta.

### Requirement: Two-tier reactive creation API
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and private-symbol leaks removed from internal import scenarios.
**Migration**: Replaced by REQ-COMPOSABLE-003 in the ADDED Requirements of this delta.

### Requirement: Standalone lifecycle hooks shall register without explicit context
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-004 in the ADDED Requirements of this delta.

### Requirement: use_async_result shall manage async operation results reactively
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-005 in the ADDED Requirements of this delta.

### Requirement: use_async_result shall support opting out of hydration transfer
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-006 in the ADDED Requirements of this delta.

### Requirement: AsyncResult shall provide structured async state
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-007 in the ADDED Requirements of this delta.

### Requirement: use_async shall execute side-effect-only async operations
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-008 in the ADDED Requirements of this delta.

### Requirement: AsyncState shall enumerate async operation phases
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-009 in the ADDED Requirements of this delta.

### Requirement: AsyncResult shall be testable without component context
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-010 in the ADDED Requirements of this delta.

### Requirement: Effect scope shall integrate with component lifecycle context
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and the stale effect-replacement scenario corrected to verified watch behavior.
**Migration**: Replaced by REQ-COMPOSABLE-011 in the ADDED Requirements of this delta.

### Requirement: use_router shall provide typed router access via DI
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-012 in the ADDED Requirements of this delta.

### Requirement: Composable functions shall return signal primitives with auto-scoped effects
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-013 in the ADDED Requirements of this delta.

### Requirement: use_theme shall return a Signal and ThemeController pair for theme manipulation
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and the outside-setup scenario corrected to the verified missing-manager trigger.
**Migration**: Replaced by REQ-COMPOSABLE-014 in the ADDED Requirements of this delta.

### Requirement: use_theme shall integrate with the framework's DI scope
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-015 in the ADDED Requirements of this delta.

### Requirement: use_theme shall be importable from the public `webcompy.ui.theme` and `webcompy.ui.composables` paths
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, a body under 500 characters, and the private module path removed from scenarios.
**Migration**: Replaced by REQ-COMPOSABLE-016 in the ADDED Requirements of this delta.

### Requirement: use_state() shall create transferable Signal instances with factory-skip
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-017 in the ADDED Requirements of this delta.

### Requirement: use_reactive_list() shall create transferable ReactiveList instances with factory-skip
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-018 in the ADDED Requirements of this delta.

### Requirement: use_reactive_dict() shall create transferable ReactiveDict instances with factory-skip
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-019 in the ADDED Requirements of this delta.

### Requirement: Composable auto-key shall use caller source location
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and the auto-key format corrected to the verified module-based form.
**Migration**: Replaced by REQ-COMPOSABLE-020 in the ADDED Requirements of this delta.

### Requirement: Signal() direct construction is supported without UserWarning
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, and scenario prefixes.
**Migration**: Replaced by REQ-COMPOSABLE-021 in the ADDED Requirements of this delta.

### Requirement: use_counter SHALL NOT participate in hydration transfer
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and the private registration name removed.
**Migration**: Replaced by REQ-COMPOSABLE-022 in the ADDED Requirements of this delta.

### Requirement: Storage composables shall degrade gracefully on failure
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and the vague title word removed.
**Migration**: Replaced by REQ-COMPOSABLE-023 in the ADDED Requirements of this delta.

### Requirement: Storage persistence composables shall provide reactive browser storage state
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, obsolete runtime terms replaced with Direct Pyodide wording, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-024 in the ADDED Requirements of this delta.

### Requirement: use_local_storage shall support opt-in cross-tab synchronization via BrowserStoragePort
**Reason**: Refreshed with a REQ-COMPOSABLE identifier, a single Boundary, scenario prefixes, and a body under 500 characters.
**Migration**: Replaced by REQ-COMPOSABLE-025 in the ADDED Requirements of this delta.
