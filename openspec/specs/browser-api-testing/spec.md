# browser-api-testing Specification

## Purpose

Verification specification for `browser-api`: each requirement traces exactly one `REQ-BAPI-*` requirement to deterministic pass criteria. Tier-1 requirements are exercisable with CPython unit tests using fake ports, fake JS modules, and constructed render contexts without a browser or network access. Tier-2 requirements need the Pyodide browser harness because they exercise live JS objects, `window` globals, or a Web Worker event loop that CPython cannot construct.

## Requirements

### Requirement: browser gating verification [TEST-BAPI-001]

- **Traces**: `REQ-BAPI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; absent browser proxy None on server, direct browser API AssertionError before JS global access, server DOMPort virtual-node fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: on the server runtime the lazy browser proxy is `None`, direct browser API access raises `AssertionError` before any JS global access, and element creation succeeds through the injected server DOM port as a virtual node.

#### Scenario: Traced requirement 001 holds

- **WHEN** DOM element creation and direct browser API access run on the server runtime with no browser proxy
- **THEN** every stated pass criterion SHALL hold with exact exception type and node kind

### Requirement: element port access verification [TEST-BAPI-002]

- **Traces**: `REQ-BAPI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; IS_BROWSER_MAIN true port calls (DOM/FFI/Host) vs false server virtual-node branch without browser port calls
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with fake DOM/FFI/host ports injected and the main-thread flag true, creation, handler registration, and deferred callbacks each call their fake port exactly once; with the flag false, creation uses the server port and no browser port is called.

#### Scenario: Traced requirement 002 holds

- **WHEN** fake ports are injected and the main-thread flag is toggled between true and false across creation, handler registration, and deferred callbacks
- **THEN** every stated pass criterion SHALL hold with exact call counts per port

### Requirement: JavaScript proxy lifecycle verification [TEST-BAPI-003]

- **Traces**: `REQ-BAPI-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; JS proxy creation and destroy() on listener removal, Object.fromEntries to_js conversion, zero DestroyedProxyError/DataCloneError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a registered handler is a JS proxy; removal calls `removeEventListener` and `destroy()` exactly once per handler; `to_js` on a dict yields a JS object via `js.Object.fromEntries`; overlay, history, custom-element, and FormData-header operations complete with zero `DestroyedProxyError` and zero `DataCloneError`.

#### Scenario: Traced requirement 003 holds

- **WHEN** handlers are registered and removed and the four FFI operations execute in the Pyodide harness
- **THEN** every stated pass criterion SHALL hold with exact call counts and zero error occurrences

### Requirement: fetch port access verification [TEST-BAPI-004]

- **Traces**: `REQ-BAPI-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; JSON/body_data/form_data dispatch via FETCH_PORT_KEY without raw fetch, form_element raw FormData and FFI_PORT_KEY.to_js headers
- **Pass-Criteria**: The traced behavior SHALL hold exactly: JSON, `body_data`, and `form_data` requests reach `FETCH_PORT_KEY.fetch` with exact URL, method, headers, and multipart/serialized body without touching raw `browser.fetch`; only `form_element` uses raw fetch with `FormData` and `FFI_PORT_KEY.to_js(headers)`.

#### Scenario: Traced requirement 004 holds

- **WHEN** JSON, `body_data`, `form_data`, and `form_element` requests are sent through the ajax module in the Pyodide harness
- **THEN** every stated pass criterion SHALL hold with exact request arguments and exact fetch-call counts per path

### Requirement: effect scheduling verification [TEST-BAPI-005]

- **Traces**: `REQ-BAPI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; injected HostPort single deferred schedule_macro_task call, port injection failure synchronous effect execution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a fake host port injected, scheduling an effect invokes `schedule_macro_task` exactly once with the flush callback and the effect runs zero times before the callback fires; with injection raising, the effect runs synchronously exactly once and no task remains pending.

#### Scenario: Traced requirement 005 holds

- **WHEN** an effect is scheduled with a recording fake host port and again with injection raising
- **THEN** every stated pass criterion SHALL hold with exact call counts and run counts

### Requirement: HostPort window operations verification [TEST-BAPI-006]

- **Traces**: `REQ-BAPI-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser setTimeout vs server synchronous macro task, window listener cleanup, JS global getter present/missing/server defaults, DOMPort schedule_macro_task absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: macro tasks defer via `setTimeout` delay `0` in the browser and run synchronously on the server; listeners fire and cleanup removes them; getters resolve present globals and defaults, inert on the server; `DOMPort` lacks `schedule_macro_task`.

#### Scenario: Traced requirement 006 holds

