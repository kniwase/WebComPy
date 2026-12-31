## Why

Real-browser QA against `dev.webcompy.net` uncovered 11 UI, accessibility, styling, demo, and HTTP response bugs (12 distinct items) affecting form controls, keyboard navigation in Tabs and Dropdown, overlay styling, CodeBlock readability, and SPA demo source rendering. Ten issues have confirmed root causes and one (`Tabs` arrow-key navigation) requires real-browser investigation in Direct Pyodide / Playwright to identify and eliminate the root cause.

## What Changes

- **Bug 1 (`FormField` DSL subscript context)**: Propagate `FormFieldContext` to lazy DSL subscript children (`FormField(...)[Control(...)]`) via a `ContextVar` reset cleanly in `finally` so slotted controls adopt association IDs and error wiring while siblings stay isolated.
- **Bug 2 (`Tabs` keyboard navigation)**: Reproduce, diagnose, and fix `ArrowRight` / `ArrowLeft` / `Home` / `End` focus and tab switching in a real Direct Pyodide browser runtime, adding tier-2 real-browser regression coverage.
- **Bug 3 (`Dropdown` keyboard navigation and proxy equality)**: Add trigger `keydown` handling to open a closed menu on `ArrowDown`/`ArrowUp` and delegate navigation keys while open; ensure non-natively-focusable `role="menuitem"` items receive `tabindex="-1"` before focusing; compare active/ancestor DOM nodes with `is` or `==` for Pyodide `JsProxy` safety; explicitly add `tabindex="-1"` to the overlay docs demo items.
- **Bug 4–8a, 8b (Stylesheets and Toast dismiss glyph)**:
  - Stack multiple `FormField` error messages vertically with flex column layout.
  - Remove default list markers and margin from `.webcompy-dropdown-menu`.
  - Add horizontal/vertical padding inside `.webcompy-accordion` triggers and expanded panel inner wrappers without breaking `0fr` collapse animation.
  - Increase `.webcompy-skeleton` background contrast in dark mode using `color-mix()` with a token fallback.
  - Align `.webcompy-toast` content and dismiss button with flex spacing and change the dismiss glyph from `"x"` to `"\u00d7"` (`×`).
  - Replace `.code-block-container > .code-block` `padding-right: 4.75rem;` with `padding-top: calc(var(--space-4) + 1.5rem);` so the Copy button does not overlap the first line of code.
- **Bug 9–10 (`ui_form_controls` demo)**: Register `notes`, `updates`, and `marketing` fields with `use_form(...)` and move the consent `FormField` + `Checkbox` out of `.ufc-demo-toggles` with a single label on `Checkbox`.
- **Bug 11 (`ajax.Response.content`, `DemoDisplay`, and `_headers`)**: Expose `content: bytes = b""` on `webcompy.ajax.Response` and forward `FetchPort.Response.content`; decode `res.content` as UTF-8 in `DemoDisplay` when `res.text` is empty (e.g., `application/octet-stream`); add `Content-Type: text/x-python; charset=utf-8` for `/_demos/*.py` in `docs_app/static/_headers`.

## Known Issues Addressed

- **No existing OpenSpec `Known Issues` entry** is closed by this change (component MD5 IDs, `BrowserHistoryPort.__del__`, and module-level browser fallbacks remain out of scope).

## Non-goals

- Refactoring unrelated UI components or design tokens beyond the 11 QA items.
- Introducing new module-level shared mutable state or changing existing DI scope architecture.
- Modifying `FetchPort.fetch()` media-type classification rules (binary responses like `application/octet-stream` intentionally remain stored in `content` with empty `text`).
- Changing protected tests unless a contract explicitly changes (none weakened).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ui-form-controls`: Clarify `REQ-UIFORM-005` so DSL subscript children also receive `FormField` association IDs and themed error messages stack vertically.
- `ui-form-controls-testing`: Update `TEST-UIFORM-005` boundary classes and pass criteria for DSL subscript child wiring and sibling isolation.
- `ui-overlay`: Update `REQ-UIOVERLAY-004` (trigger `ArrowDown`/`ArrowUp` open + non-native menuitem `tabindex="-1"` + proxy-safe equality) and `REQ-UIOVERLAY-006` / `REQ-UIOVERLAY-011` (Toast `"×"` dismiss glyph and flex layout, Dropdown menu list-style reset).
- `ui-overlay-testing`: Update `TEST-UIOVERLAY-004`, `TEST-UIOVERLAY-006`, and `TEST-UIOVERLAY-011` pass criteria accordingly.
- `ui-disclosure`: Clarify `REQ-UIDISC-002` (real-browser tablist keyboard activation) and `REQ-UIDISC-008` / `REQ-UIDISC-009` (Accordion inner padding, Skeleton dark-mode contrast fallback).
- `ui-disclosure-testing`: Add `TEST-UIDISC-FLOW-001` (tier-2 real-browser Tabs keyboard navigation flow) and update `TEST-UIDISC-002` / `TEST-UIDISC-009` notes if needed.
- `async`: Update `REQ-ASYNC-003` to expose raw `content: bytes` on `ajax.Response` forwarded from `FetchPort`.
- `async-testing`: Update `TEST-ASYNC-003` to cover `content: bytes` forwarding on binary responses.
- `docs-site-documents`: Update `REQ-DOCSSITE-022` (demo source display binary UTF-8 fallback and form demo completeness) and `REQ-DOCSSITE-030` (`/_demos/*.py` `Content-Type` header).

## Behavior Boundaries

- `end-user`: FormField DSL slot wiring and vertical errors, Tabs real-browser keyboard navigation, Dropdown trigger keyboard open/focus/no bullets, Accordion padding, Skeleton dark-mode visibility, Toast flex layout and `"×"` glyph, CodeBlock copy clearance, form demo registration and single consent label, DemoDisplay Code card rendering on SPA navigation.
- `api`: `webcompy.ajax.Response.content: bytes` attribute/property and constructor parameter (default `b""`).
- `contract`: `HttpClient` forwarding `FetchPort.Response.content` to `ajax.Response.content`, and `/_demos/*.py` static header rule in `docs_app/static/_headers`.

## Impact

- `packages/webcompy/src/webcompy/ui/headless/_form_utils.py`
- `packages/webcompy/src/webcompy/ui/headless/_dropdown.py`
- `packages/webcompy/src/webcompy/ui/headless/_toast.py`
- `packages/webcompy/src/webcompy/ui/headless/_tabs.py` (and/or runtime binding path if Bug 2 diagnosis points there)
- `packages/webcompy/src/webcompy/ui/_styles/primitives.css`
- `packages/webcompy/src/webcompy/ui/_styles/code-block.css`
- `packages/webcompy/src/webcompy/ajax/_fetch.py`
- `docs_app/components/demo_display.py`
- `docs_app/pages/document/overlay.py`
- `docs_app/static/_demos/ui_form_controls/app.py`
- `docs_app/static/_headers`
- `docs_app/documents/api_core_data.md` (regenerated)
- `tests/unit/`, `tests/browser/`
