---
title: Storage
description: Persist reactive state in browser localStorage, sessionStorage, and IndexedDB with use_local_storage(), use_session_storage(), and use_indexed_db().
---

# Storage

`webcompy.storage` provides three composables — `use_local_storage()`, `use_session_storage()`, and `use_indexed_db()` — for persisting reactive state in browser storage without a backend database.

Use `use_local_storage()` / `use_session_storage()` for small, synchronous preferences and draft inputs, and `use_indexed_db()` (or `IndexedDBPort` directly) for larger structured Python state or raw binary payloads across both the main thread and Web Workers.

## At a glance

```python
from webcompy import use_computed
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.storage import use_indexed_db, use_local_storage, use_session_storage


@define_component()
def PreferencesPanel(context: ComponentContext[None]):
    sidebar_open = use_local_storage("docs.sidebar_open", True)
    draft_filter = use_session_storage("docs.filter", "")
    workspace_state = use_indexed_db("docs.workspace", {"recent": []})

    return html.DIV(
        {},
        html.INPUT({":bind": draft_filter, "placeholder": "Session filter..."}),
        html.BUTTON(
            {"@click": lambda _ev: setattr(sidebar_open, "value", not sidebar_open.value)},
            use_computed(lambda: "Hide sidebar" if sidebar_open.value else "Show sidebar"),
        ),
        html.P(
            {},
            use_computed(
                lambda: "Loading workspace..."
                if not workspace_state.ready.value
                else f"Recent items: {len(workspace_state.value.value['recent'])}"
            ),
        ),
    )
```

All three composables (along with `IndexedDBState`, `get_indexed_db_port`, and `StorageQuotaError`) are also re-exported directly from top-level `webcompy`.

## Choosing a storage composable

| Composable | Browser storage backend | Payload & capacity | Availability |
|---|---|---|---|
| `use_local_storage(key, default, *, sync_tabs=False)` | `window.localStorage` | Synchronous JSON strings (~5 MB) | Main thread & App Worker (`RemoteStoragePort`) |
| `use_session_storage(key, default)` | `window.sessionStorage` | Synchronous JSON strings (~5 MB, per-tab) | Main thread & App Worker (`RemoteStoragePort`) |
| `use_indexed_db(key, default, *, auto_save=True, encode=None, decode=None)` | `globalThis.indexedDB` (`"kv"` ObjectStore) | Asynchronous binary `Uint8Array` (tens/hundreds of MB+) | Main thread, App Worker, and Compute Workers |

Key behavior for `use_local_storage()` / `use_session_storage()`:

- **Initialization**: reads the existing JSON value for `key` if present; otherwise evaluates `default` (either a static value or a zero-argument factory callable `lambda: ...`).
- **JSON serialization**: values are serialized and deserialized as JSON (`str`, `int`, `float`, `bool`, `None`, `list`, `dict`).
- **Reactive signal interface**: mutate `.value` (or bind with `:bind` / read in `use_computed`) like any `Signal[T]`. Every write persists back to browser storage immediately.

> **Tip**: Pass `sync_tabs=True` to `use_local_storage("cart", [], sync_tabs=True)` when multiple open tabs should reflect updates made in another tab automatically.

## Asynchronous persistence with `use_indexed_db()`

`use_indexed_db(key, default, *, auto_save=True, encode=None, decode=None)` returns an `IndexedDBState[T]` handle:

- `state.value` (`Signal[T]`): reactive value seeded immediately with `default` and hydrated asynchronously from IndexedDB.
- `state.ready` (`ReadonlySignal[bool]`): becomes `True` once the initial read completes (stays `False` during SSR/SSG).
- `state.saving` (`ReadonlySignal[bool]`): `True` while an asynchronous `put()` is in flight.
- `state.error` (`ReadonlySignal[Exception | None]`): captures `StorageQuotaError` or codec/storage errors without crashing rendering.
- `await state.save()`, `await state.remove()`, `await state.reload()`: explicit persistence controls (`auto_save=False` lets you save manually).

By default, `use_indexed_db()` serializes values with WebComPy's transfer codec (preserving `bytes`, `datetime`, `UUID`, `Enum`, `set`, `tuple`, and dataclasses) as UTF-8 JSON bytes. Supply paired `encode` and `decode` callables for raw binary passthrough.

```python
from webcompy.storage import StorageQuotaError, use_indexed_db

draft = use_indexed_db("app.draft", {"title": ""})
# Check draft.error.value for isinstance(err, StorageQuotaError) when quota is exceeded
```

## Binary persistence in Web Workers (`IndexedDBPort`)

Compute Workers (`WebWorker`) and App Workers share native access to `globalThis.indexedDB` without `COOP`/`COEP` headers. Resolve `IndexedDBPort` via `inject(INDEXED_DB_PORT_KEY)` or `get_indexed_db_port()` to read and write raw `bytes` / `bytearray` / `memoryview` payloads directly:

```python
from webcompy.di import inject
from webcompy.ports import INDEXED_DB_PORT_KEY


async def save_snapshot(snapshot: bytes) -> None:
    port = inject(INDEXED_DB_PORT_KEY)
    await port.put("sqlite:main.db", snapshot)
    keys = await port.keys(prefix="sqlite:")
    _ = keys
```

`BrowserIndexedDBPort` normalizes browser `QuotaExceededError` failures (whether raised on `request.onerror` or `transaction.onabort`) into `StorageQuotaError`.

## Server-side rendering and testing behavior

WebComPy runs storage through injected ports:

- **`StoragePort` (`STORAGE_PORT_KEY`)**: `ServerStoragePort` falls back to `default` during SSR/SSG, `RemoteStoragePort` bridges reads/writes/events in [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime), and `FakeStoragePort` (`webcompy_testing`) enables browserless tests.
- **`IndexedDBPort` (`INDEXED_DB_PORT_KEY`)**: `ServerIndexedDBPort` (`noop=True`) skips I/O during SSR/SSG (`state.ready.value` stays `False`), `BrowserIndexedDBPort` runs natively in main-thread PyScript, App Workers, and Compute Workers, and `FakeIndexedDBPort(..., quota_bytes=...)` (`webcompy_testing`) simulates binary storage and `StorageQuotaError` in unit tests (shared automatically with `InProcessWorkerPort` workers).

## Notes & caveats

- Values passed to `use_local_storage()` / `use_session_storage()` must be JSON-serializable — use `use_indexed_db()` when persisting `bytes`, `datetime`, `set`, `dataclass`, or large payloads.
- Because origin storage is shared per origin, namespace keys carefully (e.g., `"myapp.sidebar_open"` or `"sqlite:main.db"`).

## Next steps

- Try live multi-window `localStorage` synchronization in the [Storage Sync](/documents/examples/storage-sync) example.
- Review how reactive signals and equality suppression behave in [Reactive State](/documents/basic/reactive-state).
- Combine persisted preferences with UI appearance in [Styling & Themes](/documents/basic/styling-and-themes).
- Continue to [Persistence Patterns](/documents/advanced/persistence-patterns) for cross-tab synchronization internals (`sync_tabs=True`), multi-tab event behavior, and persistence comparisons.
- Compare client-side storage with SSR-deterministic cookie persistence for locale state in [Internationalization](/documents/advanced/i18n).
- Full API: [Data, Forms & i18n API](/documents/api/data).