- **WHEN** the three HostPort operations run in the browser harness and on the server, with present and missing globals
- **THEN** every stated pass criterion SHALL hold with exact orderings, return values, and attribute absence

### Requirement: history state conversion verification [TEST-BAPI-007]

- **Traces**: `REQ-BAPI-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dict-returning to_py conversion, raising/non-dict/null history state normalization to None across popstate and window refresh
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fake JS state object whose `to_py` returns a dict converts to that exact dict, `to_py` raising or returning a non-dict yields `None`, and `None` state yields `None`, identically on popstate handling and window refresh with zero exceptions escaping.

#### Scenario: Traced requirement 007 holds

- **WHEN** popstate handling and window refresh run against dict-returning, raising, non-dict-returning, and null fake states
- **THEN** every stated pass criterion SHALL hold with exact dict equality or `None` per case

### Requirement: environment detection verification [TEST-BAPI-008]

- **Traces**: `REQ-BAPI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; CPython server flags, fake JS main-thread vs worker vs bare-Emscripten ENVIRONMENT and four-flag truthiness
- **Pass-Criteria**: The traced behavior SHALL hold exactly: on CPython `ENVIRONMENT` is `"server"` with `IS_SERVER` true and the four browser flags false; detection fed fake JS modules yields `"browser-main"` (window+document), `"browser-worker"` (worker scope or marker), and `"server"` (bare Emscripten), with flags matching exactly.

#### Scenario: Traced requirement 008 holds

- **WHEN** detection runs on CPython and against each fake JS module shape (main thread, worker, bare Emscripten)
- **THEN** every stated pass criterion SHALL hold with exact `ENVIRONMENT` value and exact flag tuple per case

### Requirement: lazy browser proxy verification [TEST-BAPI-009]

- **Traces**: `REQ-BAPI-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; live window.document access, zero dir(js) enumeration on init, browser.js AttributeError, late-attached window globals, dir(browser) union
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `browser.document` is the live `window.document`; initialization iterates `dir(js)` zero times with `pyodide` immediately present and `browser.js` raising `AttributeError`; a late-assigned `window` global reads back its current value; `dir(browser)` includes module attributes and JS names.

#### Scenario: Traced requirement 009 holds

- **WHEN** the proxy initializes, `browser.document` and `browser.js` are read, and a new `window` global is assigned and read back in the Pyodide harness
- **THEN** every stated pass criterion SHALL hold with exact identity, `AttributeError` on `browser.js`, iteration count of zero, and exact name-set inclusion

### Requirement: worker async scheduling verification [TEST-BAPI-010]

- **Traces**: `REQ-BAPI-010`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; non-live worker loop completion without asyncio.run or missing-context warnings, live-client scheduler port delegation and drain
- **Pass-Criteria**: The traced behavior SHALL hold exactly: without a live-client context a scheduled coroutine completes on the worker loop with zero `asyncio.run` calls and zero missing-context warnings; when `is_live_client()` is true with a scheduler port, scheduling delegates exactly once and pending tasks drain to zero.

#### Scenario: Traced requirement 010 holds

- **WHEN** coroutines are scheduled in the worker harness with `is_live_client()` false and again true with a provided scheduler port
- **THEN** every stated pass criterion SHALL hold with exact delegation counts, warning counts of zero, and drained pending count of zero

### Requirement: live-client detection verification [TEST-BAPI-011]

- **Traces**: `REQ-BAPI-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser-main True vs worker False precedence, active live-client context across FFI callback drop and disposal, nested server/test False isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: main-thread flag true returns `True`; worker-default returns `False`; inside an active live-client context (including across a simulated FFI callback dropping the binding) returns `True`, and `False` after disposal; nested server/test contexts return `False`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `is_live_client()` is called per flag combination, inside and after live-client contexts, across a simulated FFI callback, and inside nested server and test contexts
- **THEN** every stated pass criterion SHALL hold with exact boolean result per case and `ENVIRONMENT` unchanged in the worker case

### Requirement: logging routing verification [TEST-BAPI-012]

- **Traces**: `REQ-BAPI-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; browser main-thread js.console method routing, worker console routing with zero window accesses, server uvicorn tab-joined logging
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the browser harness each level (`debug`, `info`, `warn`, `warning`, `error`) reaches the matching JS console method exactly once per call; in the worker harness output reaches the worker console with zero `window` accesses; on the server calls reach the `uvicorn` logger tab-joined.

#### Scenario: Traced requirement 012 holds

- **WHEN** every logging level is called in the browser harness, the worker harness, and on the server
- **THEN** every stated pass criterion SHALL hold with exact per-method call counts, window-access count of zero in the worker case, and exact joined message text on the server
