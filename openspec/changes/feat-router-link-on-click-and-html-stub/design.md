# Design: RouterLink `on_click` Hook and HTML `TEXT` Stub Export

## Decisions & Trade-offs

### 1. Side-effect hook ordering on `TypedRouterLink._on_click`

- **Decision**: Call `ev.preventDefault()` first, then invoke `on_click(ev)` before `self._router.__set_path__(href, params)`.
- **Rationale**: Running `on_click(ev)` before navigation allows side effects (such as closing dropdowns/mobile menus or updating local UI state) to execute while the originating component tree is still mounted and before reading reactive `href`/`params` for the transition. Preventing default anchor navigation first guarantees `ev.defaultPrevented` is already `True` inside the hook when the event is cancelable.
- **Alternative considered**: Running `on_click(ev)` before `ev.preventDefault()` and skipping navigation when `ev.defaultPrevented` is `True` (React Router style). Rejected to keep navigation guards centralized in `before_route_change` and avoid conflating side-effect hooks with cancellation logic.

### 2. Sync and async `on_click` execution and error routing

- **Decision**:
  - Reject non-`None`, non-callable `on_click` values eagerly in `TypedRouterLink.__init__` with `TypeError`, matching `REQ-HTMLDSL-007` (`on_<event>` validation).
  - Forward `on_click=self._user_on_click` in `TypedRouterLink.__getitem__`, leaving zero reactive edges on discarded intermediate instances.
  - Because `self._event_handlers["click"]` already references `self._on_click`, reactive `to` updates calling `_refresh` preserve `on_click` automatically.
  - Synchronous exceptions raised by `on_click(ev)` propagate out of `_on_click` before `__set_path__`, aborting navigation and routing through the `ElementBase` event wrapper to `route_error_sync(element, err, is_event_error=True)`.
  - Coroutines returned by `async def` functions or coroutine-returning callables are detected via `inspect.iscoroutinefunction` / `inspect.iscoroutine` and scheduled with `resolve_async(..., on_error=self._route_event_error)` so errors route identically while navigation proceeds synchronously without blocking the click handler.

### 3. Backward compatibility for `attrs` containing `"@"` keys

- **Decision**: Retain the existing `"@"` key filter inside `TypedRouterLink._generate_attrs()`.
- **Rationale**: Avoids breaking existing callers that may pass legacy attribute dictionaries while directing new and updated callers (including `docs_app/components/navigation.py`) to the dedicated `on_click=` parameter.

### 4. Explicit `TEXT` stub signature in `elements/html/__init__.pyi`

- **Decision**: Replace `from webcompy.elements.generators import text as TEXT` (and remove `TEXT` from the trailing `_ = (...)` tuple) with an explicit `def TEXT(text: str | SignalBase[Any], enable_multiline: bool = True) -> MultiLineTextElement | TextElement: ...` declaration alongside `def BR() -> NewLine: ...`.
- **Rationale**: Matches the existing convention used for `BR` in the same stub file and unambiguously marks `TEXT` as a public export under PEP 484 and Pyright.
