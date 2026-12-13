# Spec Delta

## MODIFIED Requirements

### Requirement: Storage persistence composables shall provide reactive localStorage/sessionStorage-backed state

The framework SHALL provide `use_local_storage(key, default)` and `use_session_storage(key, default)` composables, importable from `webcompy` top-level and from `webcompy.storage`, each returning a `Signal[T]`. `default` SHALL accept either a value or a zero-argument factory callable.

When an active `StoragePort` with `noop == False` is available via `STORAGE_PORT_KEY` (including `BrowserRenderContext` in `pyscript` mode, `WorkerAppRenderContext` in `micropython-worker` mode, and `FakeStoragePort` in `webcompy_testing`)—or when called outside a `RenderContext` in the main-thread PyScript environment—the composable SHALL read the current stored value for `key` synchronously at creation time and use its JSON-decoded value as the signal's initial value; when the key is absent, the default SHALL be used. Every subsequent update of the returned signal SHALL be automatically JSON-encoded with `json.dumps` and written back through the active `StoragePort` (`"local"` or `"session"` area).

When the resolved `StoragePort` has `noop == True` (`ServerStoragePort` during SSR/SSG) or no live browser storage is available outside a `RenderContext` in non-browser CPython environments, the composable SHALL NOT access any browser storage API and SHALL return `Signal(default)`.

#### Scenario: Read persisted value on creation
- **GIVEN** the browser's `localStorage` contains `{"theme": "\"dark\""}`-style JSON under key `"theme"`
- **WHEN** a component setup calls `use_local_storage("theme", "light")`
- **THEN** the returned signal's value SHALL be `"dark"`

#### Scenario: Read persisted value on creation in main-thread and hybrid worker modes
- **GIVEN** the browser's `localStorage` contains `'"dark"'` under key `"theme"` (directly in `pyscript` mode or seeded via `boot_app["local_storage"]` in `micropython-worker` mode)
- **WHEN** a component setup calls `use_local_storage("theme", "light")`
- **THEN** the returned signal's value SHALL be `"dark"` synchronously with zero async round-trip

#### Scenario: Default when key absent
- **WHEN** a component setup calls `use_local_storage("missing", lambda: 42)` and the key is absent
- **THEN** the returned signal's value SHALL be `42`

#### Scenario: Automatic write-back on update
- **GIVEN** `theme = use_local_storage("theme", "light")` in a live client (`pyscript` or `micropython-worker`) or `FakeStoragePort` test context
- **WHEN** `theme.value = "dark"` is assigned
- **THEN** the active `StoragePort` (and underlying browser `localStorage`) SHALL persist `'"dark"'` under `"theme"`

#### Scenario: SSR performs no storage access
- **WHEN** `use_local_storage("theme", "light")` is called during SSR/SSG (`ServerStoragePort.noop == True`)
- **THEN** the returned signal's value SHALL be `"light"`
- **AND** no browser storage API SHALL be accessed

#### Scenario: Callable outside component setup
- **WHEN** `use_local_storage("k", 0)` is called outside any component setup function
- **THEN** a working `Signal` SHALL be returned
- **AND** no `UserWarning` SHALL be emitted

#### Scenario: Storage-backed signals are excluded from SSR transfer
- **WHEN** a component uses `use_local_storage` inside setup during SSR
- **THEN** the signal SHALL NOT be registered in the SSR transfer payload

### Requirement: use_local_storage shall support opt-in cross-tab synchronization

`use_local_storage` SHALL accept a keyword-only `sync_tabs: bool = False` parameter. When `sync_tabs=True` inside an active DI scope whose `StoragePort` has `noop == False` (`BrowserStoragePort`, `RemoteStoragePort`, or `FakeStoragePort`), the returned signal SHALL subscribe via `StoragePort.subscribe_storage(key, callback)` to `storage` events from other tabs of the same origin: when another tab writes the subscribed key, the signal SHALL update to the incoming JSON-decoded value with normal reactivity (consumers notified); when another tab removes the key (`removeItem`, or `clear()` covering it), the signal SHALL reset to its default (re-invoking a factory default). Applying a remote value SHALL NOT trigger the automatic storage write-back, so receiving an event never re-broadcasts. Events for keys with no subscriber SHALL be ignored. A remote payload that fails JSON decoding SHALL log a warning and reset to the default. Concurrent writes from two tabs follow the platform's last-writer-wins event order; no merging is performed. Delivery of a value equal to the signal's current value is a no-op (no notification), consistent with the signal equality contract.

