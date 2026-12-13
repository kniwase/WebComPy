# Spec Delta

## ADDED Requirements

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
