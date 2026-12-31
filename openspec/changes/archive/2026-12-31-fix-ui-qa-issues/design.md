# Design: `fix-ui-qa-issues`

## Rationale & Trade-offs

### Bug 1: `ContextVar` for `FormField` DSL Subscript Context

When children are passed via DSL subscript syntax (`FormField(field=..., label=...)[Input(field=...)]`), WebComPy defers child setup and captures the outer caller's DI scope (`_captured_di_scope`) at subscript construction time. When `FormField` later evaluates the slot inside `providing_form_field_context(context, ctx)`, registering `FORM_FIELD_CONTEXT_KEY` into `FormField`'s own DI scope is bypassed by the child's captured outer scope.

Using a module-private `ContextVar[FormFieldContext | None]` (default `None`) set during the `with providing_form_field_context(...)` block and reset in `finally` propagates the active association ids strictly across the dynamic call stack of the slot evaluation pass—without mutating `_captured_di_scope`, adding module-level shared state, or leaking context to sibling controls rendered afterwards. `form_field_context()` checks the `ContextVar` first and falls back to `inject(FORM_FIELD_CONTEXT_KEY, default=None)` so explicit DI provisioning continues to work identically.

### Bug 2: `Tabs` Real-Browser Keyboard Navigation

Live Direct Pyodide / Playwright verification was executed against local SSR (`docs_app` via `webcompy start`), local SSG (`docs_app/dist`, both direct load and SPA navigation), and the live `https://dev.webcompy.net/documents/basic/disclosure/` deployment:

- CDP `DOMDebugger.getEventListeners` confirmed a bubbling `keydown` listener is attached on `[role="tablist"]` in all three environments (SSR, SSG direct, SSG SPA, and live site), and `[role="tablist"]` / all `[role="tab"]` nodes carry `__webcompy_node__ = true` with zero console or page errors.
- Pressing real `ArrowRight`, `ArrowLeft`, `Home`, and `End` keys from the focused tab button moves both `document.activeElement` and `aria-selected` / `tabindex` / panel `hidden` state cleanly with wrapping at both ends in all tested modes.
- Dispatching a synthetic non-bubbling `KeyboardEvent("keydown", {bubbles: false})` directly on a tab button does not reach the tablist listener (expected DOM behavior since the listener is registered on `role="tablist"`), whereas bubbling events and real keyboard presses work identically.

Therefore, no production runtime bug was reproducible in `Tabs` or element hydration on current `main` (`4b64e96d`); the QA observation is consistent with a synthetic non-bubbling event or pre-fix state. To prevent regressions, we add tier-2 Direct Pyodide browser coverage (`tests/browser/test_ui_disclosure_browser.py`, tracing `TEST-UIDISC-FLOW-001`) covering both signal-controlled and uncontrolled `Tabs`, plus bubbling tab-button keydown coverage in `tests/unit/test_ui_disclosure.py`.

### Bug 3: `Dropdown` Keyboard Navigation, `tabindex="-1"`, and `JsProxy` Equality

- Adding a `keydown` handler on the trigger button lets `ArrowDown`/`ArrowUp` open a closed signal-controlled menu and focus the first/last enabled item, and delegates `ArrowDown`/`ArrowUp`/`Home`/`End`/`Escape` to `_on_menu_keydown` when already open.
- A `_focus_menu_item(item)` helper adds `tabindex="-1"` to non-natively-focusable items (`li`, `div`, `<a>` without `href`, etc.) when no `tabindex` attribute is present, because browsers silently ignore `.focus()` on elements without `tabindex`.
- Comparing DOM nodes with `is` or `==` (`it is active or it == active`, `n is ancestor or n == ancestor`) accommodates Pyodide returning distinct `JsProxy` wrapper objects for the same underlying DOM node.
- Opening via trigger `ArrowDown`/`ArrowUp` sets a synchronous `trigger_focus_scheduled` guard cleared in `finally` so `_on_open_change(True)` does not schedule a competing focus-first task. Focus placement then runs through `_schedule_focus_edge(last, host, seq, remaining=10)`, which retries on macrotasks until the teleported menu element is mounted and no longer `hidden` (for `render_closed=True`), aborting immediately when `seq` no longer matches `open_seq` so rapid close/reopen cycles cannot apply stale focus.

### Bugs 4–8a, 8b: Stylesheets and Toast Dismiss Glyph

- **Bug 4**: Flex column layout with `var(--space-1)` gap on `.webcompy-form-field-error` stacks multiple validation spans vertically.
- **Bug 5**: `list-style: none; margin: 0;` removes browser default `<ul>` bullets and margins on `.webcompy-dropdown-menu`.
- **Bug 6**: Padding is placed on `.webcompy-accordion .webcompy-collapse-trigger` and `.webcompy-accordion .webcompy-collapse-content > *` (with inner first/last child margin reset/bottom padding) rather than on `.webcompy-collapse-content` itself so CSS Grid `0fr` collapse animation collapses cleanly to zero height.
- **Bug 7**: `background: color-mix(in srgb, var(--color-fg) 14%, transparent)` (preceded by a `var(--color-bg-active, var(--color-border))` fallback) keeps Skeleton placeholders visibly distinct against both light and dark surfaces without adding new theme tokens.
- **Bug 8a**: Flex row spacing on `.webcompy-toast` cleanly separates the message and dismiss button, and `"\u00d7"` avoids `ruff` `RUF001` while rendering the typographic multiplication sign `×`.
- **Bug 8b**: Top padding (`calc(var(--space-4) + 1.5rem)`) replaces `padding-right: 4.75rem;` on `.code-block-container > .code-block` so the Copy button sits above the first line of code without clipping horizontal code width or overlapping line 1.

### Bug 11: Forwarding `ajax.Response.content` and Binary Demo Fallback

`BrowserFetchPort.fetch()` intentionally leaves `text=""` and populates `content: bytes` for non-textual media types like `application/octet-stream` (which Cloudflare Pages sends for `.py` files without an explicit header). Rather than expanding `_is_textual_media_type` to claim `application/octet-stream` is text, we fix both layers:

1. Forward `content: bytes` from `FetchPort.Response` to `webcompy.ajax.Response` (default `b""`, preserving existing positional callers).
2. Decode `res.content` as UTF-8 in `DemoDisplay` when `res.text` is empty.
3. Add `Content-Type: text/x-python; charset=utf-8` for `/_demos/*.py` in `docs_app/static/_headers` so static hosts serve Python demos with a textual content type.

Note: `ajax.Response.__repr__` dynamically inspects `type(self).__annotations__`; adding `_content: bytes` includes `content=...` in `repr(res)` automatically.