When `sync_tabs=False` (default), behavior SHALL be identical to before. When `StoragePort.noop == True` (SSR/SSG) or no live browser storage exists in non-browser environments, `sync_tabs=True` SHALL be a no-op (no listener is created; the default is rendered). `use_session_storage` SHALL NOT gain this capability.

Event listeners and proxies SHALL follow the framework's resource lifecycle (disposed on component/effect-scope teardown and `RenderContext.dispose()`), using a single shared window listener per app (`BrowserStoragePort` or `_mpy_renderer` forwarding `storage_ev` to `RemoteStoragePort`) with key-based dispatch rather than one listener per signal instance.

#### Scenario: Remote write updates the signal
- **GIVEN** tab A and tab B both created `theme = use_local_storage("theme", "light", sync_tabs=True)`
- **WHEN** tab B sets `theme.value = "dark"`
- **THEN** tab A's `theme` signal SHALL become `"dark"`
- **AND** tab A's templates consuming `theme` SHALL re-render

#### Scenario: Remote write updates the signal in main-thread and hybrid worker modes
- **GIVEN** tab A and tab B both created `theme = use_local_storage("theme", "light", sync_tabs=True)` (in `pyscript` or `micropython-worker` mode)
- **WHEN** tab B sets `theme.value = "dark"`
- **THEN** tab A's `theme` signal SHALL become `"dark"`
- **AND** tab A's templates consuming `theme` SHALL re-render

#### Scenario: No re-broadcast from the receiving tab
- **GIVEN** tab A receives a remote update for key `"theme"`
- **WHEN** tab A applies `"dark"` to its `theme` signal
- **THEN** tab A SHALL NOT write `"theme"` back to `localStorage` as part of applying the remote value

#### Scenario: Remote removal resets to default
- **GIVEN** `settings = use_local_storage("settings", lambda: {}, sync_tabs=True)` in tab A
- **WHEN** tab B removes the `"settings"` key
- **THEN** tab A's `settings` signal SHALL reset to `{}`

#### Scenario: Default preserves current behavior
- **WHEN** `use_local_storage("theme", "light")` is called without `sync_tabs`
- **THEN** no `storage` event subscription SHALL be registered for that instance

#### Scenario: Server-side no-op
- **WHEN** `use_local_storage("theme", "light", sync_tabs=True)` is called during SSR/SSG
- **THEN** no listener SHALL be created and the default SHALL be rendered

#### Scenario: Corrupted remote payload
- **WHEN** another tab stores invalid JSON under the subscribed key
- **THEN** a warning SHALL be logged
- **AND** the signal SHALL reset to its default

#### Scenario: Remote clear resets all synced keys
- **GIVEN** tab A subscribed to keys `"theme"` and `"settings"` with `sync_tabs=True`
- **WHEN** tab B calls `localStorage.clear()`
- **THEN** tab A's `"theme"` and `"settings"` signals SHALL each reset to their defaults

#### Scenario: Event for an unregistered key is ignored
- **GIVEN** tab A subscribed only to key `"theme"`
- **WHEN** tab B writes key `"other"`
- **THEN** tab A's `"theme"` signal SHALL remain unchanged

#### Scenario: No active app DI scope
- **WHEN** `use_local_storage("theme", "light", sync_tabs=True)` is called outside any app DI scope in a live client environment
- **THEN** a warning SHALL be logged
- **AND** no `storage` event listener SHALL be registered
- **AND** the signal SHALL behave like a normal non-syncing signal
