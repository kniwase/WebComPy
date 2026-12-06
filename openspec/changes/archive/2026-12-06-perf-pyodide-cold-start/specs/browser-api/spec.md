# Spec Delta

## MODIFIED Requirements

### Requirement: The browser proxy shall provide access to all window APIs

When running in the browser, the `browser` object SHALL provide access to `document`, `window`, `pyscript`, `pyodide`, `fetch`, `FormData`, and all JS `window` properties. `_PyScriptBrowserModule` SHALL resolve JS globals lazily via `__getattr__` without iterating `dir(js)` at import time, expose names via `__dir__`, and read `window` properties live without caching them in its instance dictionary.

#### Scenario: Accessing the document object
- **WHEN** `browser.document` is accessed in the browser
- **THEN** the actual `window.document` SHALL be returned
- **AND** developers SHALL be able to call DOM methods like `createElement`, `getElementById`, etc.

#### Scenario: Importing _PyScriptBrowserModule avoids eager dir(js) enumeration
- **WHEN** `webcompy.ports._browser._pyscript` initializes in PyScript
- **THEN** `_PyScriptBrowserModule.__init__` SHALL NOT iterate over `dir(js)` or prefetch arbitrary `window` properties across the FFI boundary
- **AND** `pyscript` and `pyodide` SHALL remain immediately available on `browser`

#### Scenario: Late-attached window globals resolve without stale caching
- **WHEN** a third-party or plugin script assigns a new property or replaces an existing property on `window` (for example `window.hljs`) after `browser` was initialized
- **THEN** reading `getattr(browser, "hljs")` SHALL return the current live JavaScript value rather than raising `AttributeError` or returning a stale cached value
- **AND** `dir(browser)` SHALL include both module attributes and `dir(js)` names
